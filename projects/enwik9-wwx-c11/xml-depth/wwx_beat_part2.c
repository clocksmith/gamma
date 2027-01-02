/*
 * wwx_beat.c - Part 2 of 2
 * 16-Channel Context Mixing Engine, 5-Bank Logistic Mixer + 2-Stage SSE, CLI Driver
 */

#include <time.h>

#define HASH_BUCKETS_BITS  19               /* 524,288 buckets per model */
#define HASH_BUCKETS       (1U << HASH_BUCKETS_BITS)
#define HASH_BUCKET_SLOTS  4
#define MATCH_BUF_BITS     24               /* 16 MiB ring buffer */
#define MATCH_BUF_SIZE     (1U << MATCH_BUF_BITS)
#define MATCH_HT_BITS      21               /* 2,097,152 entries */
#define MATCH_HT_SIZE      (1U << MATCH_HT_BITS)

#define MIX_BANKS          5
#define MIX_CTX_PER_BANK   256
#define SSE_BINS           33
#define SSE1_CTX           1024
#define SSE2_CTX           1024

/* ================= Adaptive StateMap & Hash Context Table ================= */

typedef struct {
    uint32_t t[256]; /* packed (cnt:12 | p:20) */
    uint8_t  last_st;
} StateMap;

static void sm_init(StateMap *sm) {
    for (int i = 0; i < 256; i++) sm->t[i] = g_state_p0[i];
    sm->last_st = 0;
}

static inline int sm_pred(StateMap *sm, uint8_t st) {
    sm->last_st = st;
    int p12 = (int)((sm->t[st] & 0xFFFFFU) >> 8);
    if (p12 < 1) p12 = 1;
    if (p12 > 4095) p12 = 4095;
    return p12;
}

static inline void sm_update(StateMap *sm, int y) {
    uint32_t v = sm->t[sm->last_st];
    uint32_t c = v >> 20;
    int32_t  p = (int32_t)(v & 0xFFFFFU);
    int32_t  err = (y << 20) - p;
    p += (int32_t)(((int64_t)err * g_dt[c < 1023U ? c : 1023U]) >> 14);
    if (p < 256) p = 256;
    if (p > 1048319) p = 1048319;
    if (c < 1023U) c++;
    sm->t[sm->last_st] = (c << 20) | (uint32_t)p;
}

/* Direct adaptive probability cell (cnt:12 | p:20) */
static inline int cell_pred(uint32_t v) {
    int p12 = (int)((v & 0xFFFFFU) >> 8);
    if (p12 < 1) p12 = 1;
    if (p12 > 4095) p12 = 4095;
    return p12;
}

static inline uint32_t cell_update(uint32_t v, int y) {
    uint32_t c = v >> 20;
    int32_t  p = (int32_t)(v & 0xFFFFFU);
    int32_t  err = (y << 20) - p;
    p += (int32_t)(((int64_t)err * g_dt[c < 1023U ? c : 1023U]) >> 14);
    if (p < 256) p = 256;
    if (p > 1048319) p = 1048319;
    if (c < 1023U) c++;
    return (c << 20) | (uint32_t)p;
}

typedef struct {
    uint32_t tag;
    uint8_t  st;
    uint8_t  pad[3];
} HashSlot;

typedef struct {
    HashSlot *slots; /* HASH_BUCKETS * HASH_BUCKET_SLOTS */
    uint8_t  *last_st_ptr;
} HashModel;

static void hm_init(HashModel *hm) {
    size_t total = (size_t)HASH_BUCKETS * HASH_BUCKET_SLOTS;
    hm->slots = (HashSlot *)calloc(total, sizeof(HashSlot));
    if (!hm->slots) { fprintf(stderr, "OOM hm_init\n"); exit(1); }
    hm->last_st_ptr = &hm->slots[0].st;
}

static void hm_free(HashModel *hm) {
    free(hm->slots);
    hm->slots = NULL;
}

