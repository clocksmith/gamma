/*
 * sr04_decode.c — Compiled C11 SR04 decoder + native C libzstd benchmark & verifier.
 *
 * Supports all SR04 codecs:
 *   0: raw uncompressed chunks
 *   1: plain block-indexed zstd
 *   2: trained-dictionary block-indexed zstd (ZSTD_createDDict_byReference)
 *   5: direct uncompressed contiguous files
 *   6: composed shared BPE-DAG (+ optional local DAG) + canonical Huffman + token-LZ
 *   8: flat-iso shared literal pool (+ identical local DAG) + IDENTICAL Huffman + chunks
 *   9: per-file local-only BPE-DAG + per-file canonical Huffman + token-LZ
 *
 * Build (macOS Homebrew):
 *   clang -O3 -std=c11 -Wall -Wextra -Werror -I/opt/homebrew/include \
 *     -L/opt/homebrew/lib -Wl,-rpath,/opt/homebrew/lib sr04_decode.c -lzstd -o sr04_bench
 *
 * CLI modes:
 *   sr04_bench verify    <archive> <dense:0|1> <sessions_tsv>
 *   sr04_bench bench     <archive> <dense:0|1> <sessions_tsv> <repeats> [--warm]
 *   sr04_bench calibrate <archive> <dense:0|1> [repeats]
 *
 * sessions_tsv format (one query per line, grouped by session_id):
 *   <session_id>\t<path>\t<start>\t<end>
 */

#define _POSIX_C_SOURCE 200809L

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <zstd.h>

#define SR04_FLAG_USE_LZ 1
#define MAX_FILES 4096
#define HASH_SIZE 8192
#define MAX_HUFF_BITS 15
#define MAX_BLOCK_SIZE 65536
#define EXP_ARENA_SIZE 65536

/* ---- Minimal standalone SHA-256 for exact parity verification ---- */

typedef struct {
    uint32_t state[8];
    uint64_t bitlen;
    uint8_t data[64];
    size_t datalen;
} Sha256Ctx;

static const uint32_t SHA256_K[64] = {
    0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u,
    0x3956c25bu, 0x59f111f1u, 0x923f82a4u, 0xab1c5ed5u,
    0xd807aa98u, 0x12835b01u, 0x243185beu, 0x550c7dc3u,
    0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u, 0xc19bf174u,
    0xe49b69c1u, 0xefbe4786u, 0x0fc19dc6u, 0x240ca1ccu,
    0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau,
    0x983e5152u, 0xa831c66du, 0xb00327c8u, 0xbf597fc7u,
    0xc6e00bf3u, 0xd5a79147u, 0x06ca6351u, 0x14292967u,
    0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu, 0x53380d13u,
    0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u,
    0xa2bfe8a1u, 0xa81a664bu, 0xc24b8b70u, 0xc76c51a3u,
    0xd192e819u, 0xd6990624u, 0xf40e3585u, 0x106aa070u,
    0x19a4c116u, 0x1e376c08u, 0x2748774cu, 0x34b0bcb5u,
    0x391c0cb3u, 0x4ed8aa4au, 0x5b9cca4fu, 0x682e6ff3u,
    0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u,
    0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u
};

static inline uint32_t rotr32(uint32_t x, uint32_t n) {
    return (x >> n) | (x << (32u - n));
}

static void sha256_transform(Sha256Ctx *ctx, const uint8_t blk[64]) {
    uint32_t w[64];
    for (int i = 0; i < 16; ++i) {
        w[i] = ((uint32_t)blk[4 * i] << 24) |
               ((uint32_t)blk[4 * i + 1] << 16) |
               ((uint32_t)blk[4 * i + 2] << 8) |
               ((uint32_t)blk[4 * i + 3]);
    }
    for (int i = 16; i < 64; ++i) {
        uint32_t s0 = rotr32(w[i - 15], 7) ^ rotr32(w[i - 15], 18) ^ (w[i - 15] >> 3);
        uint32_t s1 = rotr32(w[i - 2], 17) ^ rotr32(w[i - 2], 19) ^ (w[i - 2] >> 10);
        w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    uint32_t a = ctx->state[0], b = ctx->state[1], c = ctx->state[2], d = ctx->state[3];
    uint32_t e = ctx->state[4], f = ctx->state[5], g = ctx->state[6], h = ctx->state[7];
    for (int i = 0; i < 64; ++i) {
        uint32_t S1 = rotr32(e, 6) ^ rotr32(e, 11) ^ rotr32(e, 25);
        uint32_t ch = (e & f) ^ ((~e) & g);
        uint32_t t1 = h + S1 + ch + SHA256_K[i] + w[i];
        uint32_t S0 = rotr32(a, 2) ^ rotr32(a, 13) ^ rotr32(a, 22);
        uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
        uint32_t t2 = S0 + maj;
        h = g; g = f; f = e; e = d + t1;
        d = c; c = b; b = a; a = t1 + t2;
    }
    ctx->state[0] += a; ctx->state[1] += b; ctx->state[2] += c; ctx->state[3] += d;
    ctx->state[4] += e; ctx->state[5] += f; ctx->state[6] += g; ctx->state[7] += h;
}

static void sha256_init(Sha256Ctx *ctx) {
    ctx->datalen = 0;
    ctx->bitlen = 0;
    ctx->state[0] = 0x6a09e667u; ctx->state[1] = 0xbb67ae85u;
    ctx->state[2] = 0x3c6ef372u; ctx->state[3] = 0xa54ff53au;
    ctx->state[4] = 0x510e527fu; ctx->state[5] = 0x9b05688cu;
    ctx->state[6] = 0x1f83d9abu; ctx->state[7] = 0x5be0cd19u;
}

static void sha256_update(Sha256Ctx *ctx, const uint8_t *data, size_t len) {
    for (size_t i = 0; i < len; ++i) {
        ctx->data[ctx->datalen++] = data[i];
        if (ctx->datalen == 64) {
            sha256_transform(ctx, ctx->data);
            ctx->bitlen += 512;
            ctx->datalen = 0;
        }
    }
}

static void sha256_final_hex(Sha256Ctx *ctx, char out_hex[65]) {
    size_t i = ctx->datalen;
    ctx->bitlen += (uint64_t)ctx->datalen * 8u;
    ctx->data[i++] = 0x80u;
    if (i > 56) {
        while (i < 64) ctx->data[i++] = 0;
        sha256_transform(ctx, ctx->data);
        i = 0;
    }
    while (i < 56) ctx->data[i++] = 0;
    for (int j = 0; j < 8; ++j) {
        ctx->data[63 - j] = (uint8_t)((ctx->bitlen >> (8 * j)) & 0xFFu);
    }
    sha256_transform(ctx, ctx->data);
    static const char HEX[] = "0123456789abcdef";
    for (int j = 0; j < 8; ++j) {
        for (int b = 0; b < 4; ++b) {
            uint8_t byte = (uint8_t)((ctx->state[j] >> (24 - 8 * b)) & 0xFFu);
            out_hex[j * 8 + b * 2]     = HEX[byte >> 4];
            out_hex[j * 8 + b * 2 + 1] = HEX[byte & 0xFu];
        }
    }
    out_hex[64] = '\0';
}

/* ---- Little-endian helpers ---- */

static inline uint16_t rd_u16(const uint8_t *p) {
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}

static inline uint32_t rd_u32(const uint8_t *p) {
    return (uint32_t)p[0] |
           ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) |
           ((uint32_t)p[3] << 24);
}

