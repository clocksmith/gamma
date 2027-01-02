
/* WWB1 hybrid, revision 41. Two-layer mixer over word, byte and XML contexts.
 * Append to Part 1 with codex/part1.patch applied. Every context gives three votes:
 * a bit-history estimate, its confidence, and the byte that last followed the context.
 * Several weight sets mix all votes, a second layer mixes the sets, and two
 * calibration stages finish. Probabilities carry 16 bits into the coder. The
 * predictor uses integers only after the tables are built.
 */
#include <stddef.h>

#define REVISION 41U
#define RAW_LIMIT 4000000000ULL
#define NCTX 30
#define NVOTE (NCTX * 3 + 6)
#define NSET 8
#define SQ_MAX 3071

static uint16_t g_sq16[2 * SQ_MAX + 1];
static uint8_t g_total[256];
static uint32_t g_rate[1024];

static void *zeroed(size_t n) {
    void *p = calloc(n ? n : 1, 1);
    if (!p) { fprintf(stderr, "Out of memory (%zu bytes)\n", n); exit(1); }
    return p;
}

static void init_model_tables(void) {
    for (int i = -SQ_MAX; i <= SQ_MAX; i++) {
        int p = (int)floor(65536.0 / (1.0 + exp(-(double)i / 256.0)) + 0.5);
        g_sq16[i + SQ_MAX] = (uint16_t)(p < 1 ? 1 : (p > 65535 ? 65535 : p));
    }
    for (int i = 0; i < 256; i++) g_total[i] = (uint8_t)(g_state_p0[i] >> 20);
    for (int i = 0; i < 1024; i++) g_rate[i] = (uint32_t)(65536.0 / (i + 1.6));
}

static inline int squash16(int d) {
    if (d > SQ_MAX) d = SQ_MAX;
    if (d < -SQ_MAX) d = -SQ_MAX;
    return g_sq16[d + SQ_MAX];
}

static inline uint32_t hash2(uint32_t a, uint32_t b) {
    uint64_t h = ((uint64_t)a * 0x9E3779B97F4A7C15ULL) ^ ((uint64_t)b * 0xD6E8FEB86659FD93ULL);
    h ^= h >> 32;
    h *= 0xD6E8FEB86659FD93ULL;
    return (uint32_t)(h >> 32);
}

/* A cell packs a 22-bit probability above a 10-bit count. */
static inline int cell_p16(uint32_t c) { return (int)(c >> 16); }

static inline void cell_learn(uint32_t *c, int y, uint32_t limit) {
    uint32_t n = *c & 1023U;
    int32_t p = (int32_t)(*c >> 10);
    int32_t target = y ? 4194303 : 0;
    p += (int32_t)(((int64_t)(target - p) * (int64_t)g_rate[n]) / 65536);
    *c = ((uint32_t)p << 10) | (n < limit ? n + 1 : n);
}

typedef struct { uint8_t check, node[15]; } Line;      /* one nibble of bit histories */
typedef struct { uint8_t check, byte, count, pad; } Run; /* last byte seen here */

typedef struct { uint32_t (*t)[33]; uint32_t *hit; } Apm;

static void apm_init(Apm *a, size_t n) {
    a->t = (uint32_t (*)[33])zeroed(n * sizeof *a->t);
    a->hit = &a->t[0][0];
    for (size_t i = 0; i < n; i++)
        for (int j = 0; j < 33; j++)
            a->t[i][j] = ((uint32_t)squash_d((j - 16) * 128) << 20) | 6U;
}

static inline int apm_refine(Apm *a, int d, size_t ctx) {
    if (d > 2047) d = 2047;
    if (d < -2047) d = -2047;
    int s = d + 2048, i = s >> 7, f = s & 127;
    uint32_t *row = a->t[ctx];
    a->hit = &row[i + (f >= 64)];
    return (cell_p16(row[i]) * (128 - f) + cell_p16(row[i + 1]) * f) >> 7;
}

