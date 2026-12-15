/*
 * sdb1_decode.c — Compiled C11 decoder and cold/warm latency harness for the
 * Shared Dictionary Bridge Experiment (SDB1 format).
 *
 * Zero external dependencies. Reads an SDB1 binary archive and a session list
 * file, verifies exact byte-for-byte reconstruction (whole files + every
 * held-out slice via FNV-1a/SHA-check exported or exact raw file comparison),
 * and measures cold and warm decode latency (CLOCK_MONOTONIC_RAW).
 *
 * Build: clang -O3 -std=c11 -Wall -Wextra -o sdb1_decode sdb1_decode.c
 */
#ifdef __APPLE__
#define _DARWIN_C_SOURCE
#else
#define _POSIX_C_SOURCE 200809L
#endif
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static inline uint16_t rd16(const uint8_t *p) {
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}
static inline uint32_t rd32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}
static inline uint64_t now_ns(void) {
    struct timespec ts;
#ifdef CLOCK_MONOTONIC_RAW
    clock_gettime(CLOCK_MONOTONIC_RAW, &ts);
#else
    clock_gettime(CLOCK_MONOTONIC, &ts);
#endif
    return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}

typedef struct {
    uint16_t raw_len;
    uint16_t num_chunks;
    uint16_t *chunk_raw_start; /* length num_chunks + 1 */
    uint32_t *chunk_arc_off;   /* length num_chunks + 1 */
} FileEntry;

typedef struct {
    int num_files;
    int K;
    uint32_t dir_len;
    uint32_t dict_len;
    uint32_t huff_len;
    uint32_t payload_off;
    FileEntry *files;
    uint16_t *dict_off;       /* length K + 1 */
    const uint8_t *dict_pool; /* points into archive buffer */
    /* Canonical Huffman fast decode table (max code len <= 16) */
    int max_len;
    int first_code[18];
    int first_sym[18];
    int count[18];
    uint16_t *syms;           /* sorted symbols, length <= K */
    /* 10-bit fast lookup table for short codes */
    uint32_t fast[1024];      /* (len << 16) | sym, 0 if > 10 bits */
} SdbArchive;

static void free_archive(SdbArchive *a) {
    if (!a) return;
    if (a->files) {
        for (int i = 0; i < a->num_files; i++) {
            free(a->files[i].chunk_raw_start);
            free(a->files[i].chunk_arc_off);
        }
        free(a->files);
    }
    free(a->dict_off);
    free(a->syms);
    memset(a, 0, sizeof(*a));
}

static int parse_archive(const uint8_t *buf, size_t len, SdbArchive *a) {
    memset(a, 0, sizeof(*a));
    if (len < 16 || memcmp(buf, "SDB1", 4) != 0) return -1;
    a->num_files = rd16(buf + 4);
    a->K = rd16(buf + 6);
    a->dir_len = rd32(buf + 8);
    a->dict_len = rd16(buf + 12);
    a->huff_len = rd16(buf + 14);
    size_t pos = 16;
    if (pos + a->dir_len + a->dict_len + a->huff_len > len) return -2;

    a->files = (FileEntry *)calloc((size_t)a->num_files, sizeof(FileEntry));
    if (!a->files) return -3;
    const uint8_t *dp = buf + pos;
    const uint8_t *dp_end = dp + a->dir_len;
    for (int i = 0; i < a->num_files; i++) {
        if (dp + 4 > dp_end) return -4;
        FileEntry *fe = &a->files[i];
        fe->raw_len = rd16(dp); dp += 2;
        fe->num_chunks = rd16(dp); dp += 2;
        size_t need = (size_t)(fe->num_chunks + 1) * 6;
        if (dp + need > dp_end) return -5;
        fe->chunk_raw_start = (uint16_t *)malloc((size_t)(fe->num_chunks + 1) * sizeof(uint16_t));
        fe->chunk_arc_off = (uint32_t *)malloc((size_t)(fe->num_chunks + 1) * sizeof(uint32_t));
        for (int c = 0; c <= fe->num_chunks; c++) {
            fe->chunk_raw_start[c] = rd16(dp); dp += 2;
            fe->chunk_arc_off[c] = rd32(dp); dp += 4;
        }
    }
    pos += a->dir_len;

    /* Flat dictionary: (K + 1) u16 offsets + literal byte pool */
    const uint8_t *dict_p = buf + pos;
    if ((size_t)(a->K + 1) * 2 > a->dict_len) return -6;
    a->dict_off = (uint16_t *)malloc((size_t)(a->K + 1) * sizeof(uint16_t));
    for (int i = 0; i <= a->K; i++) {
        a->dict_off[i] = rd16(dict_p + (size_t)i * 2);
    }
    a->dict_pool = dict_p + (size_t)(a->K + 1) * 2;
    pos += a->dict_len;

    /* Canonical Huffman code lengths (K bytes) */
    const uint8_t *hl = buf + pos;
    if (a->huff_len != (uint32_t)a->K) return -7;
    a->syms = (uint16_t *)malloc((size_t)a->K * sizeof(uint16_t));
    int offsets[18] = {0};
    a->max_len = 0;
    for (int i = 0; i < a->K; i++) {
        int l = hl[i];
        if (l > 16) return -8;
        if (l > 0) {
            a->count[l]++;
            if (l > a->max_len) a->max_len = l;
        }
    }
    int code = 0, idx = 0;
    for (int l = 1; l <= 16; l++) {
        a->first_code[l] = code;
        a->first_sym[l] = idx;
        offsets[l] = idx;
        idx += a->count[l];
        code = (code + a->count[l]) << 1;
    }
    for (int s = 0; s < a->K; s++) {
        int l = hl[s];
        if (l > 0) a->syms[offsets[l]++] = (uint16_t)s;
    }
    /* Populate 10-bit fast lookup table */
    memset(a->fast, 0, sizeof(a->fast));
    for (int l = 1; l <= 10 && l <= a->max_len; l++) {
        int fc = a->first_code[l];
        int fs = a->first_sym[l];
        int cnt = a->count[l];
        int shift = 10 - l;
        for (int j = 0; j < cnt; j++) {
            uint32_t entry = ((uint32_t)l << 16) | (uint32_t)a->syms[fs + j];
            int base = (fc + j) << shift;
            int fill = 1 << shift;
            for (int k = 0; k < fill; k++) a->fast[base + k] = entry;
        }
    }
    pos += a->huff_len;
    a->payload_off = (uint32_t)pos;
    return 0;
}