static inline double now_us(void) {
    struct timespec ts;
#ifdef CLOCK_MONOTONIC_RAW
    clock_gettime(CLOCK_MONOTONIC_RAW, &ts);
#else
    clock_gettime(CLOCK_MONOTONIC, &ts);
#endif
    return (double)ts.tv_sec * 1e6 + (double)ts.tv_nsec * 1e-3;
}

static uint64_t fnv1a_bytes(const uint8_t *p, size_t n) {
    uint64_t h = 14695981039346656037ULL;
    for (size_t i = 0; i < n; ++i) {
        h ^= (uint64_t)p[i];
        h *= 1099511628211ULL;
    }
    return h;
}

/* ---- Core SR04 structures ---- */

typedef struct {
    const uint8_t *path;
    uint16_t path_len;
    uint32_t raw_len;
    uint32_t extra_len;
    uint32_t index_off;
    uint64_t path_hash;
} FileEntry;

typedef struct {
    uint16_t lut[1u << MAX_HUFF_BITS]; /* (len << 8) | sym */
    uint8_t max_l;
    uint8_t use_lz;
    int16_t match_sym;
    uint16_t n_sym;
} HuffTable;

typedef struct {
    const uint8_t *ptr[256];
    uint16_t len[256];
    uint8_t valid[256];
    uint16_t n_leaves;
    uint16_t n_rules;
    uint32_t data_pos;
    uint8_t is_flat;
    uint8_t loaded;
    uint32_t arena_used;
    uint8_t arena[EXP_ARENA_SIZE];
} TokenBank;

typedef struct {
    /* Reusable process-level allocations (fair to both libzstd and SR04) */
    ZSTD_DCtx *zctx;
    FileEntry files[MAX_FILES];
    int32_t hash_slot[HASH_SIZE];
    uint32_t hash_gen[HASH_SIZE];
    uint32_t cur_hash_gen;

    HuffTable shared_huff;
    TokenBank shared_bank;

    HuffTable local_huff;
    TokenBank local_bank;
    uint32_t cached_local_at;

    uint8_t chunk_out[MAX_BLOCK_SIZE];
    uint8_t *out_buf;
    size_t out_cap;
} SR04Scratch;

typedef struct {
    const uint8_t *blob;
    size_t blob_len;
    uint8_t codec;
    uint16_t block_size;
    uint16_t n_files;
    uint32_t core_size;
    uint32_t base_off;
    int dense;
    ZSTD_DDict *ddict;
    SR04Scratch *sc;
} SR04Session;

static int build_huff_lut(const uint8_t *lengths, uint16_t n_sym, HuffTable *ht) {
    if (n_sym == 0 || n_sym > 256) return -1;
    uint16_t count[MAX_HUFF_BITS + 1] = {0};
    uint8_t max_l = 0;
    for (uint16_t s = 0; s < n_sym; ++s) {
        uint8_t l = lengths[s];
        if (l == 0 || l > MAX_HUFF_BITS) return -1;
        count[l]++;
        if (l > max_l) max_l = l;
    }
    uint32_t kraft = 0;
    for (int l = 1; l <= max_l; ++l) {
        kraft += (uint32_t)count[l] << (max_l - l);
    }
    if (kraft > (1u << max_l)) return -1;

    uint32_t next_code[MAX_HUFF_BITS + 1];
    uint32_t code = 0;
    for (int l = 1; l <= max_l; ++l) {
        code <<= 1;
        next_code[l] = code;
        code += count[l];
    }

    uint32_t lut_size = 1u << max_l;
    memset(ht->lut, 0, lut_size * sizeof(uint16_t));
    for (uint16_t s = 0; s < n_sym; ++s) {
        uint8_t l = lengths[s];
        uint32_t c = next_code[l]++;
        uint32_t shift = (uint32_t)(max_l - l);
        uint32_t base = c << shift;
        uint32_t rep = 1u << shift;
        uint16_t entry = (uint16_t)(((uint16_t)l << 8) | s);
        for (uint32_t k = 0; k < rep; ++k) {
            ht->lut[base + k] = entry;
        }
    }
    ht->max_l = max_l;
    ht->n_sym = n_sym;
    return 0;
}