typedef struct {
    Line *lines[NCTX];
    Run *runs[NCTX];
    uint32_t line_mask, run_mask;
    uint32_t history[NCTX][256];
    uint32_t follow[NCTX][64];
    uint32_t ctx[NCTX];
    uint8_t *base[NCTX], *node[NCTX];
    Run *run[NCTX];
    uint32_t *run_cell[NCTX];

    uint16_t fast1[65536], slow1[65536];
    uint16_t *fast2;
    uint32_t i2;

    uint8_t *buf;
    size_t pos;
    uint32_t *seen_long, *seen_short, seen_mask;
    size_t match;
    uint32_t match_len;
    int expected;
    uint32_t match_cell[64 * 2];
    uint32_t *match_hit;

    uint32_t after1[256], *after2;
    uint32_t word, w1, w2, w3, classes, format, tag, line_head, column, above;
    uint32_t phase, hi, depth, wrt;
    uint32_t xml_depth, field, tag_name, xml_state; /* 0 text, 1 name, 2 attributes, 3 close */
    uint32_t punctuation, distance, word_shape, letters;
    uint32_t c12, c16;
    size_t line_start, prev_start;

    int16_t vote[NVOTE];
    int32_t *weights[NSET];
    int32_t *chosen[NSET];
    int set_p[NSET];
    int16_t set_d[NSET];
    int32_t final_w[2][2048][NSET];
    int32_t *final_row[2];
    int final_p[2];
    uint32_t c0, c4, c8, bit;
    uint32_t steps;
    Apm a1, a2, a3;
} Predictor;

static const uint32_t SET_ROWS[NSET] = { 256, 256, 512, 2048, 2048, 1024, 2048, 2048 };

static uint32_t byte_kind(uint32_t c, uint32_t wrt) {
    if (wrt && c >= 0x80U) return c >= 0xE0U ? 15U : 14U;
    if (c >= 0x80U) return 13U;
    if (wrt && g_macro_by_code[c] >= 0) return 12U;
    if (c >= 'a' && c <= 'z') return 1U;
    if (c >= 'A' && c <= 'Z') return 2U;
    if (c >= '0' && c <= '9') return 3U;
    switch (c) {
    case ' ': return 4U;
    case '\n': return 5U;
    case '[': case ']': return 6U;
    case '{': case '}': case '|': return 7U;
    case '<': case '>': case '/': return 8U;
    case '&': case ';': return 9U;
    case '.': case ',': case ':': return 10U;
    case '\'': case '"': case '=': return 11U;
    default: return 0U;
    }
}

static void line_select(Predictor *m, int second) {
    for (int i = 0; i < NCTX; i++) {
        uint32_t h = second ? hash2(m->ctx[i], m->c0 + 0x1000U) : m->ctx[i];
        uint32_t at = h & m->line_mask;
        uint8_t check = (uint8_t)((h >> 24) | 1U);
        Line *base = m->lines[i], *best = NULL;
        unsigned low = 999;
        for (uint32_t k = 0; k < 4; k++) {
            Line *l = &base[at ^ k];
            if (l->check == check) { best = l; low = 0; break; }
            unsigned pr = l->check ? 1U + g_total[l->node[0]] : 0U;
            if (pr < low) { low = pr; best = l; }
        }
        if (best->check != check) {
            memset(best, 0, sizeof *best);
            best->check = check;
        }
        m->base[i] = m->node[i] = best->node;
    }
}

