
/* ================= WWB1 Part 2: independent Codex implementation =================
 * Append to Part 1. Predictor updates are integer-only after init_tables().
 * The wire format and model choices below are specific to this implementation.
 */
#include <limits.h>

#define WWB_LIMIT 1000000000u
#define WWB_HEADER 24u
#define WWB_REV 1u
#define HASH_ROWS (1u << 17)
#define MATCH_SIZE (1u << 20)
#define BANKS 5
#define NSTATE (NUM_HASH_MODELS + 4)
#define MX_ROWS (8 + 256 + 4096 + 2048 + 512)
#define SSE_ROWS 2048
_Static_assert(NSTATE + 3 == NUM_CH, "channel count");
_Static_assert(CHAR_BIT == 8 && sizeof(size_t) >= 8, "requires 8-bit bytes and a 64-bit host");

static void *allocate(size_t n) {
    void *p = calloc(n ? n : 1, 1);
    if (!p) { fprintf(stderr, "Out of memory (%zu bytes)\n", n); exit(1); }
    return p;
}

static inline uint32_t scramble(uint32_t v) {
    v ^= v >> 16;
    v *= 0x7feb352du;
    v ^= v >> 15;
    v *= 0x846ca68bu;
    return v ^ (v >> 16);
}

typedef struct { uint8_t tag, node[15]; } Nibble;
typedef struct { int16_t w[NUM_CH]; } Weights;
typedef struct { uint32_t knot[33]; } Calibration;
typedef struct {
    Nibble hashed[NUM_HASH_MODELS][HASH_ROWS];
    uint8_t direct[1 + 256 + 256 + 128][256];
    uint32_t sm[NSTATE][256];
    uint32_t last[MATCH_SIZE];
    Weights mix[MX_ROWS];
    Calibration sse[2][SSE_ROWS];
    uint32_t word, previous_word, classes;
    unsigned phase, in_tag, brackets, column, run;
} Model;

static Model *new_model(void) {
    Model *m = allocate(sizeof *m);
    for (unsigned i = 0; i < NSTATE; ++i)
        memcpy(m->sm[i], g_state_p0, sizeof g_state_p0);
    /* Q14 weights on Q8 logits. Start with modest independent votes. */
    for (int i = 0; i < MX_ROWS; ++i) {
        for (int j = 0; j < NSTATE; ++j) m->mix[i].w[j] = 1250;
        m->mix[i].w[13] = 4096;
        m->mix[i].w[14] = 1024;
    }
    for (int bank = 0; bank < 2; ++bank)
        for (int row = 0; row < SSE_ROWS; ++row)
            for (int i = 0; i <= 32; ++i)
                m->sse[bank][row].knot[i] = (12u << 20) |
                    ((uint32_t)squash_d(i * 128 - 2048) << 8);
    return m;
}

/* A packed cell holds an observation count and a Q20 Bernoulli mean. */
static inline void learn(uint32_t *cell, int y, unsigned limit) {
    uint32_t c = *cell >> 20;
    int32_t p = (int32_t)(*cell & 0xfffffu);
    p += (int32_t)(((int64_t)((y << 20) - p) * g_dt[c]) / 16384);
    if (p < 256) p = 256;
    if (p > 1048319) p = 1048319;
    *cell = ((c + (c < limit)) << 20) | (uint32_t)p;
}

static inline int calibrate(Calibration *map, int p, uint32_t **train) {
    unsigned scaled = (unsigned)(stretch_p(p) + 2048);
    unsigned i = scaled >> 7, f = scaled & 127u;
    uint32_t lo = map->knot[i] & 0xfffffu;
    uint32_t hi = map->knot[i + 1] & 0xfffffu;
    *train = &map->knot[i + (f >= 64)];
    int q = (int)((lo * (128 - f) + hi * f + 16384) >> 15);
    return (3 * q + p + 2) / 4;
}