static inline uint8_t hm_lookup(HashModel *hm, uint32_t h) {
    uint32_t bidx = (h & (HASH_BUCKETS - 1U)) * HASH_BUCKET_SLOTS;
    uint32_t tag  = (h >> HASH_BUCKETS_BITS) ^ (h * 0x9E3779B9U);
    if (tag == 0U) tag = 1U;
    HashSlot *b = &hm->slots[bidx];
    for (int i = 0; i < HASH_BUCKET_SLOTS; i++) {
        if (b[i].tag == tag) {
            hm->last_st_ptr = &b[i].st;
            return b[i].st;
        }
        if (b[i].tag == 0U) {
            b[i].tag = tag;
            b[i].st  = 0U;
            hm->last_st_ptr = &b[i].st;
            return 0U;
        }
    }
    /* Replace slot 3 with lowest-cost FIFO shift */
    b[3] = b[2];
    b[2] = b[1];
    b[1] = b[0];
    b[0].tag = tag;
    b[0].st  = 0U;
    hm->last_st_ptr = &b[0].st;
    return 0U;
}

static inline void hm_update(HashModel *hm, int y) {
    *hm->last_st_ptr = g_nex[*hm->last_st_ptr][y & 1];
}

/* ================= 2-Stage Secondary Symbol Estimation (SSE) ================= */

typedef struct {
    uint32_t *tab; /* nctx * SSE_BINS packed (cnt:12 | p:20) */
    int       nctx;
    int       last_i0;
    int       last_i1;
    int       last_frac; /* 0..255 */
} SSE;

static void sse_init(SSE *s, int nctx) {
    s->nctx = nctx;
    size_t total = (size_t)nctx * SSE_BINS;
    s->tab = (uint32_t *)malloc(total * sizeof(uint32_t));
    if (!s->tab) { fprintf(stderr, "OOM sse_init\n"); exit(1); }
    for (int c = 0; c < nctx; c++) {
        for (int b = 0; b < SSE_BINS; b++) {
            int d = (b - 16) * 128;
            int p12 = squash_d(d);
            s->tab[c * SSE_BINS + b] = (8U << 20) | ((uint32_t)p12 << 8);
        }
    }
    s->last_i0 = 0;
    s->last_i1 = 0;
    s->last_frac = 0;
}

static void sse_free(SSE *s) {
    free(s->tab);
    s->tab = NULL;
}

static inline int sse_pred(SSE *s, int p12, int ctx) {
    if (ctx < 0) ctx = 0;
    if (ctx >= s->nctx) ctx = s->nctx - 1;
    int d = stretch_p(p12) + 2048; /* 1..4095 */
    if (d < 0) d = 0;
    if (d > 4095) d = 4095;
    int bin  = d >> 7;             /* 0..31 */
    int frac = (d & 127) << 1;     /* 0..254 */
    if (bin >= SSE_BINS - 1) {
        bin  = SSE_BINS - 2;
        frac = 255;
    }
    int base = ctx * SSE_BINS;
    s->last_i0   = base + bin;
    s->last_i1   = base + bin + 1;
    s->last_frac = frac;
    int p0 = cell_pred(s->tab[s->last_i0]);
    int p1 = cell_pred(s->tab[s->last_i1]);
    int out = (p0 * (256 - frac) + p1 * frac) >> 8;
    if (out < 1) out = 1;
    if (out > 4095) out = 4095;
    return out;
}

static inline void sse_update(SSE *s, int y) {
    s->tab[s->last_i0] = cell_update(s->tab[s->last_i0], y);
    s->tab[s->last_i1] = cell_update(s->tab[s->last_i1], y);
}

/* ================= 16-Channel Context Mixing Engine ================= */

static inline uint8_t byte_class(uint8_t c) {
    if (c >= 'a' && c <= 'z') return 1U;
    if (c >= 'A' && c <= 'Z') return 2U;
    if (c >= '0' && c <= '9') return 3U;
    if (c == ' ' || c == '\t' || c == '\n' || c == '\r') return 4U;
    if (c == '<' || c == '>' || c == '/' || c == '=') return 5U;
    if (c >= 0x80U) return 6U;
    if (c < 0x20U) return 7U;
    return 0U;
}

static inline uint32_t mix_h32(uint32_t a, uint32_t b) {
    uint32_t h = a ^ (b + 0x9E3779B9U + (a << 6) + (a >> 2));
    h *= 0x85EBCA6BU;
    h ^= h >> 13;
    return h;
}