static void set_contexts(Predictor *m) {
    uint32_t c4 = m->c4, c8 = m->c8, c1 = c4 & 255U;
    uint32_t h[NCTX], n = 0;
    uint32_t len = m->match_len > 31U ? 3U : (m->match_len > 15U ? 2U : (m->match_len ? 1U : 0U));
    h[n++] = c1 | m->phase << 8;
    h[n++] = (c4 & 0xFFFFU) | m->phase << 16;
    h[n++] = c4 & 0xFFFFFFU;
    h[n++] = c4;
    h[n++] = hash2(c4, c8 & 0xFFU);
    h[n++] = hash2(c4, c8 & 0xFFFFU);
    h[n++] = hash2(c4, c8);
    h[n++] = hash2(m->word, m->word ? 0U : c1);
    h[n++] = hash2(hash2(m->word, c1), m->w1);
    h[n++] = hash2(hash2(m->word, c1), hash2(m->w1, m->w2));
    h[n++] = hash2(hash2(m->word, c1), m->w2 + 77U);
    h[n++] = hash2(hash2(m->word, c1), hash2(hash2(m->w1, m->w2), m->w3));
    h[n++] = c4 & 0xFFFF00U;
    h[n++] = c4 & 0xFF00FFU;
    h[n++] = hash2(c4 & 0xFFFFFF00U, 5U);
    h[n++] = hash2(m->classes, c1);
    h[n++] = hash2(m->above | c1 << 8, m->line_head);
    h[n++] = hash2(m->after1[c1] & 0xFFFFFFU, c1);
    h[n++] = hash2(m->after2[c4 & 0xFFFFU] & 0xFFFFU, c4 & 0xFFFFU);
    h[n++] = hash2(hash2(m->tag, m->word), c1);
    h[n++] = hash2((uint32_t)m->expected + 1U, len << 8 | c1);
    h[n++] = hash2(hash2(m->line_head, m->format), 0U);
    /* Codex: longer exact orders and sparse bytes with character classes. */
    uint32_t tail = hash2(c4, c8);
    h[n++] = hash2(tail, m->c12);
    h[n++] = hash2(hash2(tail, m->c12), m->c16);
    h[n++] = (c4 & 0xFF00FFU) ^ (m->classes << 24);
    /* XML Depth and Gemini: distinguish field names, markup and content. */
    uint32_t syntax = (m->xml_depth << 3) | m->xml_state;
    h[n++] = hash2(hash2(m->field, syntax), c4 & 65535U);
    h[n++] = hash2(m->word, hash2(m->punctuation, c1));
    h[n++] = hash2(m->word_shape, c4 & 65535U);
    h[n++] = hash2(m->classes & 0xFFFFU, c4 & 0xFFFFFFU);
    h[n++] = hash2(m->punctuation << 8 | m->distance, c4 & 255U);
    for (uint32_t i = 0; i < NCTX; i++) {
        m->ctx[i] = hash2(h[i], i + 1U);
        uint32_t r = hash2(m->ctx[i], 0x5A5AU);
        Run *q = &m->runs[i][r & m->run_mask];
        uint8_t check = (uint8_t)(r >> 24);
        if (q->check != check) { q->check = check; q->count = 0; q->byte = 0; }
        m->run[i] = q;
    }
    line_select(m, 0);
}

static Predictor *predictor_new(uint32_t wrt, size_t n) {
    Predictor *m = (Predictor *)zeroed(sizeof *m);
    uint32_t bits = 16;
    while (bits < 22 && ((size_t)1 << bits) < n) bits++;
    m->wrt = wrt;
    m->line_mask = (1U << bits) - 1U;
    m->run_mask = (1U << (bits - 1)) - 1U;
    m->seen_mask = (1U << bits) - 1U;
    for (int i = 0; i < NCTX; i++) {
        m->lines[i] = (Line *)zeroed(((size_t)m->line_mask + 1) * sizeof(Line));
        m->runs[i] = (Run *)zeroed(((size_t)m->run_mask + 1) * sizeof(Run));
        for (int s = 0; s < 256; s++)
            m->history[i][s] = (((g_state_p0[s] & 0xFFFFFU) << 2) << 10);
        for (int s = 0; s < 64; s++) {
            int d = (s >> 1) * 48 + 64;
            m->follow[i][s] = (uint32_t)squash16((s & 1) ? d : -d) << 16;
        }
    }
    for (int s = 0; s < 128; s++) {
        int d = (s >> 1) * 32 + 128;
        m->match_cell[s] = (uint32_t)squash16((s & 1) ? d : -d) << 16;
    }
    for (int i = 0; i < 65536; i++) m->fast1[i] = m->slow1[i] = 32768;
    m->fast2 = (uint16_t *)zeroed(((size_t)1 << 22) * sizeof(uint16_t));
    for (size_t i = 0; i < (size_t)1 << 22; i++) m->fast2[i] = 32768;
    m->after2 = (uint32_t *)zeroed(65536 * sizeof(uint32_t));
    m->seen_long = (uint32_t *)zeroed(((size_t)m->seen_mask + 1) * 4);
    m->seen_short = (uint32_t *)zeroed(((size_t)m->seen_mask + 1) * 4);
    for (int s = 0; s < NSET; s++) {
        size_t cells = (size_t)SET_ROWS[s] * NVOTE;
        m->weights[s] = (int32_t *)zeroed(cells * 4);
        for (size_t i = 0; i < cells; i++) m->weights[s][i] = 3000;
    }
    for (int f = 0; f < 2; f++)
        for (int r = 0; r < 2048; r++)
            for (int s = 0; s < NSET; s++) m->final_w[f][r][s] = 65536 / NSET;
    apm_init(&m->a1, 65536);
    apm_init(&m->a2, 65536);
    apm_init(&m->a3, 65536);
    m->c0 = 1;
    m->expected = -1;
    set_contexts(m);
    return m;
}