static int parse_band_bank(
    const uint8_t *blob,
    size_t blob_len,
    uint32_t at,
    uint32_t length,
    int is_flat,
    int dense,
    uint16_t block_size,
    HuffTable *ht,
    TokenBank *tb
) {
    if ((size_t)at + (size_t)length > blob_len || length < 6) return -1;
    uint16_t n_leaves = rd_u16(blob + at);
    uint16_t n_rules  = rd_u16(blob + at + 2);
    uint8_t flags     = blob[at + 4];
    uint8_t n_bands   = blob[at + 5];
    if ((uint32_t)n_leaves + (uint32_t)n_rules > 256u) return -1;
    uint32_t hdr_len = 6u + 2u * (uint32_t)n_bands;
    if (hdr_len > length) return -1;
    uint32_t data_pos = at + hdr_len;
    if (!is_flat) {
        if (hdr_len + n_leaves + 2u * n_rules != length) return -1;
    } else {
        if (hdr_len + n_leaves + 2u * (n_rules + 1u) > length) return -1;
    }

    uint8_t lengths[256];
    uint16_t n_sym = 0;
    for (uint8_t i = 0; i < n_bands; ++i) {
        uint8_t cnt = blob[at + 6 + 2 * i];
        uint8_t bl  = blob[at + 6 + 2 * i + 1];
        if (cnt == 0 || bl == 0 || bl > MAX_HUFF_BITS) return -1;
        if ((uint32_t)n_sym + cnt > 256u) return -1;
        for (uint8_t k = 0; k < cnt; ++k) {
            lengths[n_sym++] = bl;
        }
    }
    if (build_huff_lut(lengths, n_sym, ht) != 0) return -1;
    ht->use_lz = (flags & SR04_FLAG_USE_LZ) ? 1 : 0;
    ht->match_sym = ht->use_lz ? (int16_t)(n_sym - 1) : -1;

    tb->n_leaves = n_leaves;
    tb->n_rules  = n_rules;
    tb->data_pos = data_pos;
    tb->is_flat  = (uint8_t)is_flat;
    tb->arena_used = 0;
    memset(tb->valid, 0, sizeof(tb->valid));

    if (dense) {
        for (uint16_t j = 0; j < n_leaves; ++j) {
            tb->ptr[j] = blob + data_pos + j;
            tb->len[j] = 1;
            tb->valid[j] = 1;
        }
        if (is_flat) {
            uint32_t off_pos  = data_pos + n_leaves;
            uint32_t pool_pos = off_pos + 2u * (n_rules + 1u);
            uint32_t bank_end = at + length;
            for (uint16_t r = 0; r < n_rules; ++r) {
                uint16_t lo = rd_u16(blob + off_pos + 2u * r);
                uint16_t hi = rd_u16(blob + off_pos + 2u * (r + 1u));
                if (hi <= lo || pool_pos + hi > bank_end) return -1;
                uint16_t wlen = (uint16_t)(hi - lo);
                if (wlen > block_size) return -1;
                uint16_t idx = (uint16_t)(n_leaves + r);
                tb->ptr[idx] = blob + pool_pos + lo;
                tb->len[idx] = wlen;
                tb->valid[idx] = 1;
            }
        } else {
            uint32_t rule_pos = data_pos + n_leaves;
            for (uint16_t r = 0; r < n_rules; ++r) {
                uint16_t idx = (uint16_t)(n_leaves + r);
                uint8_t a = blob[rule_pos + 2u * r];
                uint8_t b = blob[rule_pos + 2u * r + 1u];
                if (a >= idx || b >= idx || !tb->valid[a] || !tb->valid[b]) return -1;
                uint16_t la = tb->len[a], lb = tb->len[b];
                uint32_t tot = (uint32_t)la + (uint32_t)lb;
                if (tot > block_size || tb->arena_used + tot > EXP_ARENA_SIZE) return -1;
                uint8_t *dst = tb->arena + tb->arena_used;
                memcpy(dst, tb->ptr[a], la);
                memcpy(dst + la, tb->ptr[b], lb);
                tb->ptr[idx] = dst;
                tb->len[idx] = (uint16_t)tot;
                tb->valid[idx] = 1;
                tb->arena_used += tot;
            }
        }
    }
    tb->loaded = 1;
    return 0;
}

static int parse_local_dag_bank(
    const uint8_t *blob,
    size_t blob_len,
    uint32_t at,
    uint32_t length,
    int dense,
    uint16_t block_size,
    const TokenBank *shared,
    TokenBank *local
) {
    local->n_leaves = 0;
    local->n_rules = 0;
    local->data_pos = at;
    local->is_flat = 0;
    local->arena_used = 0;
    memset(local->valid, 0, sizeof(local->valid));
    if (length == 0) {
        local->loaded = 1;
        return 0;
    }
    if ((size_t)at + (size_t)length > blob_len || length < 4) return -1;
    uint16_t n_leaves = rd_u16(blob + at);
    uint16_t n_rules  = rd_u16(blob + at + 2);
    if ((uint32_t)n_leaves + (uint32_t)n_rules > 256u) return -1;
    if (4u + n_leaves + 2u * n_rules != length) return -1;
    local->n_leaves = n_leaves;
    local->n_rules = n_rules;
    local->data_pos = at + 4u;

    if (dense) {
        uint16_t k = (uint16_t)(shared->n_leaves + shared->n_rules);
        for (uint16_t j = 0; j < n_leaves; ++j) {
            local->ptr[j] = blob + local->data_pos + j;
            local->len[j] = 1;
            local->valid[j] = 1;
        }
        uint32_t rule_pos = local->data_pos + n_leaves;
        for (uint16_t r = 0; r < n_rules; ++r) {
            uint16_t j = (uint16_t)(n_leaves + r);
            uint16_t tok_id = (uint16_t)(k + j);
            uint8_t a = blob[rule_pos + 2u * r];
            uint8_t b = blob[rule_pos + 2u * r + 1u];
            if (a >= tok_id || b >= tok_id) return -1;
            const uint8_t *pa = (a < k) ? shared->ptr[a] : local->ptr[a - k];
            uint16_t la       = (a < k) ? shared->len[a] : local->len[a - k];
            const uint8_t *pb = (b < k) ? shared->ptr[b] : local->ptr[b - k];
            uint16_t lb       = (b < k) ? shared->len[b] : local->len[b - k];
            uint32_t tot = (uint32_t)la + (uint32_t)lb;
            if (tot > block_size || local->arena_used + tot > EXP_ARENA_SIZE) return -1;
            uint8_t *dst = local->arena + local->arena_used;
            memcpy(dst, pa, la);
            memcpy(dst + la, pb, lb);
            local->ptr[j] = dst;
            local->len[j] = (uint16_t)tot;
            local->valid[j] = 1;
            local->arena_used += tot;
        }
    }
    local->loaded = 1;
    return 0;
}