typedef struct {
    int mode;
    int bpos;      /* 0..7 */
    int c0;        /* partial byte with sentinel bit */
    int phase;     /* PHASE_NORM / PHASE_ESC / PHASE_D2LO */

    uint8_t b1, b2, b3, b4, b5, b6;
    uint8_t cls_hist;
    uint8_t word_len;
    uint8_t in_xml;
    uint8_t xml_depth;

    uint32_t w_hash;
    uint32_t w_prev_hash;
    uint32_t xml_hash;

    HashModel hm[NUM_HASH_MODELS];
    StateMap  sm_hm[NUM_HASH_MODELS];
    StateMap  sm_xml;
    StateMap  sm_ind;
    StateMap  sm_word;
    StateMap  sm_cls;

    uint32_t order1_cell[256][256];
    uint32_t phase_cell[3][256];
    uint8_t  ind_last_byte[65536];

    /* 16 MiB LZP match buffer + hash table */
    uint8_t  *mbuf;
    uint32_t *mht;
    uint32_t  mpos;
    uint32_t  match_ptr;
    uint32_t  match_len;
    int       match_active;
    int       last_match_pred;

    /* 5-bank logistic mixer: weights scaled by 2^16 */
    int32_t weights[MIX_BANKS][MIX_CTX_PER_BANK][NUM_CH];
    int     mix_ctx[MIX_BANKS];
    int     mix_x[NUM_CH];
    int     last_mix_p;

    SSE sse1;
    SSE sse2;
    int last_sse1_p;
    int last_sse2_p;
} CM;

static void cm_init(CM *cm, int mode) {
    memset(cm, 0, sizeof(*cm));
    cm->mode = mode;
    cm->c0 = 1;
    cm->phase = PHASE_NORM;
    cm->w_hash = 2166136261U;
    cm->w_prev_hash = 2166136261U;
    cm->xml_hash = 2166136261U;

    for (int i = 0; i < NUM_HASH_MODELS; i++) {
        hm_init(&cm->hm[i]);
        sm_init(&cm->sm_hm[i]);
    }
    sm_init(&cm->sm_xml);
    sm_init(&cm->sm_ind);
    sm_init(&cm->sm_word);
    sm_init(&cm->sm_cls);

    uint32_t init_cell = (1U << 20) | 524288U;
    for (int a = 0; a < 256; a++) {
        for (int b = 0; b < 256; b++) cm->order1_cell[a][b] = init_cell;
    }
    for (int p = 0; p < 3; p++) {
        for (int b = 0; b < 256; b++) cm->phase_cell[p][b] = init_cell;
    }

    cm->mbuf = (uint8_t *)calloc(MATCH_BUF_SIZE, 1);
    cm->mht  = (uint32_t *)malloc(MATCH_HT_SIZE * sizeof(uint32_t));
    if (!cm->mbuf || !cm->mht) { fprintf(stderr, "OOM cm match\n"); exit(1); }
    for (uint32_t i = 0; i < MATCH_HT_SIZE; i++) cm->mht[i] = 0xFFFFFFFFU;

    for (int b = 0; b < MIX_BANKS; b++) {
        for (int c = 0; c < MIX_CTX_PER_BANK; c++) {
            for (int k = 0; k < NUM_CH; k++) {
                cm->weights[b][c][k] = 4096; /* ~0.0625 * 16 = 1.0 total */
            }
        }
    }

    sse_init(&cm->sse1, SSE1_CTX);
    sse_init(&cm->sse2, SSE2_CTX);
}

static void cm_free(CM *cm) {
    for (int i = 0; i < NUM_HASH_MODELS; i++) hm_free(&cm->hm[i]);
    free(cm->mbuf);
    free(cm->mht);
    sse_free(&cm->sse1);
    sse_free(&cm->sse2);
}

static int cm_match_bit(CM *cm) {
    if (!cm->match_active || cm->match_len < 2U) return 2048;
    uint8_t mb = cm->mbuf[cm->match_ptr & (MATCH_BUF_SIZE - 1U)];
    int expected_prefix = (mb >> (8 - cm->bpos)) | (1 << cm->bpos);
    if (expected_prefix != cm->c0) {
        cm->match_active = 0;
        cm->match_len = 0;
        return 2048;
    }
    int bit = (mb >> (7 - cm->bpos)) & 1;
    uint32_t l = cm->match_len;
    int delta = (int)((l < 24U ? l : 24U) * 140U + 400U);
    if (delta > 2000) delta = 2000;
    return squash_d(bit ? delta : -delta);
}