static void predictor_free(Predictor *m) {
    for (int i = 0; i < NCTX; i++) { free(m->lines[i]); free(m->runs[i]); }
    for (int s = 0; s < NSET; s++) free(m->weights[s]);
    free(m->fast2); free(m->after2); free(m->seen_long); free(m->seen_short);
    free(m->a1.t); free(m->a2.t); free(m->a3.t);
    free(m);
}

static int predict16(Predictor *m) {
    int16_t *x = m->vote;
    uint32_t c0 = m->c0, bit = m->bit, c1 = m->c4 & 255U, known = 0;
    for (int i = 0; i < NCTX; i++) {
        uint32_t s = *m->node[i];
        if (s) {
            int p = cell_p16(m->history[i][s]);
            x[0] = (int16_t)stretch_p(p >> 4);
            /* Only states 1..92 saw a single bit value (see init_tables). */
            x[1] = (int16_t)(s <= 92U ? ((p - 32768) >> 5) : 0);
            if (i < 7) known++;
        } else x[0] = x[1] = 0;
        Run *r = m->run[i];
        m->run_cell[i] = NULL;
        x[2] = 0;
        if (r->count && ((r->byte | 256U) >> (8U - bit)) == c0) {
            uint32_t b = (r->byte >> (7U - bit)) & 1U;
            uint32_t k = r->count > 31U ? 31U : r->count;
            m->run_cell[i] = &m->follow[i][k * 2U + b];
            x[2] = (int16_t)stretch_p(cell_p16(*m->run_cell[i]) >> 4);
        }
        x += 3;
    }
    uint32_t i1 = c1 << 8 | c0;
    m->i2 = (hash2(m->c4 & 0xFFFFFFU, c0) & 0x3FFFFFU);
    *x++ = (int16_t)stretch_p(m->fast1[i1] >> 4);
    *x++ = (int16_t)stretch_p(m->slow1[i1] >> 4);
    *x++ = (int16_t)stretch_p(m->fast2[m->i2] >> 4);
    m->match_hit = NULL;
    x[0] = x[1] = 0;
    uint32_t lb = 0;
    if (m->match_len && (((uint32_t)m->expected | 256U) >> (8U - bit)) == c0) {
        uint32_t b = ((uint32_t)m->expected >> (7U - bit)) & 1U, l = m->match_len;
        uint32_t k = l < 16U ? l : (l < 32U ? 16U + (l - 16U) / 4U : (l < 64U ? 20U + (l - 32U) / 8U
                     : (l < 512U ? 24U + (l - 64U) / 64U : 31U)));
        m->match_hit = &m->match_cell[k * 2U + b];
        x[0] = (int16_t)stretch_p(cell_p16(*m->match_hit) >> 4);
        x[1] = (int16_t)(b ? 32 * (int)k : -32 * (int)k);
        lb = 1U + k / 5U;
        if (lb > 7U) lb = 7U;
    }
    x += 2;
    *x = 256;

    uint32_t ex = m->match_hit ? (uint32_t)m->expected : 0U;
    uint32_t wl = m->word ? 1U : 0U;
    uint32_t pick[NSET] = {
        c0, c1, lb << 3 | bit | (m->depth ? 64U : 0U) | (m->tag & 3U) << 7,
        (m->classes & 255U) << 3 | bit,
        known << 3 | bit | (m->classes & 15U) << 6,
        (m->punctuation & 127U) << 3 | bit,
        ex << 3 | bit,
        hash2(m->c4 & 65535U, 0U) & 2047U
    };
    for (int s = 0; s < NSET; s++) {
        const int32_t *w = m->weights[s] + (size_t)(pick[s] % SET_ROWS[s]) * NVOTE;
        m->chosen[s] = (int32_t *)w;
        int64_t sum = 0;
        for (int i = 0; i < NVOTE; i++) sum += (int64_t)w[i] * m->vote[i];
        int64_t d = sum >> 16;
        if (d > 2047) d = 2047;
        if (d < -2047) d = -2047;
        m->set_d[s] = (int16_t)d;
        m->set_p[s] = squash16((int)d);
    }
    m->final_row[0] = m->final_w[0][c0];
    m->final_row[1] = m->final_w[1][lb << 3 | bit | wl << 6 | (m->phase & 3U) << 7];
    int fd = 0;
    for (int f = 0; f < 2; f++) {
        int64_t sum = 0;
        for (int s = 0; s < NSET; s++) sum += (int64_t)m->final_row[f][s] * m->set_d[s];
        int d = (int)(sum >> 16);
        m->final_p[f] = squash16(d);
        fd += d;
    }
    fd /= 2;
    int p0 = squash16(fd);
    int p1 = apm_refine(&m->a1, fd, c1 << 8 | c0);
    int p2 = apm_refine(&m->a2, fd, hash2(m->c4 & 0xFFFFU, c0) & 0xFFFFU);
    int p3 = apm_refine(&m->a3, fd, hash2(m->word, c0 + 999U) & 0xFFFFU);
    int p = (2 * p0 + 2 * p1 + 2 * p2 + 2 * p3 + 4) >> 3;
    return p < 1 ? 1 : (p > 65535 ? 65535 : p);
}