static int resolve_token_lazy(
    const SR04Session *sess,
    TokenBank *shared,
    TokenBank *local,
    uint16_t t,
    const uint8_t **out_ptr,
    uint16_t *out_len
) {
    uint16_t k = (uint16_t)(shared->n_leaves + shared->n_rules);
    TokenBank *tb = (t < k) ? shared : local;
    uint16_t j = (t < k) ? t : (uint16_t)(t - k);
    if (j >= (uint16_t)(tb->n_leaves + tb->n_rules)) return -1;
    if (tb->valid[j]) {
        *out_ptr = tb->ptr[j];
        *out_len = tb->len[j];
        return 0;
    }
    if (j < tb->n_leaves) {
        tb->ptr[j] = sess->blob + tb->data_pos + j;
        tb->len[j] = 1;
        tb->valid[j] = 1;
        *out_ptr = tb->ptr[j];
        *out_len = 1;
        return 0;
    }
    uint16_t r = (uint16_t)(j - tb->n_leaves);
    if (tb->is_flat) {
        uint32_t off_pos  = tb->data_pos + tb->n_leaves;
        uint32_t pool_pos = off_pos + 2u * (tb->n_rules + 1u);
        uint16_t lo = rd_u16(sess->blob + off_pos + 2u * r);
        uint16_t hi = rd_u16(sess->blob + off_pos + 2u * (r + 1u));
        if (hi <= lo || pool_pos + hi > sess->base_off + sess->core_size) return -1;
        uint16_t wlen = (uint16_t)(hi - lo);
        if (wlen > sess->block_size) return -1;
        tb->ptr[j] = sess->blob + pool_pos + lo;
        tb->len[j] = wlen;
        tb->valid[j] = 1;
        *out_ptr = tb->ptr[j];
        *out_len = wlen;
        return 0;
    }
    uint32_t rule_pos = tb->data_pos + tb->n_leaves + 2u * r;
    uint8_t a = sess->blob[rule_pos];
    uint8_t b = sess->blob[rule_pos + 1u];
    if (a >= t || b >= t) return -1;
    const uint8_t *pa = NULL, *pb = NULL;
    uint16_t la = 0, lb = 0;
    if (resolve_token_lazy(sess, shared, local, a, &pa, &la) != 0) return -1;
    if (resolve_token_lazy(sess, shared, local, b, &pb, &lb) != 0) return -1;
    uint32_t tot = (uint32_t)la + (uint32_t)lb;
    if (tot > sess->block_size || tb->arena_used + tot > EXP_ARENA_SIZE) return -1;
    uint8_t *dst = tb->arena + tb->arena_used;
    memcpy(dst, pa, la);
    memcpy(dst + la, pb, lb);
    tb->ptr[j] = dst;
    tb->len[j] = (uint16_t)tot;
    tb->valid[j] = 1;
    tb->arena_used += tot;
    *out_ptr = dst;
    *out_len = (uint16_t)tot;
    return 0;
}

static inline uint32_t peek_msb_bits(const uint8_t *data, size_t len, size_t bitpos, uint8_t width) {
    size_t bi = bitpos >> 3;
    uint32_t bo = (uint32_t)(bitpos & 7u);
    uint32_t b0 = (bi < len)     ? (uint32_t)data[bi]     : 0u;
    uint32_t b1 = (bi + 1 < len) ? (uint32_t)data[bi + 1] : 0u;
    uint32_t b2 = (bi + 2 < len) ? (uint32_t)data[bi + 2] : 0u;
    uint32_t word = (b0 << 16) | (b1 << 8) | b2;
    return (word >> (24u - bo - width)) & ((1u << width) - 1u);
}

static int decode_huff_lz_chunk(
    const SR04Session *sess,
    const uint8_t *payload,
    size_t payload_len,
    uint32_t raw_len,
    const HuffTable *ht,
    TokenBank *shared,
    TokenBank *local,
    uint8_t *out
) {
    size_t bitpos = 0;
    const size_t total_bits = payload_len * 8u;
    const uint8_t max_l = ht->max_l;
    const uint8_t use_lz = ht->use_lz;
    const int16_t match_sym = ht->match_sym;
    const uint16_t *lut = ht->lut;
    const uint16_t k = (uint16_t)(shared->n_leaves + shared->n_rules);
    const int fast_dense = sess->dense;

    uint16_t tokens[MAX_BLOCK_SIZE];
    uint32_t n_tok = 0;
    uint32_t out_len = 0;

    while (out_len < raw_len) {
        if (bitpos >= total_bits) return -1;
        uint32_t peek = peek_msb_bits(payload, payload_len, bitpos, max_l);
        uint16_t ent = lut[peek];
        uint32_t blen = (uint32_t)(ent >> 8);
        if (blen == 0 || bitpos + blen > total_bits) return -1;
        bitpos += blen;
        uint16_t sym = (uint16_t)(ent & 0xFFu);

        if (use_lz && (int16_t)sym == match_sym) {
            if (n_tok == 0) return -1;
            uint32_t dbits = (n_tok > 1u) ? (32u - (uint32_t)__builtin_clz(n_tok - 1u)) : 0u;
            if (bitpos + dbits + 4u > total_bits) return -1;
            uint32_t dist = (dbits ? peek_msb_bits(payload, payload_len, bitpos, (uint8_t)dbits) : 0u) + 1u;
            bitpos += dbits;
            uint32_t mlen = peek_msb_bits(payload, payload_len, bitpos, 4u) + 2u;
            bitpos += 4u;
            if (dist > n_tok) return -1;
            for (uint32_t m = 0; m < mlen; ++m) {
                if (n_tok >= MAX_BLOCK_SIZE) return -1;
                uint16_t tok = tokens[n_tok - dist];
                tokens[n_tok++] = tok;
                const uint8_t *wptr = NULL;
                uint16_t wlen = 0;
                if (fast_dense) {
                    if (tok < k) {
                        wptr = shared->ptr[tok];
                        wlen = shared->len[tok];
                    } else {
                        uint16_t j = (uint16_t)(tok - k);
                        if (j >= local->n_leaves + local->n_rules) return -1;
                        wptr = local->ptr[j];
                        wlen = local->len[j];
                    }
                } else {
                    if (resolve_token_lazy(sess, shared, local, tok, &wptr, &wlen) != 0) return -1;
                }
                if (out_len + wlen > raw_len) return -1;
                memcpy(out + out_len, wptr, wlen);
                out_len += wlen;
            }
        } else {
            if (n_tok >= MAX_BLOCK_SIZE) return -1;
            tokens[n_tok++] = sym;
            const uint8_t *wptr = NULL;
            uint16_t wlen = 0;
            if (fast_dense) {
                if (sym < k) {
                    wptr = shared->ptr[sym];
                    wlen = shared->len[sym];
                } else {
                    uint16_t j = (uint16_t)(sym - k);
                    if (j >= local->n_leaves + local->n_rules) return -1;
                    wptr = local->ptr[j];
                    wlen = local->len[j];
                }
            } else {
                if (resolve_token_lazy(sess, shared, local, sym, &wptr, &wlen) != 0) return -1;
            }
            if (out_len + wlen > raw_len) return -1;
            memcpy(out + out_len, wptr, wlen);
            out_len += wlen;
        }
    }

    size_t rem = total_bits - bitpos;
    if (rem >= 8u) return -1;
    if (rem > 0u) {
        if (peek_msb_bits(payload, payload_len, bitpos, (uint8_t)rem) != 0u) return -1;
    }
    return (out_len == raw_len) ? 0 : -1;
}