static inline int bank_logit(const Weights *w, const int16_t *x) {
    int64_t sum = 0;
    for (int k = 0; k < NUM_CH; ++k) sum += (int32_t)w->w[k] * x[k];
    int r = (int)(sum / 16384);
    return r < -3072 ? -3072 : (r > 3072 ? 3072 : r);
}

static inline void train_bank(Weights *w, const int16_t *x, int error) {
    for (int k = 0; k < NUM_CH; ++k) {
        int delta = error * x[k];
        int v = w->w[k] + (delta + (delta < 0 ? -16384 : 16384)) / 32768;
        w->w[k] = (int16_t)(v < -32767 ? -32767 : (v > 32767 ? 32767 : v));
    }
}

static unsigned byte_class(uint8_t c) {
    if (c >= 'a' && c <= 'z') return 1;
    if (c >= 'A' && c <= 'Z') return 2;
    if (c >= '0' && c <= '9') return 3;
    if (c == ' ') return 4;
    if (c == '\n') return 5;
    if (c == '<' || c == '>') return 6;
    if (c == '[' || c == ']') return 7;
    if (c == '{' || c == '}') return 8;
    if (c == '&' || c == ';') return 9;
    if (c < 32) return 10;
    if (c >= 224) return 11;
    if (c >= 128) return 12;
    return 13;
}

static void observe_byte(Model *m, unsigned wrt, uint8_t c, int same) {
    unsigned opaque = m->phase != PHASE_NORM;
    if (opaque) m->phase = PHASE_NORM;
    else if (wrt && c == ESC_LIT) m->phase = PHASE_ESC;
    else if (wrt && c >= 0xe0) m->phase = PHASE_D2LO;
    if (!opaque) {
        if (c == '<') m->in_tag = 1;
        if (c == '>') m->in_tag = 0;
        if (c == '[' || c == '{') m->brackets = 1;
        if (c == ']' || c == '}') m->brackets = 0;
    }
    if (!opaque && is_ascii_alpha(c)) m->word = m->word * 257u + (c | 32u);
    else if (m->word) { m->previous_word = m->word; m->word = 0; }
    m->classes = (m->classes << 4) | (opaque ? 14u : byte_class(c));
    m->column = (!opaque && c == '\n') ? 0 : m->column + 1;
    m->run = same ? (m->run < 255 ? m->run + 1 : 255) : 1;
}

static inline int vote(unsigned prefix, int shift, unsigned value, int strength) {
    if (((256u + value) >> (shift + 1)) != prefix) return 0;
    return (value >> shift) & 1u ? strength : -strength;
}

/* Only bytes strictly before pos can influence a prediction. The same loop
   runs in both directions. The decoder fills z only after all eight bits. */