static void match_find(Predictor *m) {
    size_t p = m->pos;
    const uint8_t *b = m->buf;
    if (m->match_len) {
        if (b[m->match] == b[p - 1]) { m->match++; if (m->match_len < 65535U) m->match_len++; }
        else m->match_len = 0;
    }
    if (p < 8) { m->expected = -1; return; }
    uint32_t hl = hash2(hash2(m->c4, m->c8), p >= 12 ? (uint32_t)b[p-9] << 24 | (uint32_t)b[p-10] << 16
                  | (uint32_t)b[p-11] << 8 | b[p-12] : 0U) & m->seen_mask;
    uint32_t hs = hash2(m->c4, m->c8 & 0xFFU) & m->seen_mask;
    if (m->match_len < 16U) {
        size_t cand[2] = { m->seen_long[hl], m->seen_short[hs] };
        for (int k = 0; k < 2; k++) {
            if (!cand[k]) continue;
            uint32_t l = 0;
            while (l < 400U && l < cand[k] && b[cand[k] - 1 - l] == b[p - 1 - l]) l++;
            if (l > m->match_len && l >= 5U) { m->match_len = l; m->match = cand[k]; }
        }
    }
    m->seen_long[hl] = (uint32_t)p;
    m->seen_short[hs] = (uint32_t)p;
    m->expected = m->match_len ? b[m->match] : -1;
}

static inline uint32_t token_push(Predictor *m, uint32_t t) {
    m->w3 = m->w2; m->w2 = m->w1; m->w1 = t;
    return 0;
}