static int sr04_session_open(SR04Session *sess, SR04Scratch *sc, const uint8_t *blob, size_t blob_len, int dense) {
    if (blob_len < 13) return -1;
    if (memcmp(blob, "SR04", 4) != 0) return -1;
    sess->blob = blob;
    sess->blob_len = blob_len;
    sess->codec = blob[4];
    sess->block_size = rd_u16(blob + 5);
    sess->n_files = rd_u16(blob + 7);
    sess->core_size = rd_u32(blob + 9);
    sess->dense = dense;
    sess->ddict = NULL;
    sess->sc = sc;

    if (sess->n_files > MAX_FILES) return -1;
    if ((sess->codec == 5) != (sess->block_size == 0)) return -1;
    if ((uint32_t)sess->block_size > MAX_BLOCK_SIZE) return -1;

    sc->cur_hash_gen++;
    if (sc->cur_hash_gen == 0) {
        memset(sc->hash_gen, 0, sizeof(sc->hash_gen));
        sc->cur_hash_gen = 1;
    }
    sc->shared_bank.loaded = 0;
    sc->local_bank.loaded = 0;
    sc->cached_local_at = UINT32_MAX;

    size_t pos = 13;
    for (uint16_t i = 0; i < sess->n_files; ++i) {
        if (pos + 2 > blob_len) return -1;
        uint16_t plen = rd_u16(blob + pos);
        pos += 2;
        if (pos + plen + 12 > blob_len) return -1;
        const uint8_t *pp = blob + pos;
        pos += plen;
        uint32_t raw_len   = rd_u32(blob + pos);
        uint32_t extra_len = rd_u32(blob + pos + 4);
        uint32_t index_off = rd_u32(blob + pos + 8);
        pos += 12;

        uint64_t h = fnv1a_bytes(pp, plen);
        FileEntry *fe = &sc->files[i];
        fe->path = pp;
        fe->path_len = plen;
        fe->raw_len = raw_len;
        fe->extra_len = extra_len;
        fe->index_off = index_off;
        fe->path_hash = h;

        uint32_t slot = (uint32_t)(h & (HASH_SIZE - 1u));
        while (sc->hash_gen[slot] == sc->cur_hash_gen) {
            slot = (slot + 1u) & (HASH_SIZE - 1u);
        }
        sc->hash_gen[slot] = sc->cur_hash_gen;
        sc->hash_slot[slot] = (int32_t)i;
    }
    sess->base_off = (uint32_t)pos;
    if ((size_t)sess->base_off + (size_t)sess->core_size > blob_len) return -1;
    return 0;
}

static void sr04_session_close(SR04Session *sess) {
    if (sess->ddict != NULL) {
        ZSTD_freeDDict(sess->ddict);
        sess->ddict = NULL;
    }
}

static const FileEntry *sr04_find_file(const SR04Session *sess, const char *path, size_t plen, uint64_t h) {
    const SR04Scratch *sc = sess->sc;
    uint32_t slot = (uint32_t)(h & (HASH_SIZE - 1u));
    while (sc->hash_gen[slot] == sc->cur_hash_gen) {
        const FileEntry *fe = &sc->files[sc->hash_slot[slot]];
        if (fe->path_hash == h && fe->path_len == plen && memcmp(fe->path, path, plen) == 0) {
            return fe;
        }
        slot = (slot + 1u) & (HASH_SIZE - 1u);
    }
    return NULL;
}

static int sr04_ensure_capacity(SR04Scratch *sc, size_t need) {
    if (need <= sc->out_cap) return 0;
    size_t cap = sc->out_cap ? sc->out_cap * 2u : 65536u;
    while (cap < need) cap *= 2u;
    uint8_t *nb = (uint8_t *)realloc(sc->out_buf, cap);
    if (!nb) return -1;
    sc->out_buf = nb;
    sc->out_cap = cap;
    return 0;
}

static int sr04_read_range(
    SR04Session *sess,
    const FileEntry *fe,
    uint32_t start,
    uint32_t end,
    uint8_t **out_ptr,
    size_t *out_len
) {
    if (start >= end || end > fe->raw_len) return -1;
    SR04Scratch *sc = sess->sc;
    size_t want = (size_t)(end - start);
    if (sr04_ensure_capacity(sc, want) != 0) return -1;

    if (sess->codec == 5) {
        size_t at = (size_t)fe->index_off + (size_t)start;
        if (at + want > sess->blob_len) return -1;
        memcpy(sc->out_buf, sess->blob + at, want);
        *out_ptr = sc->out_buf;
        *out_len = want;
        return 0;
    }

    uint32_t bs = sess->block_size;
    uint32_t b_lo = start / bs;
    uint32_t b_hi = (end - 1u) / bs;
    size_t written = 0;

    if (sess->codec == 2 && sess->ddict == NULL) {
        sess->ddict = ZSTD_createDDict(sess->blob + sess->base_off, sess->core_size);
        if (!sess->ddict) return -1;
    }
    if ((sess->codec == 6 || sess->codec == 8) && !sc->shared_bank.loaded) {
        if (parse_band_bank(
                sess->blob, sess->blob_len, sess->base_off, sess->core_size,
                (sess->codec == 8), sess->dense, sess->block_size,
                &sc->shared_huff, &sc->shared_bank) != 0) {
            return -1;
        }
    }
    if (sess->codec == 6 || sess->codec == 8) {
        uint32_t loc_at = fe->index_off - fe->extra_len;
        if (!sc->local_bank.loaded || sc->cached_local_at != loc_at) {
            if (parse_local_dag_bank(
                    sess->blob, sess->blob_len, loc_at, fe->extra_len,
                    sess->dense, sess->block_size, &sc->shared_bank, &sc->local_bank) != 0) {
                return -1;
            }
            sc->cached_local_at = loc_at;
        }
    } else if (sess->codec == 9) {
        uint32_t loc_at = fe->index_off - fe->extra_len;
        if (!sc->local_bank.loaded || sc->cached_local_at != loc_at) {
            sc->shared_bank.n_leaves = 0;
            sc->shared_bank.n_rules = 0;
            if (parse_band_bank(
                    sess->blob, sess->blob_len, loc_at, fe->extra_len,
                    0, 1, sess->block_size,
                    &sc->local_huff, &sc->local_bank) != 0) {
                return -1;
            }
            sc->cached_local_at = loc_at;
        }
    }

    for (uint32_t bi = b_lo; bi <= b_hi; ++bi) {
        size_t off_at = (size_t)fe->index_off + 4u * (size_t)bi;
        if (off_at + 8u > sess->blob_len) return -1;
        uint32_t lo = rd_u32(sess->blob + off_at);
        uint32_t hi = rd_u32(sess->blob + off_at + 4u);
        if (hi < lo || (size_t)hi > sess->blob_len) return -1;
        uint32_t bstart = bi * bs;
        uint32_t n = (fe->raw_len - bstart < bs) ? (fe->raw_len - bstart) : bs;
        const uint8_t *payload = sess->blob + lo;
        size_t plen = (size_t)(hi - lo);

        if (sess->codec == 0) {
            if (plen != n) return -1;
            memcpy(sc->chunk_out, payload, n);
        } else if (sess->codec == 1) {
            size_t rc = ZSTD_decompressDCtx(sc->zctx, sc->chunk_out, n, payload, plen);
            if (ZSTD_isError(rc) || rc != n) return -1;
        } else if (sess->codec == 2) {
            size_t rc = ZSTD_decompress_usingDDict(sc->zctx, sc->chunk_out, n, payload, plen, sess->ddict);
            if (ZSTD_isError(rc) || rc != n) return -1;
        } else if (sess->codec == 6 || sess->codec == 8) {
            if (decode_huff_lz_chunk(
                    sess, payload, plen, n,
                    &sc->shared_huff, &sc->shared_bank, &sc->local_bank,
                    sc->chunk_out) != 0) {
                return -1;
            }
        } else if (sess->codec == 9) {
            if (decode_huff_lz_chunk(
                    sess, payload, plen, n,
                    &sc->local_huff, &sc->shared_bank, &sc->local_bank,
                    sc->chunk_out) != 0) {
                return -1;
            }
        } else {
            return -1;
        }

        uint32_t s_off = (start > bstart) ? (start - bstart) : 0u;
        uint32_t e_off = (end - bstart < n) ? (end - bstart) : n;
        size_t take = (size_t)(e_off - s_off);
        memcpy(sc->out_buf + written, sc->chunk_out + s_off, take);
        written += take;
    }

    if (written != want) return -1;
    *out_ptr = sc->out_buf;
    *out_len = written;
    return 0;
}