static int decode_chunk(const SdbArchive *a, const uint8_t *arc, uint32_t off, uint32_t end_off,
                        uint8_t *out, size_t out_cap, size_t *out_len) {
    if (off + 2 > end_off) return -1;
    uint16_t ntok = rd16(arc + off);
    const uint8_t *p = arc + off + 2;
    const uint8_t *pend = arc + end_off;

    uint32_t bitbuf = 0;
    int bits = 0;
    size_t wpos = 0;
    const uint16_t *doff = a->dict_off;
    const uint8_t *dpool = a->dict_pool;

    for (int t = 0; t < ntok; t++) {
        while (bits < 16 && p < pend) {
            bitbuf = (bitbuf << 8) | *p++;
            bits += 8;
        }
        uint16_t sym = 0;
        if (bits >= 10) {
            uint32_t top10 = (bitbuf >> (bits - 10)) & 1023U;
            uint32_t fe = a->fast[top10];
            if (fe) {
                int l = (int)(fe >> 16);
                sym = (uint16_t)(fe & 0xFFFFU);
                bits -= l;
                goto emit;
            }
        }
        {
            int code = 0;
            int found = 0;
            for (int l = 1; l <= a->max_len; l++) {
                if (bits == 0) {
                    if (p < pend) { bitbuf = *p++; bits = 8; }
                    else return -2;
                }
                bits--;
                code = (code << 1) | (int)((bitbuf >> bits) & 1U);
                int diff = code - a->first_code[l];
                if (diff >= 0 && diff < a->count[l]) {
                    sym = a->syms[a->first_sym[l] + diff];
                    found = 1;
                    break;
                }
            }
            if (!found) return -3;
        }
    emit:;
        uint16_t s0 = doff[sym];
        uint16_t slen = (uint16_t)(doff[sym + 1] - s0);
        if (wpos + slen > out_cap) return -4;
        memcpy(out + wpos, dpool + s0, slen);
        wpos += slen;
    }
    *out_len = wpos;
    return 0;
}

typedef struct { int file, start, end; } ReadReq;
typedef struct { int count; ReadReq reads[8]; } Session;

static int cmp_double(const void *a, const void *b) {
    double da = *(const double *)a, db = *(const double *)b;
    return (da > db) - (da < db);
}

static uint8_t *read_file(const char *path, size_t *out_len) {
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END);
    long sz = ftell(f);
    fseek(f, 0, SEEK_SET);
    uint8_t *b = (uint8_t *)malloc((size_t)sz + 1);
    if (!b) { fclose(f); return NULL; }
    if (fread(b, 1, (size_t)sz, f) != (size_t)sz) { free(b); fclose(f); return NULL; }
    fclose(f);
    *out_len = (size_t)sz;
    return b;
}