static void code_stream(AC *ac, uint8_t *z, size_t n, int decode, unsigned wrt) {
    Model *m = new_model();
    size_t match = 0;
    unsigned matched = 0;
    uint32_t history = 0;
    for (size_t pos = 0; pos < n; ++pos) {
        if (decode && ac->pos > ac->cap) break;
        unsigned prev = history & 255u;
        unsigned syntax = (m->phase << 5) | (m->in_tag << 4) |
                          (m->brackets << 3) | (m->column & 7);
        uint32_t ctx[NUM_HASH_MODELS];
        /* Seven contiguous orders, a sparse byte pair, and a word context. */
        static const unsigned orders[] = {2,3,4,6,8,12,16};
        uint32_t h = 0, match_key = 0;
        unsigned next = 0;
        for (unsigned j = 1; j <= 16; ++j) {
            h = h * 263u + (j <= pos ? 1u + z[pos-j] : 0u);
            if (j == 5) match_key = scramble(h) & (MATCH_SIZE - 1);
            if (j == orders[next]) ctx[next++] = h;
        }
        ctx[7] = (history & 0x00ff00ffu) ^ (m->classes << 24);
        ctx[8] = m->word ? m->word : m->previous_word * 53u + prev;

        if (pos >= 5) {
            uint32_t saved = m->last[match_key];
            m->last[match_key] = (uint32_t)pos + 1;
            if (!matched && saved) {
                match = saved - 1;
                while (matched < 64 && matched < match &&
                       z[pos-1-matched] == z[match-1-matched]) ++matched;
                if (matched < 5) matched = 0;
            }
        }
        unsigned guess = matched ? z[match] : 0;
        unsigned length_class = matched >= 32 ? 3 : matched >= 12 ? 2 : matched ? 1 : 0;
        unsigned prefix = 1, node = 1;
        Nibble *row[NUM_HASH_MODELS] = {0};
        uint8_t *state[NSTATE];
        int16_t x[NUM_CH];
        for (int shift = 7; shift >= 0; --shift) {
            if (shift == 7 || shift == 3) {
                node = 1;
                for (unsigned j = 0; j < NUM_HASH_MODELS; ++j) {
                    uint32_t hash = scramble(ctx[j] ^ (prefix * 0x9e3779b9u));
                    row[j] = &m->hashed[j][hash & (HASH_ROWS-1)];
                    uint8_t tag = (uint8_t)(hash >> 24);
                    if (row[j]->tag != tag) {
                        row[j]->tag = tag;
                        memset(row[j]->node, 0, sizeof row[j]->node);
                    }
                }
            }
            state[0] = &m->direct[0][prefix];
            state[1] = &m->direct[1 + prev][prefix];
            state[2] = &m->direct[257 + (m->classes & 255)][prefix];
            state[3] = &m->direct[513 + syntax][prefix];
            for (int j = 0; j < NUM_HASH_MODELS; ++j) state[4+j] = &row[j]->node[node-1];
            for (int j = 0; j < NSTATE; ++j) {
                uint32_t v = m->sm[j][*state[j]];
                x[j] = (int16_t)stretch_p((int)((v & 0xfffffu) >> 8));
            }
            x[13] = (int16_t)(matched ? vote(prefix, shift, guess, 640 + 320 * (int)length_class) : 0);
            x[14] = (int16_t)(pos ? vote(prefix, shift, prev, 256 + (m->run > 1 ? 768 : 0)) : 0);
            x[15] = 256;

            Weights *banks[BANKS] = {
                &m->mix[shift],
                &m->mix[8 + prev],
                &m->mix[264 + (scramble(history & 65535u) & 4095)],
                &m->mix[4360 + (syntax << 4) + (m->classes & 15)],
                &m->mix[6408 + length_class * 128 + (m->classes & 15) * 8 + shift]
            };
            int logits[BANKS], sum = 0;
            for (int j = 0; j < BANKS; ++j) {
                logits[j] = bank_logit(banks[j], x);
                sum += logits[j];
            }
            int mixed = squash_d(sum / BANKS);
            uint32_t *adapt1, *adapt2;
            int p = calibrate(&m->sse[0][prev * 8 + shift], mixed, &adapt1);
            p = calibrate(&m->sse[1][(length_class * 2 + m->in_tag) * 256 + prefix], p, &adapt2);
            int y;
            if (decode) y = ac_dec_bit(ac, p);
            else { y = (z[pos] >> shift) & 1; ac_enc_bit(ac, p, y); }
            learn(adapt1, y, 160);
            learn(adapt2, y, 256);
            for (int j = 0; j < BANKS; ++j)
                train_bank(banks[j], x, 8192 * y - mixed - squash_d(logits[j]));
            for (int j = 0; j < NSTATE; ++j) {
                uint8_t old = *state[j];
                learn(&m->sm[j][old], y, 512);
                *state[j] = g_nex[old][y];
            }
            prefix = prefix * 2 + (unsigned)y;
            node = node * 2 + (unsigned)y;
        }
        uint8_t c = (uint8_t)prefix;
        if (decode) z[pos] = c;
        if (matched && guess == c) { ++match; if (matched < 255) ++matched; }
        else matched = 0;
        observe_byte(m, wrt, c, pos && c == prev);
        history = (history << 8) | c;
    }
    free(m);
}