/* ---- Session TSV loader ---- */

typedef struct {
    char *path;
    size_t path_len;
    uint64_t path_hash;
    uint32_t start;
    uint32_t end;
} Visit;

typedef struct {
    char *id;
    Visit *visits;
    size_t n_visits;
    size_t cap_visits;
} SessionSpec;

static uint8_t *slurp_file(const char *path, size_t *out_len) {
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    if (fseek(f, 0, SEEK_END) != 0) { fclose(f); return NULL; }
    long sz = ftell(f);
    if (sz < 0) { fclose(f); return NULL; }
    rewind(f);
    uint8_t *buf = (uint8_t *)malloc((size_t)sz + 1u);
    if (!buf) { fclose(f); return NULL; }
    if (sz > 0 && fread(buf, 1, (size_t)sz, f) != (size_t)sz) {
        free(buf);
        fclose(f);
        return NULL;
    }
    buf[sz] = 0;
    fclose(f);
    *out_len = (size_t)sz;
    return buf;
}

static int load_sessions_tsv(const char *path, SessionSpec **out_sess, size_t *out_n) {
    FILE *f = fopen(path, "r");
    if (!f) return -1;
    SessionSpec *arr = NULL;
    size_t n = 0, cap = 0;
    char line[8192];
    while (fgets(line, sizeof(line), f)) {
        size_t ll = strlen(line);
        while (ll > 0 && (line[ll - 1] == '\n' || line[ll - 1] == '\r')) line[--ll] = '\0';
        if (ll == 0 || line[0] == '#') continue;
        char *t1 = strchr(line, '\t');
        if (!t1) { fclose(f); return -1; }
        *t1++ = '\0';
        char *t2 = strchr(t1, '\t');
        if (!t2) { fclose(f); return -1; }
        *t2++ = '\0';
        char *t3 = strchr(t2, '\t');
        if (!t3) { fclose(f); return -1; }
        *t3++ = '\0';

        uint32_t s = (uint32_t)strtoul(t2, NULL, 10);
        uint32_t e = (uint32_t)strtoul(t3, NULL, 10);

        SessionSpec *cur = NULL;
        if (n > 0 && strcmp(arr[n - 1].id, line) == 0) {
            cur = &arr[n - 1];
        } else {
            if (n == cap) {
                cap = cap ? cap * 2u : 64u;
                arr = (SessionSpec *)realloc(arr, cap * sizeof(SessionSpec));
                if (!arr) { fclose(f); return -1; }
            }
            cur = &arr[n++];
            cur->id = strdup(line);
            cur->visits = NULL;
            cur->n_visits = 0;
            cur->cap_visits = 0;
        }
        if (cur->n_visits == cur->cap_visits) {
            cur->cap_visits = cur->cap_visits ? cur->cap_visits * 2u : 8u;
            cur->visits = (Visit *)realloc(cur->visits, cur->cap_visits * sizeof(Visit));
            if (!cur->visits) { fclose(f); return -1; }
        }
        Visit *v = &cur->visits[cur->n_visits++];
        v->path = strdup(t1);
        v->path_len = strlen(t1);
        v->path_hash = fnv1a_bytes((const uint8_t *)t1, v->path_len);
        v->start = s;
        v->end = e;
    }
    fclose(f);
    *out_sess = arr;
    *out_n = n;
    return 0;
}

static int cmp_double(const void *a, const void *b) {
    double da = *(const double *)a;
    double db = *(const double *)b;
    return (da < db) ? -1 : (da > db ? 1 : 0);
}

static double percentile_sorted(const double *xs, size_t n, double p) {
    if (n == 0) return 0.0;
    double idx = p * (double)(n - 1);
    size_t lo = (size_t)idx;
    size_t hi = (lo + 1 < n) ? lo + 1 : lo;
    double frac = idx - (double)lo;
    return xs[lo] * (1.0 - frac) + xs[hi] * frac;
}