static void byte_done(Predictor *m) {
    uint32_t c = m->c0 & 255U;
    m->buf[m->pos++] = (uint8_t)c;
    uint32_t c1 = m->c4 & 255U, c2 = m->c4 & 0xFFFFU;
    m->after1[c1] = m->after1[c1] << 8 | c;
    m->after2[c2] = m->after2[c2] << 8 | c;
    for (int i = 0; i < NCTX; i++) {
        Run *r = m->run[i];
        if (r->count && r->byte == c) { if (r->count < 255U) r->count++; }
        else { r->byte = (uint8_t)c; r->count = 1; }
    }
    m->c16 = m->c16 << 8 | m->c12 >> 24;
    m->c12 = m->c12 << 8 | m->c8 >> 24;
    m->c8 = m->c8 << 8 | m->c4 >> 24;
    m->c4 = m->c4 << 8 | c;
    m->c0 = 1;
    m->bit = 0;

    uint32_t literal = m->phase == PHASE_ESC, low = m->phase == PHASE_D2LO;
    m->phase = PHASE_NORM;
    if (low) m->word = token_push(m, hash2(m->hi << 8 | c, 0x20000U));
    else if (!literal && m->wrt && c == ESC_LIT) m->phase = PHASE_ESC;
    else if (m->wrt && !literal && c >= 0x80U) {
        if (m->word) m->word = token_push(m, m->word);
        if (c >= 0xE0U) { m->phase = PHASE_D2LO; m->hi = c; m->word = c; }
        else token_push(m, hash2(c, 0x10000U));
    } else if (is_ascii_alpha((uint8_t)c) || (c >= 0x80U))
        m->word = hash2(m->word + 1U, is_ascii_alpha((uint8_t)c) ? c | 32U : c);
    else if (!(m->wrt && c <= ESC_NOSP)) {
        if (m->word) m->word = token_push(m, m->word);
        if (c == '<') m->tag = 1;
        else if (c == '>') m->tag = 0;
        else if (c == '[' || c == '{') { m->tag = c == '[' ? 2U : 3U; if (m->depth < 7U) m->depth++; }
        else if (c == ']' || c == '}') { if (m->depth) m->depth--; if (!m->depth) m->tag = 0; }
        if (m->wrt && g_macro_by_code[c] >= 0) token_push(m, c + 0x30000U);
    }
    /* These are causal hints, never a parser or a constraint on valid input.
       Escape bytes and the low byte of a dictionary symbol are opaque. */
    if (!literal && !low) {
        if (c == '<') { m->xml_state = 1; m->tag_name = 0; }
        else if (c == '>' && m->xml_state) {
            if (m->xml_state == 3) {
                if (m->xml_depth) m->xml_depth--;
                m->field = 0;
            } else if (c1 != '/') {
                if (m->xml_depth < 31U) m->xml_depth++;
                m->field = m->tag_name;
            }
            m->xml_state = 0;
        } else if (m->xml_state == 1) {
            if (c == '/' && c1 == '<') m->xml_state = 3;
            else if (c <= ' ') m->xml_state = 2;
            else m->tag_name = m->tag_name * 263U + c;
        }
        if (c == '[' || c == ']' || c == '{' || c == '}' || c == '|' ||
            c == '\n' || c == '.' || c == ',' || c == '(' || c == ')' ||
            c == '<' || c == '>' || c == ':' || c == '=') {
            m->punctuation = c;
            m->distance = 0;
        } else if (m->distance < 31U) m->distance++;
    }
    if (m->word) {
        if (m->letters < 15U) m->letters++;
    } else if (m->letters) {
        m->word_shape = ((m->word_shape << 4) | m->letters) & 4095U;
        m->letters = 0;
    }
    uint32_t kind = low ? 15U : (literal ? 13U : byte_kind(c, m->wrt));
    m->classes = m->classes << 4 | kind;
    if (kind == 1U || kind == 2U || kind >= 13U) { if ((m->format & 15U) != kind) m->format = m->format << 4 | kind; }
    else m->format = m->format << 4 | kind;
    if (!literal && !low && c == '\n') {
        m->prev_start = m->line_start;
        m->line_start = m->pos;
        m->column = 0;
        m->line_head = 0;
        m->depth = 0;
        if (m->tag > 1U) m->tag = 0;
    } else {
        m->column++;
        if (m->column == 1U) m->line_head = c + 1U;
        else if (m->column == 2U && c1 == c) m->line_head += 256U;
    }
    size_t up = m->prev_start + m->column;
    m->above = (m->line_start && up < m->line_start) ? m->buf[up] : 0U;
    match_find(m);
    set_contexts(m);
}

static void learn_bit(Predictor *m, int y) {
    /* Learning starts fast and settles. */
    uint32_t st = m->steps >> 14;
    int rate = 26 + (int)(1200U / (6U + st));
    m->steps += m->steps < 0xF0000000U;
    for (int s = 0; s < NSET; s++) {
        int e = (((y << 16) - m->set_p[s]) * rate) / 1024;
        int32_t *w = m->chosen[s];
        for (int i = 0; i < NVOTE; i++) w[i] += (m->vote[i] * e + 8192) >> 14;
    }
    for (int f = 0; f < 2; f++) {
        int e = ((y << 16) - m->final_p[f]) / 16;
        for (int s = 0; s < NSET; s++) m->final_row[f][s] += (m->set_d[s] * e + 8192) >> 14;
    }
    for (int i = 0; i < NCTX; i++) {
        uint8_t s = *m->node[i];
        cell_learn(&m->history[i][s], y, 255);
        *m->node[i] = g_nex[s][y];
        if (m->run_cell[i]) cell_learn(m->run_cell[i], y, 1023);
    }
    uint32_t i1 = (m->c4 & 255U) << 8 | m->c0;
    int t = y ? 65535 : 0;
    m->fast1[i1] = (uint16_t)(m->fast1[i1] + (t - m->fast1[i1]) / 16);
    m->slow1[i1] = (uint16_t)(m->slow1[i1] + (t - m->slow1[i1]) / 64);
    m->fast2[m->i2] = (uint16_t)(m->fast2[m->i2] + (t - m->fast2[m->i2]) / 8);
    if (m->match_hit) cell_learn(m->match_hit, y, 1023);
    cell_learn(m->a1.hit, y, 255);
    cell_learn(m->a2.hit, y, 255);
    cell_learn(m->a3.hit, y, 255);

    m->c0 = m->c0 << 1 | (uint32_t)y;
    m->bit++;
    if (m->bit == 8U) { byte_done(m); return; }
    if (m->bit == 4U) { line_select(m, 1); return; }
    uint32_t n = m->bit & 3U, at = (1U << n) - 1U + (m->c0 & ((1U << n) - 1U));
    for (int i = 0; i < NCTX; i++) m->node[i] = m->base[i] + at;
}