static int cm_predict(CM *cm) {
    uint32_t c0 = (uint32_t)cm->c0;
    uint32_t b1 = cm->b1, b2 = cm->b2, b3 = cm->b3;
    uint32_t b4 = cm->b4, b5 = cm->b5, b6 = cm->b6;

    uint32_t h[NUM_HASH_MODELS];
    h[0] = mix_h32(0x101U, c0);
    h[1] = mix_h32(b1, c0);
    h[2] = mix_h32((b2 << 8) | b1, c0);
    h[3] = mix_h32((b3 << 16) | (b2 << 8) | b1, c0);
    h[4] = mix_h32((b4 << 24) | (b3 << 16) | (b2 << 8) | b1, c0);
    h[5] = mix_h32(mix_h32((b6 << 8) | b5, (b4 << 24) | (b3 << 16) | (b2 << 8) | b1), c0);
    h[6] = mix_h32(cm->w_hash, c0);
    h[7] = mix_h32((b3 << 8) | b1, c0);
    h[8] = mix_h32(cm->w_prev_hash ^ (cm->w_hash * 31U), c0);

    int p[NUM_CH];
    for (int i = 0; i < NUM_HASH_MODELS; i++) {
        uint8_t st = hm_lookup(&cm->hm[i], h[i]);
        p[i] = sm_pred(&cm->sm_hm[i], st);
    }

    p[9]  = cell_pred(cm->order1_cell[b1][c0]);
    p[10] = cell_pred(cm->phase_cell[cm->phase][c0]);
    p[11] = cm_match_bit(cm);
    cm->last_match_pred = p[11];

    uint8_t xml_st = (uint8_t)(((cm->xml_hash & 0x3FU) << 2) | (cm->in_xml << 1) | (cm->xml_depth & 1U));
    p[12] = sm_pred(&cm->sm_xml, xml_st);

    uint8_t ind_b = cm->ind_last_byte[(b2 << 8) | b1];
    p[13] = sm_pred(&cm->sm_ind, (uint8_t)(((ind_b >> 3) << 3) | (cm->bpos & 7)));

    uint8_t wbin = (cm->word_len < 15U) ? cm->word_len : 15U;
    p[14] = sm_pred(&cm->sm_word, (uint8_t)((wbin << 4) | (byte_class(b1) << 1) | (cm->bpos & 1)));

    p[15] = sm_pred(&cm->sm_cls, (uint8_t)((cm->cls_hist & 0xF8U) | (cm->bpos & 7)));

    for (int k = 0; k < NUM_CH; k++) {
        cm->mix_x[k] = stretch_p(p[k]);
    }

    int wb = (cm->word_len < 3U) ? 0 : (cm->word_len < 7U) ? 1 : (cm->word_len < 12U) ? 2 : 3;
    cm->mix_ctx[0] = ((cm->phase & 3) << 6) | ((cm->bpos & 7) << 3) | (b1 >> 5);
    cm->mix_ctx[1] = (int)b1;
    cm->mix_ctx[2] = (cm->match_active ? 128 : 0) | (cm->c0 & 127);
    cm->mix_ctx[3] = ((cm->bpos & 7) << 5) | ((byte_class(b1) & 7) << 2) | (byte_class(b2) & 3);
    cm->mix_ctx[4] = ((cm->xml_depth & 7) << 5) | (wb << 3) | ((cm->in_xml & 1) << 2) | (cm->phase & 3);

    int64_t sum = 0;
    for (int b = 0; b < MIX_BANKS; b++) {
        const int32_t *w = cm->weights[b][cm->mix_ctx[b]];
        for (int k = 0; k < NUM_CH; k++) {
            sum += (int64_t)w[k] * (int64_t)cm->mix_x[k];
        }
    }
    int d = (int)(sum / (MIX_BANKS * 65536LL));
    int mp = squash_d(d);
    cm->last_mix_p = mp;

    int s1ctx = ((cm->bpos & 7) << 7) | (b1 >> 1);
    int p1 = sse_pred(&cm->sse1, mp, s1ctx);
    cm->last_sse1_p = p1;

    int s2ctx = (((cm->phase & 3) << 8) | (int)b1) & (SSE2_CTX - 1);
    int p2 = sse_pred(&cm->sse2, p1, s2ctx);
    cm->last_sse2_p = p2;

    int out = (p2 * 3 + p1) >> 2;
    if (out < 1) out = 1;
    if (out > 4095) out = 4095;
    return out;
}