/* ================= WWB1 container and command line =================
 * All header integers are little endian. Body is one big-endian AC stream.
 * Offsets: 0 magic, 4 revision, 5 mode, 6..7 zero, 8 raw length, 12 coded
 * symbol count, 16 raw CRC32, 20 CRC32 over first 20 bytes plus payload.
 * File size supplies the compressed length. Checksums detect accidents only.
 */
static void put32(uint8_t *p, uint32_t v) {
    for (int i = 0; i < 4; ++i) p[i] = (uint8_t)(v >> (8*i));
}

static uint32_t get32(const uint8_t *p) {
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 |
           (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static uint32_t crc_update(uint32_t s, const uint8_t *p, size_t n) {
    uint32_t table[256];
    for (unsigned i = 0; i < 256; ++i) {
        uint32_t t = i;
        for (int j = 0; j < 8; ++j) t = (t >> 1) ^ ((t & 1u) ? 0xedb88320u : 0u);
        table[i] = t;
    }
    while (n--) s = (s >> 8) ^ table[(s ^ *p++) & 255];
    return s;
}

static uint32_t frame_crc(const uint8_t *p, size_t n) {
    return ~crc_update(crc_update(UINT32_MAX, p, 20), p+WWB_HEADER, n-WWB_HEADER);
}

static uint8_t *compress_one(uint8_t *src, size_t len, unsigned mode, size_t *out_n) {
    Lexicon *lex = NULL;
    uint8_t *symbols = src;
    size_t count = len;
    AC ac;
    ac_init_enc(&ac, len / 2 + 256);
    ac.pos = WWB_HEADER;
    if (mode == MODE_WRT) {
        lex = allocate(sizeof *lex);
        build_lexicon(src, len, lex);
        symbols = wrt_encode(src, len, lex, &count);
        code_lexicon(&ac, lex, 0);
        free(lex);
    }
    if (count) code_stream(&ac, symbols, count, 0, mode);
    ac_flush_enc(&ac);
    if (symbols != src) free(symbols);
    put32(ac.buf, MAGIC_WWB);
    ac.buf[4] = WWB_REV;
    ac.buf[5] = (uint8_t)mode;
    ac.buf[6] = ac.buf[7] = 0;
    put32(ac.buf + 8, (uint32_t)len);
    put32(ac.buf + 12, (uint32_t)count);
    put32(ac.buf + 16, ~crc_update(UINT32_MAX, src, len));
    put32(ac.buf + 20, frame_crc(ac.buf, ac.pos));
    *out_n = ac.pos;
    return ac.buf;
}

static uint8_t *decompress(const uint8_t *src, size_t n, size_t *out_n) {
    if (n < WWB_HEADER + 4 || get32(src) != MAGIC_WWB || src[4] != WWB_REV ||
        src[5] > MODE_WRT || src[6] || src[7] || frame_crc(src, n) != get32(src+20))
        return NULL;
    size_t len = get32(src+8), count = get32(src+12);
    unsigned mode = src[5];
    if (len > WWB_LIMIT || (!mode && count != len) ||
        (mode && (count > 2 * len || len > count * 52))) return NULL;

    AC ac;
    ac_init_dec(&ac, src + WWB_HEADER, n - WWB_HEADER);
    Lexicon *lex = NULL;
    if (mode) {
        lex = allocate(sizeof *lex);
        if (code_lexicon(&ac, lex, 1) != 0 || ac.pos > ac.cap) { free(lex); return NULL; }
    }
    uint8_t *symbols = allocate(count);
    if (count) code_stream(&ac, symbols, count, 1, mode);
    /* The encoder always flushes x2. No padding or trailing data is valid. */
    if (ac.pos != ac.cap || ac.x != ac.x2) {
        free(lex); free(symbols); return NULL;
    }
    uint8_t *out = symbols;
    if (mode) {
        size_t actual = 0;
        out = allocate(len);
        int st = wrt_decode(symbols, count, lex, out, len, &actual);
        free(lex);
        free(symbols);
        if (st || actual != len) { free(out); return NULL; }
    }
    if (~crc_update(UINT32_MAX, out, len) != get32(src+16)) {
        free(out); return NULL;
    }
    *out_n = len;
    return out;
}

static uint8_t *read_file(const char *path, size_t limit, size_t *len) {
    FILE *f = fopen(path, "rb");
    if (!f) { perror(path); return NULL; }
    long end;
    if (fseek(f, 0, SEEK_END) || (end = ftell(f)) < 0 ||
        (uint64_t)end > limit || fseek(f, 0, SEEK_SET)) {
        fprintf(stderr, "Input must be a seekable file of at most %zu bytes\n", limit);
        fclose(f);
        return NULL;
    }
    *len = (size_t)end;
    uint8_t *data = allocate(*len);
    int ok = fread(data, 1, *len, f) == *len && fgetc(f) == EOF && !ferror(f);
    if (fclose(f) || !ok) {
        fprintf(stderr, "Read failed or input changed: %s\n", path);
        free(data);
        return NULL;
    }
    return data;
}

static int write_file(const char *path, const uint8_t *data, size_t n) {
    FILE *f = fopen(path, "wbx");
    if (!f) { perror(path); return 1; }
    int ok = fwrite(data, 1, n, f) == n;
    if (fclose(f) || !ok) {
        fprintf(stderr, "Write failed: %s\n", path);
        remove(path);
        return 1;
    }
    return 0;
}

#ifndef WWB_NO_MAIN
static int usage(void) {
    fprintf(stderr,
        "Usage: wwx_beat c [--auto|--raw|--wrt] INPUT ARCHIVE\n"
        "       wwx_beat d ARCHIVE OUTPUT\n"
        "Auto compares both complete archives. Destination must not exist.\n");
    return 2;
}

int main(int argc, char **argv) {
    if (argc < 4 || argc > 5) return usage();
    int decode = !strcmp(argv[1], "d");
    if (!decode && strcmp(argv[1], "c")) return usage();
    int select = -1;
    if (argc == 5) {
        if (decode) return usage();
        if (!strcmp(argv[2], "--raw")) select = MODE_RAW;
        else if (!strcmp(argv[2], "--wrt")) select = MODE_WRT;
        else if (strcmp(argv[2], "--auto")) return usage();
    }
    init_tables();
    size_t n, out_n = 0;
    uint8_t *in = read_file(argv[argc-2], decode ? 8ull * WWB_LIMIT + 2000000 : WWB_LIMIT, &n);
    if (!in) return 1;
    uint8_t *out;
    if (decode) {
        out = decompress(in, n, &out_n);
        if (!out) {
            fprintf(stderr, "Invalid, corrupt, or incompatible WWB1 archive\n");
            free(in);
            return 1;
        }
    } else {
        out = compress_one(in, n, select < 0 ? MODE_RAW : (unsigned)select, &out_n);
        if (select < 0) {
            size_t other_n;
            uint8_t *other = compress_one(in, n, MODE_WRT, &other_n);
            if (other_n < out_n) { free(out); out = other; out_n = other_n; }
            else free(other);
        }
    }
    int rc = write_file(argv[argc-1], out, out_n);
    if (!rc) fprintf(stderr, "%s %s: %zu -> %zu bytes\n",
        decode ? "decode" : "encode", (decode ? in : out)[5] ? "wrt" : "raw", n, out_n);
    free(out);
    free(in);
    return rc;
}
#endif