/* Same interval coder as Part 1, with 16-bit probabilities. */
static inline int code_bit(AC *ac, int p, int y, int decode) {
    uint32_t mid = ac->x1 + (uint32_t)(((uint64_t)(ac->x2 - ac->x1) * (uint32_t)p) >> 16);
    if (decode) y = ac->x <= mid;
    if (y) ac->x2 = mid;
    else ac->x1 = mid + 1U;
    while (((ac->x1 ^ ac->x2) & 0xFF000000U) == 0U) {
        if (decode) ac->x = ac->x << 8 | ac_get(ac);
        else ac_put(ac, (uint8_t)(ac->x2 >> 24));
        ac->x1 <<= 8;
        ac->x2 = ac->x2 << 8 | 0xFFU;
    }
    return y;
}

static void code_symbols(AC *ac, uint8_t *z, size_t n, uint32_t wrt, int decode) {
    Predictor *m = predictor_new(wrt, n);
    m->buf = (uint8_t *)zeroed(n + 1);
    for (size_t i = 0; i < n && !(decode && ac->pos > ac->cap); i++) {
        uint32_t c = decode ? 0U : z[i];
        for (int b = 7; b >= 0; b--)
            learn_bit(m, code_bit(ac, predict16(m), (int)(c >> b) & 1, decode));
        if (decode) z[i] = m->buf[i];
    }
    free(m->buf);
    predictor_free(m);
}

/* Header: magic, revision << 1 | mode, two varint lengths, CRC-32 of the input. */
static uint32_t crc32_of(const uint8_t *p, size_t n) {
    uint32_t table[256], s = 0xFFFFFFFFU;
    for (uint32_t i = 0; i < 256; i++) {
        uint32_t t = i;
        for (int j = 0; j < 8; j++) t = (t >> 1) ^ ((t & 1U) ? 0xEDB88320U : 0U);
        table[i] = t;
    }
    while (n--) s = (s >> 8) ^ table[(s ^ *p++) & 255U];
    return ~s;
}

static uint8_t *pack(uint8_t *raw, size_t n, uint32_t mode, size_t *out_n) {
    AC ac;
    ac_init_enc(&ac, n / 3 + 256);
    Lexicon *lex = NULL;
    uint8_t *z = raw;
    size_t count = n;
    if (mode == MODE_WRT) {
        lex = (Lexicon *)zeroed(sizeof *lex);
        build_lexicon(raw, n, lex);
        z = wrt_encode(raw, n, lex, &count);
    }
    for (int i = 0; i < 4; i++) ac_put(&ac, (uint8_t)(MAGIC_WWB >> (8 * i)));
    ac_put(&ac, (uint8_t)(REVISION << 1 | mode));
    uint64_t sizes[2] = { n, count };
    for (int i = 0; i < 2; i++) {
        while (sizes[i] > 127U) { ac_put(&ac, (uint8_t)(sizes[i] | 128U)); sizes[i] >>= 7; }
        ac_put(&ac, (uint8_t)sizes[i]);
    }
    uint32_t crc = crc32_of(raw, n);
    for (int i = 0; i < 4; i++) ac_put(&ac, (uint8_t)(crc >> (8 * i)));
    if (lex) code_lexicon(&ac, lex, 0);
    if (count) code_symbols(&ac, z, count, mode, 0);
    ac_flush_enc(&ac);
    if (z != raw) free(z);
    free(lex);
    *out_n = ac.pos;
    return ac.buf;
}