static void cm_update_byte(CM *cm, uint8_t ch) {
    cm->ind_last_byte[(cm->b2 << 8) | cm->b1] = ch;

    cm->b6 = cm->b5;
    cm->b5 = cm->b4;
    cm->b4 = cm->b3;
    cm->b3 = cm->b2;
    cm->b2 = cm->b1;
    cm->b1 = ch;

    uint8_t cls = byte_class(ch);
    cm->cls_hist = (uint8_t)((cm->cls_hist << 3) | (cls & 7U));

    if (cm->mode == MODE_WRT) {
        if (cm->phase == PHASE_ESC) {
            cm->phase = PHASE_NORM;
        } else if (cm->phase == PHASE_D2LO) {
            cm->phase = PHASE_NORM;
        } else if (ch == ESC_LIT) {
            cm->phase = PHASE_ESC;
        } else if (ch >= 0xE0U) {
            cm->phase = PHASE_D2LO;
        }
    }

    if (is_ascii_alpha(ch) || ch >= 0x80U) {
        cm->w_hash = (cm->w_hash ^ ch) * 16777619U;
        if (cm->word_len < 255U) cm->word_len++;
    } else {
        if (cm->word_len > 0U) {
            cm->w_prev_hash = cm->w_hash;
            cm->w_hash = 2166136261U;
            cm->word_len = 0U;
        }
    }

    if (ch == '<') {
        cm->in_xml = 1U;
        if (cm->xml_depth < 15U) cm->xml_depth++;
        cm->xml_hash = 2166136261U;
    } else if (ch == '>') {
        cm->in_xml = 0U;
    } else if (cm->in_xml) {
        cm->xml_hash = (cm->xml_hash ^ ch) * 16777619U;
        if (ch == '/' && cm->b2 == '<' && cm->xml_depth > 0U) {
            cm->xml_depth = (cm->xml_depth >= 2U) ? (uint8_t)(cm->xml_depth - 2U) : 0U;
        }
    }

    /* Update 16 MiB match buffer */
    cm->mbuf[cm->mpos & (MATCH_BUF_SIZE - 1U)] = ch;
    cm->mpos++;
    if (cm->match_active) {
        cm->match_ptr++;
        if (cm->match_len < 4096U) cm->match_len++;
    }
    if (cm->mpos >= 4U) {
        uint32_t p0 = cm->mpos - 1U;
        uint32_t p1 = cm->mpos - 2U;
        uint32_t p2 = cm->mpos - 3U;
        uint32_t p3 = cm->mpos - 4U;
        uint32_t key = ((uint32_t)cm->mbuf[p0 & (MATCH_BUF_SIZE - 1U)]) |
                       ((uint32_t)cm->mbuf[p1 & (MATCH_BUF_SIZE - 1U)] << 8) |
                       ((uint32_t)cm->mbuf[p2 & (MATCH_BUF_SIZE - 1U)] << 16) |
                       ((uint32_t)cm->mbuf[p3 & (MATCH_BUF_SIZE - 1U)] << 24);
        uint32_t slot = (key * 0x9E3779B9U) >> (32 - MATCH_HT_BITS);
        uint32_t prev = cm->mht[slot];
        cm->mht[slot] = cm->mpos;
        if (!cm->match_active && prev != 0xFFFFFFFFU && (cm->mpos - prev) < (MATCH_BUF_SIZE - 16U)) {
            uint32_t q0 = prev - 1U;
            uint32_t q1 = prev - 2U;
            uint32_t q2 = prev - 3U;
            uint32_t q3 = prev - 4U;
            if (cm->mbuf[q0 & (MATCH_BUF_SIZE - 1U)] == cm->mbuf[p0 & (MATCH_BUF_SIZE - 1U)] &&
                cm->mbuf[q1 & (MATCH_BUF_SIZE - 1U)] == cm->mbuf[p1 & (MATCH_BUF_SIZE - 1U)] &&
                cm->mbuf[q2 & (MATCH_BUF_SIZE - 1U)] == cm->mbuf[p2 & (MATCH_BUF_SIZE - 1U)] &&
                cm->mbuf[q3 & (MATCH_BUF_SIZE - 1U)] == cm->mbuf[p3 & (MATCH_BUF_SIZE - 1U)]) {
                cm->match_ptr    = prev;
                cm->match_len    = 4U;
                cm->match_active = 1;
            }
        }
    }
}