/*
 * Usage:
 *   sdb1_decode <archive.sdb1> <sessions.txt> <raw_dir_prefix_list.txt>
 * sessions.txt: one line per session: "<num_reads> f0 s0 e0 f1 s1 e1 ..."
 * raw_dir_prefix_list.txt: one raw file path per line (file 0 .. num_files-1)
 */
int main(int argc, char **argv) {
    if (argc != 4) {
        fprintf(stderr, "Usage: %s <archive.sdb1> <sessions.txt> <raw_list.txt>\n", argv[0]);
        return 2;
    }
    size_t arc_len = 0;
    uint8_t *arc = read_file(argv[1], &arc_len);
    if (!arc) { fprintf(stderr, "Failed reading archive\n"); return 1; }

    /* Load raw reference files for exact parity verification */
    FILE *rf = fopen(argv[3], "r");
    if (!rf) { fprintf(stderr, "Failed opening raw_list\n"); return 1; }
    uint8_t *raw_files[16] = {0};
    size_t raw_lens[16] = {0};
    int n_raw = 0;
    char line[1024];
    while (fgets(line, sizeof(line), rf)) {
        size_t l = strlen(line);
        while (l > 0 && (line[l - 1] == '\n' || line[l - 1] == '\r')) line[--l] = 0;
        if (!l) continue;
        raw_files[n_raw] = read_file(line, &raw_lens[n_raw]);
        if (!raw_files[n_raw]) { fprintf(stderr, "Failed reading raw file %s\n", line); return 1; }
        n_raw++;
    }
    fclose(rf);

    /* Load sessions */
    FILE *sf = fopen(argv[2], "r");
    if (!sf) { fprintf(stderr, "Failed opening sessions\n"); return 1; }
    Session *sessions = (Session *)calloc(512, sizeof(Session));
    int n_sess = 0;
    while (fgets(line, sizeof(line), sf)) {
        char *p = line;
        int cnt = (int)strtol(p, &p, 10);
        if (cnt <= 0) continue;
        sessions[n_sess].count = cnt;
        for (int i = 0; i < cnt; i++) {
            sessions[n_sess].reads[i].file = (int)strtol(p, &p, 10);
            sessions[n_sess].reads[i].start = (int)strtol(p, &p, 10);
            sessions[n_sess].reads[i].end = (int)strtol(p, &p, 10);
        }
        n_sess++;
    }
    fclose(sf);

    /* 1. Verify whole-file reconstruction for all files */
    SdbArchive warm_a;
    if (parse_archive(arc, arc_len, &warm_a) != 0) {
        fprintf(stderr, "parse_archive failed\n"); return 1;
    }
    if (warm_a.num_files != n_raw) {
        fprintf(stderr, "file count mismatch\n"); return 1;
    }
    uint8_t chunk_buf[4096];
    uint8_t file_buf[16384];
    for (int f = 0; f < warm_a.num_files; f++) {
        FileEntry *fe = &warm_a.files[f];
        size_t fpos = 0;
        for (int c = 0; c < fe->num_chunks; c++) {
            size_t clen = 0;
            if (decode_chunk(&warm_a, arc, fe->chunk_arc_off[c], fe->chunk_arc_off[c + 1], chunk_buf, sizeof(chunk_buf), &clen) != 0) {
                fprintf(stderr, "decode_chunk failed f=%d c=%d\n", f, c); return 1;
            }
            if (fpos + clen > sizeof(file_buf)) return 1;
            memcpy(file_buf + fpos, chunk_buf, clen);
            fpos += clen;
        }
        if (fpos != raw_lens[f] || memcmp(file_buf, raw_files[f], fpos) != 0) {
            fprintf(stderr, "WHOLE FILE MISMATCH f=%d got=%zu exp=%zu\n", f, fpos, raw_lens[f]);
            return 1;
        }
    }

    /* 2. Verify every held-out slice byte-for-byte */
    uint8_t slice_buf[4096];
    int verified_slices = 0;
    for (int s = 0; s < n_sess; s++) {
        for (int r = 0; r < sessions[s].count; r++) {
            ReadReq rq = sessions[s].reads[r];
            FileEntry *fe = &warm_a.files[rq.file];
            size_t spos = 0;
            for (int c = 0; c < fe->num_chunks; c++) {
                int cs = fe->chunk_raw_start[c];
                int ce = fe->chunk_raw_start[c + 1];
                if (ce <= rq.start || cs >= rq.end) continue;
                size_t clen = 0;
                if (decode_chunk(&warm_a, arc, fe->chunk_arc_off[c], fe->chunk_arc_off[c + 1], chunk_buf, sizeof(chunk_buf), &clen) != 0)
                    return 1;
                int lo = rq.start > cs ? rq.start - cs : 0;
                int hi = rq.end < ce ? rq.end - cs : (int)clen;
                memcpy(slice_buf + spos, chunk_buf + lo, (size_t)(hi - lo));
                spos += (size_t)(hi - lo);
            }
            int exp_len = rq.end - rq.start;
            if ((int)spos != exp_len || memcmp(slice_buf, raw_files[rq.file] + rq.start, (size_t)exp_len) != 0) {
                fprintf(stderr, "SLICE MISMATCH s=%d r=%d\n", s, r);
                return 1;
            }
            verified_slices++;
        }
    }

    /* 3. Benchmark COLD and WARM latency per session (7 rounds x 32 cold / 64 warm reps) */
    const int ROUNDS = 7, COLD_REPS = 32, WARM_REPS = 64;
    double *cold_us = (double *)malloc((size_t)n_sess * sizeof(double));
    double *warm_us = (double *)malloc((size_t)n_sess * sizeof(double));
    volatile uint64_t sink = 0;

    for (int s = 0; s < n_sess; s++) {
        double r_cold[7], r_warm[7];
        for (int rd = 0; rd < ROUNDS; rd++) {
            uint64_t t0 = now_ns();
            for (int rep = 0; rep < COLD_REPS; rep++) {
                SdbArchive a;
                parse_archive(arc, arc_len, &a);
                for (int r = 0; r < sessions[s].count; r++) {
                    ReadReq rq = sessions[s].reads[r];
                    FileEntry *fe = &a.files[rq.file];
                    for (int c = 0; c < fe->num_chunks; c++) {
                        int cs = fe->chunk_raw_start[c], ce = fe->chunk_raw_start[c + 1];
                        if (ce <= rq.start || cs >= rq.end) continue;
                        size_t clen = 0;
                        decode_chunk(&a, arc, fe->chunk_arc_off[c], fe->chunk_arc_off[c + 1], chunk_buf, sizeof(chunk_buf), &clen);
                        sink += chunk_buf[0] + (uint64_t)clen;
                    }
                }
                free_archive(&a);
            }
            r_cold[rd] = (double)(now_ns() - t0) / (1000.0 * COLD_REPS);

            uint64_t t1 = now_ns();
            for (int rep = 0; rep < WARM_REPS; rep++) {
                for (int r = 0; r < sessions[s].count; r++) {
                    ReadReq rq = sessions[s].reads[r];
                    FileEntry *fe = &warm_a.files[rq.file];
                    for (int c = 0; c < fe->num_chunks; c++) {
                        int cs = fe->chunk_raw_start[c], ce = fe->chunk_raw_start[c + 1];
                        if (ce <= rq.start || cs >= rq.end) continue;
                        size_t clen = 0;
                        decode_chunk(&warm_a, arc, fe->chunk_arc_off[c], fe->chunk_arc_off[c + 1], chunk_buf, sizeof(chunk_buf), &clen);
                        sink += chunk_buf[0] + (uint64_t)clen;
                    }
                }
            }
            r_warm[rd] = (double)(now_ns() - t1) / (1000.0 * WARM_REPS);
        }
        qsort(r_cold, ROUNDS, sizeof(double), cmp_double);
        qsort(r_warm, ROUNDS, sizeof(double), cmp_double);
        cold_us[s] = r_cold[ROUNDS / 2];
        warm_us[s] = r_warm[ROUNDS / 2];
    }

    qsort(cold_us, (size_t)n_sess, sizeof(double), cmp_double);
    qsort(warm_us, (size_t)n_sess, sizeof(double), cmp_double);
    double cold_p50 = cold_us[n_sess / 2];
    double cold_p95 = cold_us[(size_t)((n_sess - 1) * 0.95)];
    double warm_p50 = warm_us[n_sess / 2];
    double warm_p95 = warm_us[(size_t)((n_sess - 1) * 0.95)];
    double cold_mean = 0, warm_mean = 0;
    for (int s = 0; s < n_sess; s++) { cold_mean += cold_us[s]; warm_mean += warm_us[s]; }
    cold_mean /= n_sess; warm_mean /= n_sess;

    printf("{\"verified_files\":%d,\"verified_slices\":%d,\"sessions\":%d,"
           "\"cold_p50_us\":%.3f,\"cold_p95_us\":%.3f,\"cold_mean_us\":%.3f,"
           "\"warm_p50_us\":%.3f,\"warm_p95_us\":%.3f,\"warm_mean_us\":%.3f,\"sink\":%llu}\n",
           n_raw, verified_slices, n_sess,
           cold_p50, cold_p95, cold_mean,
           warm_p50, warm_p95, warm_mean, (unsigned long long)sink);

    free_archive(&warm_a);
    free(cold_us); free(warm_us); free(sessions); free(arc);
    for (int i = 0; i < n_raw; i++) free(raw_files[i]);
    return 0;
}