static uint8_t *unpack(const uint8_t *arc, size_t n, size_t *out_n) {
    size_t at = 5;
    uint64_t sizes[2] = { 0, 0 };
    uint32_t magic = 0, crc = 0;
    if (n < 15) return NULL;
    for (int i = 0; i < 4; i++) magic |= (uint32_t)arc[i] << (8 * i);
    if (magic != MAGIC_WWB || arc[4] >> 1 != REVISION) return NULL;
    uint32_t mode = arc[4] & 1U;
    for (int i = 0; i < 2; i++)
        for (unsigned shift = 0;; shift += 7) {
            if (at >= n || shift > 35) return NULL;
            sizes[i] |= (uint64_t)(arc[at] & 127U) << shift;
            if (!(arc[at++] & 128U)) break;
        }
    if (at + 8 > n || sizes[0] > RAW_LIMIT || sizes[1] > 2 * sizes[0] ||
        (!mode && sizes[0] != sizes[1]) || sizes[0] > 52 * sizes[1]) return NULL;
    for (int i = 0; i < 4; i++) crc |= (uint32_t)arc[at++] << (8 * i);

    AC ac;
    ac_init_dec(&ac, arc + at, n - at);
    Lexicon *lex = NULL;
    if (mode) {
        lex = (Lexicon *)zeroed(sizeof *lex);
        if (code_lexicon(&ac, lex, 1) != 0) { free(lex); return NULL; }
    }
    size_t len = (size_t)sizes[0], count = (size_t)sizes[1], actual = len;
    uint8_t *z = (uint8_t *)zeroed(count), *raw = z;
    if (count) code_symbols(&ac, z, count, mode, 1);
    int bad = ac.pos != ac.cap;
    if (mode) {
        raw = (uint8_t *)zeroed(len);
        bad |= wrt_decode(z, count, lex, raw, len, &actual) != 0;
        free(z);
        free(lex);
    }
    if (bad || actual != len || crc32_of(raw, len) != crc) { free(raw); return NULL; }
    *out_n = len;
    return raw;
}

static uint8_t *load(const char *path, size_t *n) {
    FILE *f = fopen(path, "rb");
    if (!f) { perror(path); return NULL; }
    size_t cap = 1 << 16, used = 0, got;
    uint8_t *buf = (uint8_t *)zeroed(cap);
    while ((got = fread(buf + used, 1, cap - used, f)) > 0) {
        used += got;
        if (used < cap) continue;
        uint8_t *more = (uint8_t *)realloc(buf, cap *= 2);
        if (!more) { fprintf(stderr, "Out of memory\n"); exit(1); }
        buf = more;
    }
    int bad = ferror(f);
    fclose(f);
    if (bad || used > RAW_LIMIT) { fprintf(stderr, "Cannot read %s\n", path); free(buf); return NULL; }
    *n = used;
    return buf;
}

int main(int argc, char **argv) {
    int decode = argc > 1 && !strcmp(argv[1], "d"), pick = -1, ok = argc > 1;
    if (argc == 5 && !decode) {
        if (!strcmp(argv[2], "--raw")) pick = MODE_RAW;
        else if (!strcmp(argv[2], "--wrt")) pick = MODE_WRT;
        else ok = 0;
    } else if (argc != 4) ok = 0;
    if (!ok || (!decode && strcmp(argv[1], "c"))) {
        fprintf(stderr, "Usage: wwx_beat c [--raw|--wrt] INPUT ARCHIVE\n"
                        "       wwx_beat d ARCHIVE OUTPUT\n"
                        "Without a flag, both modes run and the smaller archive is kept.\n");
        return 2;
    }
    init_tables();
    init_model_tables();
    size_t n = 0, out_n = 0;
    uint8_t *in = load(argv[argc - 2], &n), *out;
    if (!in) return 1;
    if (decode) {
        out = unpack(in, n, &out_n);
        if (!out) { fprintf(stderr, "Damaged archive, or made by another build\n"); free(in); return 1; }
    } else {
        out = pack(in, n, pick < 0 ? MODE_WRT : (uint32_t)pick, &out_n);
        if (pick < 0) {
            size_t raw_n;
            uint8_t *raw = pack(in, n, MODE_RAW, &raw_n);
            if (raw_n <= out_n) { free(out); out = raw; out_n = raw_n; }
            else free(raw);
        }
    }
    FILE *f = fopen(argv[argc - 1], "wbx");
    if (!f) { perror(argv[argc - 1]); return 1; }
    int bad = fwrite(out, 1, out_n, f) != out_n;
    if (fclose(f) || bad) { fprintf(stderr, "Write failed\n"); return 1; }
    fprintf(stderr, "%zu -> %zu bytes\n", n, out_n);
    free(out);
    free(in);
    return 0;
}