static void cm_update(CM *cm, int y) {
    for (int i = 0; i < NUM_HASH_MODELS; i++) {
        hm_update(&cm->hm[i], y);
        sm_update(&cm->sm_hm[i], y);
    }
    cm->order1_cell[cm->b1][cm->c0]   = cell_update(cm->order1_cell[cm->b1][cm->c0], y);
    cm->phase_cell[cm->phase][cm->c0] = cell_update(cm->phase_cell[cm->phase][cm->c0], y);
    sm_update(&cm->sm_xml, y);
    sm_update(&cm->sm_ind, y);
    sm_update(&cm->sm_word, y);
    sm_update(&cm->sm_cls, y);

    sse_update(&cm->sse1, y);
    sse_update(&cm->sse2, y);

    int err = (y << 12) - cm->last_mix_p; /* -4095 .. +4095 */
    for (int b = 0; b < MIX_BANKS; b++) {
        int32_t *w = cm->weights[b][cm->mix_ctx[b]];
        for (int k = 0; k < NUM_CH; k++) {
            int32_t upd = (int32_t)(((int64_t)err * (int64_t)cm->mix_x[k]) >> 16);
            int32_t nw = w[k] + upd;
            if (nw < -131072) nw = -131072;
            if (nw >  131072) nw =  131072;
            w[k] = nw;
        }
    }

    cm->c0 = (cm->c0 << 1) | (y & 1);
    cm->bpos++;
    if (cm->bpos == 8) {
        uint8_t ch = (uint8_t)(cm->c0 & 0xFF);
        cm->bpos = 0;
        cm->c0 = 1;
        cm_update_byte(cm, ch);
    }
}

/* ================= File I/O, Header Helpers & CLI Driver ================= */

static void put_u32_le(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v & 0xFFU);
    p[1] = (uint8_t)((v >> 8) & 0xFFU);
    p[2] = (uint8_t)((v >> 16) & 0xFFU);
    p[3] = (uint8_t)((v >> 24) & 0xFFU);
}

static uint32_t get_u32_le(const uint8_t *p) {
    return ((uint32_t)p[0]) |
           ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) |
           ((uint32_t)p[3] << 24);
}

static void put_u64_le(uint8_t *p, uint64_t v) {
    put_u32_le(p, (uint32_t)(v & 0xFFFFFFFFULL));
    put_u32_le(p + 4, (uint32_t)(v >> 32));
}

static uint64_t get_u64_le(const uint8_t *p) {
    return (uint64_t)get_u32_le(p) | ((uint64_t)get_u32_le(p + 4) << 32);
}

static uint8_t *read_entire_file(const char *path, size_t *out_len) {
    FILE *fp = fopen(path, "rb");
    if (!fp) { fprintf(stderr, "Cannot open input: %s\n", path); exit(1); }
    if (fseek(fp, 0, SEEK_END) != 0) { fprintf(stderr, "fseek failed: %s\n", path); fclose(fp); exit(1); }
    long sz = ftell(fp);
    if (sz < 0) { fprintf(stderr, "ftell failed: %s\n", path); fclose(fp); exit(1); }
    if (fseek(fp, 0, SEEK_SET) != 0) { fprintf(stderr, "fseek failed: %s\n", path); fclose(fp); exit(1); }
    size_t n = (size_t)sz;
    uint8_t *buf = (uint8_t *)malloc(n ? n : 1);
    if (!buf) { fprintf(stderr, "OOM read_entire_file\n"); fclose(fp); exit(1); }
    if (n > 0 && fread(buf, 1, n, fp) != n) {
        fprintf(stderr, "fread failed: %s\n", path);
        free(buf);
        fclose(fp);
        exit(1);
    }
    fclose(fp);
    *out_len = n;
    return buf;
}