static int run_verify(const uint8_t *blob, size_t blob_len, int dense, const char *tsv_path, SR04Scratch *sc) {
    SessionSpec *sessions = NULL;
    size_t n_sess = 0;
    if (load_sessions_tsv(tsv_path, &sessions, &n_sess) != 0) {
        fprintf(stderr, "error: failed to load %s\n", tsv_path);
        return 1;
    }
    for (size_t i = 0; i < n_sess; ++i) {
        SR04Session sess;
        if (sr04_session_open(&sess, sc, blob, blob_len, dense) != 0) {
            fprintf(stderr, "error: session_open failed on %s\n", sessions[i].id);
            return 1;
        }
        Sha256Ctx sha;
        sha256_init(&sha);
        size_t total_out = 0;
        for (size_t j = 0; j < sessions[i].n_visits; ++j) {
            const Visit *v = &sessions[i].visits[j];
            const FileEntry *fe = sr04_find_file(&sess, v->path, v->path_len, v->path_hash);
            if (!fe) {
                fprintf(stderr, "error: missing file %s\n", v->path);
                sr04_session_close(&sess);
                return 1;
            }
            uint8_t *out = NULL;
            size_t olen = 0;
            if (sr04_read_range(&sess, fe, v->start, v->end, &out, &olen) != 0) {
                fprintf(stderr, "error: decode failed session=%s file=%s [%u,%u)\n",
                        sessions[i].id, v->path, v->start, v->end);
                sr04_session_close(&sess);
                return 1;
            }
            sha256_update(&sha, out, olen);
            total_out += olen;
        }
        sr04_session_close(&sess);
        char hex[65];
        sha256_final_hex(&sha, hex);
        printf("{\"session_id\":\"%s\",\"bytes\":%zu,\"sha256\":\"%s\"}\n", sessions[i].id, total_out, hex);
    }
    return 0;
}

static int run_bench(
    const uint8_t *blob,
    size_t blob_len,
    int dense,
    const char *tsv_path,
    int repeats,
    int warm_mode,
    SR04Scratch *sc
) {
    SessionSpec *sessions = NULL;
    size_t n_sess = 0;
    if (load_sessions_tsv(tsv_path, &sessions, &n_sess) != 0) {
        fprintf(stderr, "error: failed to load %s\n", tsv_path);
        return 1;
    }
    if (repeats < 1) repeats = 1;
    double *rep_buf = (double *)malloc((size_t)repeats * sizeof(double));
    double *sess_meds = (double *)malloc((n_sess ? n_sess : 1u) * sizeof(double));
    if (!rep_buf || !sess_meds) return 1;

    uint64_t anti_dce = 0;

    /* One untimed warmup pass on session 0 so instruction cache & libzstd tables are hot */
    if (n_sess > 0) {
        SR04Session ws;
        if (sr04_session_open(&ws, sc, blob, blob_len, dense) != 0) return 1;
        for (size_t j = 0; j < sessions[0].n_visits; ++j) {
            const Visit *v = &sessions[0].visits[j];
            const FileEntry *fe = sr04_find_file(&ws, v->path, v->path_len, v->path_hash);
            uint8_t *out = NULL;
            size_t olen = 0;
            if (!fe || sr04_read_range(&ws, fe, v->start, v->end, &out, &olen) != 0) {
                sr04_session_close(&ws);
                return 1;
            }
            if (olen > 0) anti_dce ^= out[0] ^ out[olen - 1];
        }
        sr04_session_close(&ws);
    }

    SR04Session warm_sess;
    if (warm_mode) {
        if (sr04_session_open(&warm_sess, sc, blob, blob_len, dense) != 0) return 1;
        /* Pre-warm shared bank / ddict by decoding 1 byte of file 0 */
        if (warm_sess.n_files > 0 && sc->files[0].raw_len > 0) {
            uint8_t *out = NULL;
            size_t olen = 0;
            if (sr04_read_range(&warm_sess, &sc->files[0], 0, 1, &out, &olen) != 0) return 1;
        }
    }

    /* Choose inner batch size so every repeat spans >= ~100 us (eliminating timer quantization)
     * while executing full cold session open -> decode -> close on every single inner iteration. */
    const int inner_iters = 32;
    double sum_med = 0.0;
    for (size_t i = 0; i < n_sess; ++i) {
        for (int r = 0; r < repeats; ++r) {
            double t0 = now_us();
            for (int it = 0; it < inner_iters; ++it) {
                if (!warm_mode) {
                    SR04Session sess;
                    if (sr04_session_open(&sess, sc, blob, blob_len, dense) != 0) return 1;
                    for (size_t j = 0; j < sessions[i].n_visits; ++j) {
                        const Visit *v = &sessions[i].visits[j];
                        const FileEntry *fe = sr04_find_file(&sess, v->path, v->path_len, v->path_hash);
                        uint8_t *out = NULL;
                        size_t olen = 0;
                        if (!fe || sr04_read_range(&sess, fe, v->start, v->end, &out, &olen) != 0) {
                            sr04_session_close(&sess);
                            return 1;
                        }
                        if (olen > 0) anti_dce = (anti_dce * 1315423911ULL) ^ out[0] ^ out[olen - 1];
                    }
                    sr04_session_close(&sess);
                } else {
                    for (size_t j = 0; j < sessions[i].n_visits; ++j) {
                        const Visit *v = &sessions[i].visits[j];
                        const FileEntry *fe = sr04_find_file(&warm_sess, v->path, v->path_len, v->path_hash);
                        uint8_t *out = NULL;
                        size_t olen = 0;
                        if (!fe || sr04_read_range(&warm_sess, fe, v->start, v->end, &out, &olen) != 0) return 1;
                        if (olen > 0) anti_dce = (anti_dce * 1315423911ULL) ^ out[0] ^ out[olen - 1];
                    }
                }
            }
            double t1 = now_us();
            rep_buf[r] = (t1 - t0) / (double)inner_iters;
        }
        qsort(rep_buf, (size_t)repeats, sizeof(double), cmp_double);
        double med = percentile_sorted(rep_buf, (size_t)repeats, 0.50);
        sess_meds[i] = med;
        sum_med += med;
        printf("{\"type\":\"session\",\"session_id\":\"%s\",\"us\":%.4f}\n", sessions[i].id, med);
    }

    if (warm_mode) {
        sr04_session_close(&warm_sess);
    }

    qsort(sess_meds, n_sess, sizeof(double), cmp_double);
    double p50 = percentile_sorted(sess_meds, n_sess, 0.50);
    double p95 = percentile_sorted(sess_meds, n_sess, 0.95);
    double p99 = percentile_sorted(sess_meds, n_sess, 0.99);
    double mx  = n_sess ? sess_meds[n_sess - 1] : 0.0;
    double avg = n_sess ? (sum_med / (double)n_sess) : 0.0;
    printf(
        "{\"type\":\"summary\",\"n_sessions\":%zu,\"mode\":\"%s\",\"p50_us\":%.3f,\"p95_us\":%.3f,\"p99_us\":%.3f,\"mean_us\":%.3f,\"max_us\":%.3f,\"checksum\":%llu}\n",
        n_sess, warm_mode ? "warm" : "cold", p50, p95, p99, avg, mx, (unsigned long long)anti_dce
    );
    free(rep_buf);
    free(sess_meds);
    return 0;
}