static void write_entire_file(const char *path, const uint8_t *hdr, size_t hlen,
                              const uint8_t *body, size_t blen) {
    FILE *fp = fopen(path, "wb");
    if (!fp) { fprintf(stderr, "Cannot open output: %s\n", path); exit(1); }
    if (hlen > 0 && fwrite(hdr, 1, hlen, fp) != hlen) {
        fprintf(stderr, "fwrite header failed\n"); fclose(fp); exit(1);
    }
    if (blen > 0 && fwrite(body, 1, blen, fp) != blen) {
        fprintf(stderr, "fwrite body failed\n"); fclose(fp); exit(1);
    }
    fclose(fp);
}

static int cmd_compress(const char *in_path, const char *out_path, int force_raw) {
    size_t raw_len = 0;
    uint8_t *raw = read_entire_file(in_path, &raw_len);
    int mode = (force_raw || raw_len < 64) ? MODE_RAW : MODE_WRT;

    AC ac;
    ac_init_enc(&ac, raw_len / 2 + 65536);

    uint8_t *stream = raw;
    size_t stream_len = raw_len;
    Lexicon *lex = NULL;

    if (mode == MODE_WRT) {
        lex = (Lexicon *)calloc(1, sizeof(Lexicon));
        if (!lex) { fprintf(stderr, "OOM Lexicon\n"); exit(1); }
        build_lexicon(raw, raw_len, lex);
        if (lex->v1_cnt == 0 && lex->v2_cnt == 0) {
            mode = MODE_RAW;
        } else {
            code_lexicon(&ac, lex, 0);
            stream = wrt_encode(raw, raw_len, lex, &stream_len);
        }
    }

    if (stream_len > 0) {
        CM *cm = (CM *)malloc(sizeof(CM));
        if (!cm) { fprintf(stderr, "OOM CM\n"); exit(1); }
        cm_init(cm, mode);
        for (size_t i = 0; i < stream_len; i++) {
            uint8_t byte = stream[i];
            for (int b = 7; b >= 0; b--) {
                int y = (byte >> b) & 1;
                int p12 = cm_predict(cm);
                ac_enc_bit(&ac, p12, y);
                cm_update(cm, y);
            }
        }
        cm_free(cm);
        free(cm);
    }

    if (raw_len > 0) ac_flush_enc(&ac);

    uint8_t hdr[24];
    memset(hdr, 0, sizeof(hdr));
    put_u32_le(hdr, MAGIC_WWB);
    hdr[4] = (uint8_t)mode;
    put_u64_le(hdr + 8, (uint64_t)raw_len);
    put_u64_le(hdr + 16, (uint64_t)stream_len);

    write_entire_file(out_path, hdr, sizeof(hdr), ac.buf, ac.pos);

    size_t total = sizeof(hdr) + ac.pos;
    double bpb = raw_len ? ((double)total * 8.0 / (double)raw_len) : 0.0;
    printf("Compressed %zu -> %zu bytes (mode=%s, %.4f bpb)\n",
           raw_len, total, mode == MODE_WRT ? "WRT" : "RAW", bpb);

    if (stream != raw) free(stream);
    free(lex);
    free(ac.buf);
    free(raw);
    return 0;
}