static int run_calibrate(const uint8_t *blob, size_t blob_len, int dense, int repeats, SR04Scratch *sc) {
    /* Pure build-time calibration using ONLY the archive itself (zero query info):
     *   t_one  = cold 1-block read on file 0
     *   t_full = cold full-archive scan across all blocks
     *   t_per_block = max(0, (t_full - t_one) / max(1, total_blocks - 1))
     *   t_init      = max(0, t_one - t_per_block)
     */
    if (repeats < 3) repeats = 9;
    SR04Session probe;
    if (sr04_session_open(&probe, sc, blob, blob_len, dense) != 0) return 1;
    uint16_t n_files = probe.n_files;
    uint32_t bs = probe.block_size ? probe.block_size : 256u;
    size_t total_blocks = 0;
    size_t total_raw = 0;
    for (uint16_t i = 0; i < n_files; ++i) {
        total_raw += sc->files[i].raw_len;
        total_blocks += (sc->files[i].raw_len + bs - 1u) / bs;
    }
    sr04_session_close(&probe);
    if (n_files == 0 || total_blocks == 0) return 1;

    double *t1s = (double *)malloc((size_t)repeats * sizeof(double));
    double *tfs = (double *)malloc((size_t)repeats * sizeof(double));
    if (!t1s || !tfs) return 1;
    uint64_t anti = 0;

    const int cal_one_iters = 64;
    const int cal_full_iters = 4;
    for (int r = -1; r < repeats; ++r) {
        /* 1-block cold read (batched for sub-microsecond precision) */
        double a0 = now_us();
        for (int it = 0; it < cal_one_iters; ++it) {
            SR04Session s1;
            if (sr04_session_open(&s1, sc, blob, blob_len, dense) != 0) return 1;
            uint32_t end0 = (sc->files[0].raw_len < bs) ? sc->files[0].raw_len : bs;
            uint8_t *out = NULL;
            size_t olen = 0;
            if (sr04_read_range(&s1, &sc->files[0], 0, end0, &out, &olen) != 0) return 1;
            if (olen) anti ^= out[0];
            sr04_session_close(&s1);
        }
        double a1 = now_us();

        /* Full-archive cold scan */
        double b0 = now_us();
        for (int it = 0; it < cal_full_iters; ++it) {
            SR04Session sf;
            if (sr04_session_open(&sf, sc, blob, blob_len, dense) != 0) return 1;
            uint8_t *out = NULL;
            size_t olen = 0;
            for (uint16_t i = 0; i < sf.n_files; ++i) {
                if (sr04_read_range(&sf, &sc->files[i], 0, sc->files[i].raw_len, &out, &olen) != 0) return 1;
                if (olen) anti ^= out[olen - 1];
            }
            sr04_session_close(&sf);
        }
        double b1 = now_us();

        if (r >= 0) {
            t1s[r] = (a1 - a0) / (double)cal_one_iters;
            tfs[r] = (b1 - b0) / (double)cal_full_iters;
        }
    }

    qsort(t1s, (size_t)repeats, sizeof(double), cmp_double);
    qsort(tfs, (size_t)repeats, sizeof(double), cmp_double);
    double med_one  = percentile_sorted(t1s, (size_t)repeats, 0.50);
    double med_full = percentile_sorted(tfs, (size_t)repeats, 0.50);
    double per_blk  = (total_blocks > 1u && med_full > med_one)
                        ? (med_full - med_one) / (double)(total_blocks - 1u)
                        : (med_full / (double)total_blocks);
    double init_us  = (med_one > per_blk) ? (med_one - per_blk) : 0.0;
    double per_kb   = (total_raw > 0u && med_full > init_us)
                        ? ((med_full - init_us) * 1024.0 / (double)total_raw)
                        : 0.0;

    printf(
        "{\"type\":\"calibrate\",\"n_files\":%u,\"total_blocks\":%zu,\"total_raw\":%zu,\"t_one_us\":%.3f,\"t_full_us\":%.3f,\"t_init_us\":%.3f,\"t_per_block_us\":%.4f,\"t_per_kb_us\":%.4f,\"checksum\":%llu}\n",
        n_files, total_blocks, total_raw, med_one, med_full, init_us, per_blk, per_kb, (unsigned long long)anti
    );
    free(t1s);
    free(tfs);
    return 0;
}

int main(int argc, char **argv) {
    if (argc < 4) {
        fprintf(stderr, "usage:\n"
                        "  %s verify    <archive> <dense:0|1> <sessions_tsv>\n"
                        "  %s bench     <archive> <dense:0|1> <sessions_tsv> <repeats> [--warm]\n"
                        "  %s calibrate <archive> <dense:0|1> [repeats]\n",
                argv[0], argv[0], argv[0]);
        return 2;
    }
    const char *cmd = argv[1];
    const char *arch_path = argv[2];
    int dense = atoi(argv[3]);

    size_t blob_len = 0;
    uint8_t *blob = slurp_file(arch_path, &blob_len);
    if (!blob) {
        fprintf(stderr, "error: cannot read archive %s\n", arch_path);
        return 1;
    }

    SR04Scratch *sc = (SR04Scratch *)calloc(1, sizeof(SR04Scratch));
    if (!sc) { free(blob); return 1; }
    sc->zctx = ZSTD_createDCtx();
    if (!sc->zctx) { free(sc); free(blob); return 1; }

    int rc = 2;
    if (strcmp(cmd, "verify") == 0 && argc >= 5) {
        rc = run_verify(blob, blob_len, dense, argv[4], sc);
    } else if (strcmp(cmd, "bench") == 0 && argc >= 6) {
        int repeats = atoi(argv[5]);
        int warm = (argc >= 7 && strcmp(argv[6], "--warm") == 0) ? 1 : 0;
        rc = run_bench(blob, blob_len, dense, argv[4], repeats, warm, sc);
    } else if (strcmp(cmd, "calibrate") == 0) {
        int repeats = (argc >= 5) ? atoi(argv[4]) : 9;
        rc = run_calibrate(blob, blob_len, dense, repeats, sc);
    } else {
        fprintf(stderr, "error: unknown mode or missing arguments\n");
        rc = 2;
    }

    ZSTD_freeDCtx(sc->zctx);
    free(sc->out_buf);
    free(sc);
    free(blob);
    return rc;
}