static int cmd_decompress(const char *in_path, const char *out_path) {
    size_t file_len = 0;
    uint8_t *buf = read_entire_file(in_path, &file_len);
    if (file_len < 24 || get_u32_le(buf) != MAGIC_WWB) {
        fprintf(stderr, "Invalid WWB1 archive\n");
        free(buf);
        return 1;
    }

    int mode = (int)buf[4];
    uint64_t raw_len_u64 = get_u64_le(buf + 8);
    uint64_t stream_len_u64 = get_u64_le(buf + 16);
    if ((mode != MODE_RAW && mode != MODE_WRT) ||
        raw_len_u64 > (uint64_t)SIZE_MAX || stream_len_u64 > (uint64_t)SIZE_MAX) {
        fprintf(stderr, "Corrupt archive header\n");
        free(buf);
        return 1;
    }
    size_t raw_len = (size_t)raw_len_u64;
    size_t stream_len = (size_t)stream_len_u64;

    if (raw_len == 0) {
        write_entire_file(out_path, NULL, 0, NULL, 0);
        printf("Decompressed 0 bytes\n");
        free(buf);
        return 0;
    }

    AC ac;
    ac_init_dec(&ac, buf + 24, file_len - 24);

    Lexicon *lex = NULL;
    if (mode == MODE_WRT) {
        lex = (Lexicon *)calloc(1, sizeof(Lexicon));
        if (!lex) { fprintf(stderr, "OOM Lexicon\n"); free(buf); exit(1); }
        if (code_lexicon(&ac, lex, 1) != 0) {
            fprintf(stderr, "Corrupt lexicon header\n");
            free(lex);
            free(buf);
            return 1;
        }
    }

    uint8_t *stream = (uint8_t *)malloc(stream_len ? stream_len : 1);
    if (!stream) { fprintf(stderr, "OOM stream\n"); free(lex); free(buf); exit(1); }

    if (stream_len > 0) {
        CM *cm = (CM *)malloc(sizeof(CM));
        if (!cm) { fprintf(stderr, "OOM CM\n"); exit(1); }
        cm_init(cm, mode);
        for (size_t i = 0; i < stream_len; i++) {
            uint8_t byte = 0;
            for (int b = 7; b >= 0; b--) {
                int p12 = cm_predict(cm);
                int y = ac_dec_bit(&ac, p12);
                cm_update(cm, y);
                byte = (uint8_t)((byte << 1) | y);
            }
            stream[i] = byte;
        }
        cm_free(cm);
        free(cm);
    }

    if (mode == MODE_WRT) {
        uint8_t *raw = (uint8_t *)malloc(raw_len);
        if (!raw) { fprintf(stderr, "OOM raw out\n"); exit(1); }
        size_t actual = 0;
        if (wrt_decode(stream, stream_len, lex, raw, raw_len, &actual) != 0 || actual != raw_len) {
            fprintf(stderr, "WRT decode mismatch: expected %zu, got %zu\n", raw_len, actual);
            free(raw);
            free(stream);
            free(lex);
            free(buf);
            return 1;
        }
        write_entire_file(out_path, NULL, 0, raw, raw_len);
        free(raw);
    } else {
        if (stream_len != raw_len) {
            fprintf(stderr, "RAW length mismatch\n");
            free(stream);
            free(buf);
            return 1;
        }
        write_entire_file(out_path, NULL, 0, stream, raw_len);
    }

    printf("Decompressed %zu bytes (mode=%s)\n", raw_len, mode == MODE_WRT ? "WRT" : "RAW");
    free(stream);
    free(lex);
    free(buf);
    return 0;
}

int main(int argc, char **argv) {
    if (argc < 4) {
        fprintf(stderr, "Usage:\n  %s c [--raw] <input> <output>\n  %s d <input> <output>\n",
                argv[0], argv[0]);
        return 1;
    }

    init_tables();
    clock_t t0 = clock();
    int rc = 1;

    if (strcmp(argv[1], "c") == 0) {
        int force_raw = 0;
        int idx = 2;
        if (idx < argc && strcmp(argv[idx], "--raw") == 0) {
            force_raw = 1;
            idx++;
        }
        if (argc - idx != 2) {
            fprintf(stderr, "Usage: %s c [--raw] <input> <output>\n", argv[0]);
            return 1;
        }
        rc = cmd_compress(argv[idx], argv[idx + 1], force_raw);
    } else if (strcmp(argv[1], "d") == 0 && argc == 4) {
        rc = cmd_decompress(argv[2], argv[3]);
    } else {
        fprintf(stderr, "Unknown command: %s\n", argv[1]);
        return 1;
    }

    double secs = (double)(clock() - t0) / (double)CLOCKS_PER_SEC;
    if (rc == 0) fprintf(stderr, "Elapsed: %.3fs\n", secs);
    return rc;
}
