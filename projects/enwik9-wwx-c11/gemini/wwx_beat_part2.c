/*
 * wwx_beat.c — Part 2 of 2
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

static inline void cell_update(uint32_t *cell, int y, uint32_t max_c) {
    uint32_t v = *cell;
    uint32_t c = v >> 20;
    int32_t  p = (int32_t)(v & 0xFFFFFU);
    int32_t  err = (y << 20) - p;
    p += (int32_t)(((int64_t)err * g_dt[c < max_c ? c : max_c]) >> 14);
    if (p < 256) p = 256;
    if (p > 1048319) p = 1048319;
    if (c < max_c) c++;
    *cell = (c << 20) | (uint32_t)p;
}

/* 4-way set-associative bit-history hash table (12 bytes per bucket) */
typedef struct {
    uint16_t tag[HASH_BUCKET_SLOTS];
    uint8_t  st[HASH_BUCKET_SLOTS];
} HashBucket;

typedef struct {
    HashBucket *tab;
    uint32_t    mask;
    uint8_t    *last_ptr;
    StateMap    sm;
} HashModel;

static void hm_init(HashModel *hm, uint32_t bits) {
    uint32_t n = 1U << bits;
    hm->tab = (HashBucket *)calloc(n, sizeof(HashBucket));
    if (!hm->tab) { fprintf(stderr, "OOM HashModel\n"); exit(1); }
    hm->mask = n - 1U;
    hm->last_ptr = NULL;
    sm_init(&hm->sm);
}

static void hm_free(HashModel *hm) {
    free(hm->tab);
    hm->tab = NULL;
}

static inline uint32_t mix32(uint32_t h) {
    h ^= h >> 16;
    h *= 0x7FEB352DU;
    h ^= h >> 15;
    h *= 0x846CA68BU;
    h ^= h >> 16;
    return h;
}

static inline uint8_t *hm_find(HashModel *hm, uint32_t h) {
    uint32_t m = mix32(h);
    HashBucket *b = &hm->tab[m & hm->mask];
    uint16_t tag = (uint16_t)((m >> 16) | 1U); /* nonzero tag */
    int empty = -1;
    for (int i = 0; i < HASH_BUCKET_SLOTS; i++) {
        if (b->tag[i] == tag) return &b->st[i];
        if (b->tag[i] == 0U && empty < 0) empty = i;
    }
    int slot = empty;
    if (slot < 0) {
        /* Evict lowest-priority (smallest state index, preferring young states) */
        slot = 0;
        for (int i = 1; i < HASH_BUCKET_SLOTS; i++) {
            if (b->st[i] < b->st[slot]) slot = i;
        }
    }
    b->tag[slot] = tag;
    b->st[slot]  = 0U;
    return &b->st[slot];
}

static inline int hm_pred(HashModel *hm, uint32_t ctx_hash, uint32_t c0) {
    uint8_t *p = hm_find(hm, ctx_hash ^ (c0 * 0x9E3779B1U));
    hm->last_ptr = p;
    return sm_pred(&hm->sm, *p);
}

static inline void hm_update(HashModel *hm, int y) {
    *hm->last_ptr = g_nex[*hm->last_ptr][y];
    sm_update(&hm->sm, y);
}

/* ================= Dual-Order Ring-Buffer Match Model ================= */

typedef struct {
    uint8_t  *buf;
    uint32_t *ht4;
    uint32_t *ht8;
    uint32_t  pos;
    uint32_t  match_pos;
    uint32_t  mlen;
    uint8_t   expected;
    uint32_t  h4, h8;
} MatchModel;

static void mm_init(MatchModel *mm) {
    mm->buf = (uint8_t *)calloc(MATCH_BUF_SIZE, 1);
    mm->ht4 = (uint32_t *)calloc(MATCH_HT_SIZE, sizeof(uint32_t));
    mm->ht8 = (uint32_t *)calloc(MATCH_HT_SIZE, sizeof(uint32_t));
    if (!mm->buf || !mm->ht4 || !mm->ht8) { fprintf(stderr, "OOM MatchModel\n"); exit(1); }
    mm->pos = 0U;
    mm->match_pos = 0U;
    mm->mlen = 0U;
    mm->expected = 0U;
    mm->h4 = 0U;
    mm->h8 = 0U;
}

static void mm_free(MatchModel *mm) {
    free(mm->buf);
    free(mm->ht4);
    free(mm->ht8);
}

static inline int mm_pred(const MatchModel *mm, int bpos) {
    if (mm->mlen == 0U) return 2048;
    int bit = (mm->expected >> (7 - bpos)) & 1;
    uint32_t L = mm->mlen;
    if (L > 255U) L = 255U;
    /* Confidence increases smoothly with match length */
    int p = (int)(4096U - (2048U / (L + 1U)));
    if (p > 4088) p = 4088;
    return bit ? p : (4096 - p);
}

static inline void mm_update_bit(MatchModel *mm, int bpos, int y) {
    if (mm->mlen > 0U) {
        int bit = (mm->expected >> (7 - bpos)) & 1;
        if (bit != y) mm->mlen = 0U;
    }
}

static inline void mm_update_byte(MatchModel *mm, uint8_t b) {
    const uint32_t bmask = MATCH_BUF_SIZE - 1U;
    const uint32_t hmask = MATCH_HT_SIZE - 1U;

    mm->buf[mm->pos & bmask] = b;
    mm->pos++;

    if (mm->mlen > 0U) {
        mm->match_pos++;
        if (mm->mlen < 65535U) mm->mlen++;
    }

    uint32_t p = mm->pos;
    if (p >= 4U) {
        uint32_t k4 = ((uint32_t)mm->buf[(p - 1U) & bmask]) |
                      ((uint32_t)mm->buf[(p - 2U) & bmask] << 8) |
                      ((uint32_t)mm->buf[(p - 3U) & bmask] << 16) |
                      ((uint32_t)mm->buf[(p - 4U) & bmask] << 24);
        mm->h4 = mix32(k4) & hmask;
    }
    if (p >= 8U) {
        uint32_t k8a = ((uint32_t)mm->buf[(p - 1U) & bmask]) |
                       ((uint32_t)mm->buf[(p - 2U) & bmask] << 8) |
                       ((uint32_t)mm->buf[(p - 3U) & bmask] << 16) |
                       ((uint32_t)mm->buf[(p - 4U) & bmask] << 24);
        uint32_t k8b = ((uint32_t)mm->buf[(p - 5U) & bmask]) |
                       ((uint32_t)mm->buf[(p - 6U) & bmask] << 8) |
                       ((uint32_t)mm->buf[(p - 7U) & bmask] << 16) |
                       ((uint32_t)mm->buf[(p - 8U) & bmask] << 24);
        mm->h8 = mix32(k8a ^ (k8b * 0x9E3779B1U)) & hmask;
    }

    if (mm->mlen == 0U && p >= 8U) {
        uint32_t cand = mm->ht8[mm->h8];
        if (cand != 0U && cand < p && (p - cand) < (MATCH_BUF_SIZE - 16U)) {
            uint32_t len = 0U;
            while (len < 64U && len < cand &&
                   mm->buf[(p - 1U - len) & bmask] == mm->buf[(cand - 1U - len) & bmask]) {
                len++;
            }
            if (len >= 6U) {
                mm->match_pos = cand;
                mm->mlen = len;
            }
        }
        if (mm->mlen == 0U) {
            cand = mm->ht4[mm->h4];
            if (cand != 0U && cand < p && (p - cand) < (MATCH_BUF_SIZE - 16U)) {
                uint32_t len = 0U;
                while (len < 32U && len < cand &&
                       mm->buf[(p - 1U - len) & bmask] == mm->buf[(cand - 1U - len) & bmask]) {
                    len++;
                }
                if (len >= 4U) {
                    mm->match_pos = cand;
                    mm->mlen = len;
                }
            }
        }
    }

    if (p >= 4U) mm->ht4[mm->h4] = p;
    if (p >= 8U) mm->ht8[mm->h8] = p;

    if (mm->mlen > 0U) {
        mm->expected = mm->buf[mm->match_pos & bmask];
    }
}

/* ================= 5-Bank Logistic Mixer + 2-Stage Interpolated SSE ================= */

typedef struct {
    int32_t w[MIX_BANKS][MIX_CTX_PER_BANK][NUM_CH + 1]; /* 16 channels + bias */
    int32_t meta_w[MIX_BANKS];                          /* Q12 blend weights */
    int     bank_ctx[MIX_BANKS];
    int     bank_p[MIX_BANKS];
    int     bank_x[MIX_BANKS];
    int     in_x[NUM_CH];
} Mixer;

static void mixer_init(Mixer *mx) {
    memset(mx, 0, sizeof(*mx));
    for (int b = 0; b < MIX_BANKS; b++) {
        mx->meta_w[b] = 819; /* ~1/5 in Q12 */
        for (int c = 0; c < MIX_CTX_PER_BANK; c++) {
            for (int i = 0; i < NUM_CH; i++) mx->w[b][c][i] = 4096; /* 1/16 in Q16 */
            mx->w[b][c][NUM_CH] = 0;
        }
    }
}

static inline int mixer_predict(Mixer *mx, const int *x, const int *ctx) {
    for (int i = 0; i < NUM_CH; i++) mx->in_x[i] = x[i];
    int64_t meta_sum = 0;
    for (int b = 0; b < MIX_BANKS; b++) {
        int c = ctx[b] & (MIX_CTX_PER_BANK - 1);
        mx->bank_ctx[b] = c;
        const int32_t *wb = mx->w[b][c];
        int64_t sum = (int64_t)wb[NUM_CH] << 7;
        for (int i = 0; i < NUM_CH; i++) {
            sum += (int64_t)wb[i] * (int64_t)x[i];
        }
        int d = (int)(sum >> 16);
        int pb = squash_d(d);
        int xb = stretch_p(pb);
        mx->bank_p[b] = pb;
        mx->bank_x[b] = xb;
        meta_sum += (int64_t)mx->meta_w[b] * (int64_t)xb;
    }
    return squash_d((int)(meta_sum >> 12));
}

static inline void mixer_update(Mixer *mx, int y, int p_meta) {
    /* Update 5 bank weight vectors */
    for (int b = 0; b < MIX_BANKS; b++) {
        int32_t *wb = mx->w[b][mx->bank_ctx[b]];
        int32_t err = ((y << 12) - mx->bank_p[b]); /* in [-4095, +4095] */
        for (int i = 0; i < NUM_CH; i++) {
            int32_t delta = (int32_t)(((int64_t)mx->in_x[i] * err + 16384) >> 15);
            int32_t nw = wb[i] + delta;
            if (nw < -131072) nw = -131072;
            if (nw >  131072) nw =  131072;
            wb[i] = nw;
        }
        int32_t bdelta = (err + 16) >> 5;
        int32_t nb = wb[NUM_CH] + bdelta;
        if (nb < -65536) nb = -65536;
        if (nb >  65536) nb =  65536;
        wb[NUM_CH] = nb;
    }
    /* Update meta weights */
    int32_t merr = (y << 12) - p_meta;
    for (int b = 0; b < MIX_BANKS; b++) {
        int32_t md = (int32_t)(((int64_t)mx->bank_x[b] * merr + 32768) >> 18);
        int32_t nw = mx->meta_w[b] + md;
        if (nw < 0) nw = 0;
        if (nw > 4096) nw = 4096;
        mx->meta_w[b] = nw;
    }
}

/* Interpolated Secondary Symbol Estimator (APM) */
typedef struct {
    uint32_t *t;
    int       nctx;
    int       last_idx;
    int       last_w;
} SSE;

static void sse_init(SSE *s, int nctx) {
    s->nctx = nctx;
    s->t = (uint32_t *)malloc((size_t)nctx * SSE_BINS * sizeof(uint32_t));
    if (!s->t) { fprintf(stderr, "OOM SSE\n"); exit(1); }
    for (int c = 0; c < nctx; c++) {
        for (int i = 0; i < SSE_BINS; i++) {
            int d = (i - 16) * 128; /* -2048 .. +2048 */
            int p12 = squash_d(d);
            s->t[c * SSE_BINS + i] = (4U << 20) | ((uint32_t)p12 << 8);
        }
    }
    s->last_idx = 0;
    s->last_w   = 0;
}

static void sse_free(SSE *s) {
    free(s->t);
    s->t = NULL;
}

static inline int sse_pred(SSE *s, int p12, int ctx) {
    int d = stretch_p(p12) + 2048; /* [1 .. 4095] */
    if (d < 0) d = 0;
    if (d > 4095) d = 4095;
    int bin = d >> 7;              /* 0 .. 31 */
    int w   = d & 127;             /* 0 .. 127 */
    int idx = (ctx & (s->nctx - 1)) * SSE_BINS + bin;
    s->last_idx = idx;
    s->last_w   = w;
    uint32_t p0 = (s->t[idx]     & 0xFFFFFU) >> 8;
    uint32_t p1 = (s->t[idx + 1] & 0xFFFFFU) >> 8;
    int res = (int)((p0 * (uint32_t)(128 - w) + p1 * (uint32_t)w + 64U) >> 7);
    if (res < 1) res = 1;
    if (res > 4095) res = 4095;
    return res;
}

static inline void sse_update(SSE *s, int y) {
    cell_update(&s->t[s->last_idx],     y, 255U);
    cell_update(&s->t[s->last_idx + 1], y, 255U);
}

/* ================= 16-Channel Context Mixing Engine ================= */

typedef struct {
    int      is_wrt;
    int      phase;
    int      bpos;
    uint32_t c0;
    uint8_t  hist[8];         /* hist[0]=c1 .. hist[7]=c8 */

    /* Token / word / XML structural trackers */
    uint32_t tok1, tok2;      /* last two completed WRT tokens or words */
    uint32_t cur_word;
    uint32_t xml_tag_hash;
    uint32_t cur_tag_hash;
    uint8_t  in_xml_tag;
    uint8_t  last_macro;
    uint16_t col;
    uint16_t d2_hi;

    /* Ch 0: Order-0 (phase * 256 + c0) */
    uint32_t ord0[3 * 256];
    /* Ch 1: Order-1 (c1 * 256 + c0) */
    uint32_t *ord1;
    /* Ch 2: Dual-order MatchModel */
    MatchModel mm;
    /* Ch 3: Direct ICM (phase, c1, c0) */
    uint8_t  *icm_st;
    StateMap  icm_sm;
    uint32_t  icm_idx;
    /* Ch 4: Token/XML class + c1 + c0 */
    uint8_t  *cls_st;
    StateMap  cls_sm;
    uint32_t  cls_idx;
    /* Ch 5: Skip-1 direct (c2, c0) */
    uint8_t  *sk1_st;
    StateMap  sk1_sm;
    uint32_t  sk1_idx;
    /* Ch 6: Column + line-structure (col_bucket, xml_state, c0) */
    uint8_t  *col_st;
    StateMap  col_sm;
    uint32_t  col_idx;

    /* Ch 7..15: 9 Hash Context Models (NUM_HASH_MODELS = 9) */
    HashModel hm[NUM_HASH_MODELS];
    uint32_t  hctx[NUM_HASH_MODELS];

    /* 5-bank logistic mixer + 2-stage SSE */
    Mixer    mx;
    SSE      sse1;
    SSE      sse2;
    int      last_p_meta;
} CM;

static inline uint8_t byte_class(uint8_t c, int is_wrt) {
    if (is_wrt) {
        if (c >= 0xE0U) return 7;               /* tier-2 word high byte */
        if (c >= 0x80U) return 6;               /* tier-1 word */
        if (c <= 0x03U) return 5;               /* escape / case / nosp */
        if (g_macro_by_code[c] >= 0) return 4;  /* MediaWiki/XML macro */
    }
    if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z')) return 1;
    if (c >= '0' && c <= '9') return 2;
    if (c == ' ' || c == '\n' || c == '\t' || c == '\r') return 3;
    return 0;
}

static void cm_compute_byte_hashes(CM *cm) {
    uint32_t c1 = cm->hist[0], c2 = cm->hist[1], c3 = cm->hist[2], c4 = cm->hist[3];
    uint32_t c5 = cm->hist[4], c6 = cm->hist[5], c7 = cm->hist[6], c8 = cm->hist[7];
    uint32_t ph = (uint32_t)cm->phase;

    uint32_t o2 = (ph << 16) | (c2 << 8) | c1;
    uint32_t o3 = (o2 * 2654435761U) ^ (c3 * 2246822519U);
    uint32_t o4 = (o3 * 2654435761U) ^ (c4 * 3266489917U);
    uint32_t o6 = (o4 * 2654435761U) ^ ((c5 << 8) | c6);
    uint32_t o8 = (o6 * 2654435761U) ^ ((c7 << 8) | c8);

    cm->hctx[0] = o2 ^ 0x11111111U;
    cm->hctx[1] = o3 ^ 0x22222222U;
    cm->hctx[2] = o4 ^ 0x33333333U;
    cm->hctx[3] = o6 ^ 0x44444444U;
    cm->hctx[4] = o8 ^ 0x55555555U;
    cm->hctx[5] = (cm->tok1 * 2654435761U) ^ (c1 << 4) ^ (ph << 16) ^ 0x66666666U;
    cm->hctx[6] = (cm->tok1 * 2654435761U) ^ (cm->tok2 * 2246822519U) ^ 0x77777777U;
    cm->hctx[7] = (((c1 << 8) | c3) * 2654435761U) ^ (((c2 << 8) | c4) * 3266489917U) ^ 0x88888888U;
    cm->hctx[8] = (cm->xml_tag_hash * 2654435761U) ^ ((uint32_t)cm->last_macro << 12) ^ (c1 << 2) ^ ph ^ 0x99999999U;
}

static void cm_init(CM *cm, int is_wrt) {
    memset(cm, 0, sizeof(*cm));
    cm->is_wrt = is_wrt;
    cm->phase  = PHASE_NORM;
    cm->c0     = 1U;
    cm->bpos   = 0;

    for (int i = 0; i < 3 * 256; i++) cm->ord0[i] = (1U << 20) | 524288U;

    cm->ord1 = (uint32_t *)malloc(65536U * sizeof(uint32_t));
    if (!cm->ord1) { fprintf(stderr, "OOM ord1\n"); exit(1); }
    for (int i = 0; i < 65536; i++) cm->ord1[i] = (1U << 20) | 524288U;

    mm_init(&cm->mm);

    cm->icm_st = (uint8_t *)calloc(3U * 65536U, 1);
    cm->cls_st = (uint8_t *)calloc(65536U, 1);
    cm->sk1_st = (uint8_t *)calloc(65536U, 1);
    cm->col_st = (uint8_t *)calloc(65536U, 1);
    if (!cm->icm_st || !cm->cls_st || !cm->sk1_st || !cm->col_st) {
        fprintf(stderr, "OOM direct state maps\n");
        exit(1);
    }
    sm_init(&cm->icm_sm);
    sm_init(&cm->cls_sm);
    sm_init(&cm->sk1_sm);
    sm_init(&cm->col_sm);

    /* Balanced memory across 9 hash models (~54 MiB total) */
    static const uint32_t HBITS[NUM_HASH_MODELS] = { 17, 18, 19, 19, 19, 19, 18, 18, 18 };
    for (int i = 0; i < NUM_HASH_MODELS; i++) {
        hm_init(&cm->hm[i], HBITS[i]);
    }

    mixer_init(&cm->mx);
    sse_init(&cm->sse1, SSE1_CTX);
    sse_init(&cm->sse2, SSE2_CTX);
    cm_compute_byte_hashes(cm);
}

static void cm_free(CM *cm) {
    free(cm->ord1);
    mm_free(&cm->mm);
    free(cm->icm_st);
    free(cm->cls_st);
    free(cm->sk1_st);
    free(cm->col_st);
    for (int i = 0; i < NUM_HASH_MODELS; i++) hm_free(&cm->hm[i]);
    sse_free(&cm->sse1);
    sse_free(&cm->sse2);
}

static inline int cm_predict(CM *cm) {
    int x[NUM_CH];
    uint32_t c0 = cm->c0;
    uint8_t  c1 = cm->hist[0];
    uint8_t  c2 = cm->hist[1];
    uint8_t  cls1 = byte_class(c1, cm->is_wrt);
    uint8_t  cls2 = byte_class(c2, cm->is_wrt);

    /* Ch 0: Order-0 */
    x[0] = stretch_p(cell_pred(cm->ord0[(uint32_t)cm->phase * 256U + c0]));
    /* Ch 1: Order-1 */
    x[1] = stretch_p(cell_pred(cm->ord1[((uint32_t)c1 << 8) | c0]));
    /* Ch 2: MatchModel */
    x[2] = stretch_p(mm_pred(&cm->mm, cm->bpos));
    /* Ch 3: Direct ICM (phase, c1, c0) */
    cm->icm_idx = ((uint32_t)cm->phase << 16) | ((uint32_t)c1 << 8) | c0;
    x[3] = stretch_p(sm_pred(&cm->icm_sm, cm->icm_st[cm->icm_idx]));
    /* Ch 4: Token/XML class context */
    cm->cls_idx = (((uint32_t)(cm->xml_tag_hash & 15U) << 12) |
                   ((uint32_t)cls1 << 9) | ((uint32_t)cm->in_xml_tag << 8) | c0) & 65535U;
    x[4] = stretch_p(sm_pred(&cm->cls_sm, cm->cls_st[cm->cls_idx]));
    /* Ch 5: Skip-1 direct (c2, c0) */
    cm->sk1_idx = ((uint32_t)c2 << 8) | c0;
    x[5] = stretch_p(sm_pred(&cm->sk1_sm, cm->sk1_st[cm->sk1_idx]));
    /* Ch 6: Column + structural alignment */
    uint32_t col_b = (cm->col < 16U) ? cm->col : (16U + ((cm->col >> 3) & 15U));
    cm->col_idx = (((col_b & 31U) << 11) | ((uint32_t)(cm->last_macro & 7U) << 8) | c0) & 65535U;
    x[6] = stretch_p(sm_pred(&cm->col_sm, cm->col_st[cm->col_idx]));

    /* Ch 7..15: 9 Hash Context Models */
    for (int i = 0; i < NUM_HASH_MODELS; i++) {
        x[7 + i] = stretch_p(hm_pred(&cm->hm[i], cm->hctx[i], c0));
    }

    /* 5-bank mixer contexts */
    uint32_t mb = 0;
    if (cm->mm.mlen >= 16U) mb = 3;
    else if (cm->mm.mlen >= 8U) mb = 2;
    else if (cm->mm.mlen >= 4U) mb = 1;

    int mctx[MIX_BANKS];
    mctx[0] = (int)(c0 & 255U);
    mctx[1] = (int)(((c1 >> 4) << 4) | (cm->bpos << 1) | (cm->mm.mlen > 0U ? 1 : 0));
    mctx[2] = (int)((cm->phase << 6) | (cls1 << 3) | cm->bpos);
    mctx[3] = (int)((mb << 6) | (cls2 << 3) | cm->bpos);
    mctx[4] = (int)((cm->in_xml_tag << 7) | (cls1 << 4) | (cm->bpos << 1) | (c1 == c2 ? 1 : 0));

    int p_meta = mixer_predict(&cm->mx, x, mctx);
    cm->last_p_meta = p_meta;

    /* 2-stage SSE */
    int s1_ctx = (int)(((uint32_t)cm->phase << 8) | (c0 & 255U));
    int p_s1 = sse_pred(&cm->sse1, p_meta, s1_ctx);
    int p_b1 = (3 * p_s1 + p_meta + 2) >> 2;

    int s2_ctx = (int)((((uint32_t)(c1 >> 2) & 63U) << 4) | ((uint32_t)(cm->mm.mlen > 0U ? 1U : 0U) << 3) | (uint32_t)cm->bpos);
    int p_s2 = sse_pred(&cm->sse2, p_b1, s2_ctx);
    int p_fin = (3 * p_s2 + p_b1 + 2) >> 2;
    if (p_fin < 1) p_fin = 1;
    if (p_fin > 4095) p_fin = 4095;
    return p_fin;
}

static inline void cm_update(CM *cm, int y) {
    uint32_t c0 = cm->c0;
    uint8_t  c1 = cm->hist[0];

    cell_update(&cm->ord0[(uint32_t)cm->phase * 256U + c0], y, 1023U);
    cell_update(&cm->ord1[((uint32_t)c1 << 8) | c0], y, 511U);
    mm_update_bit(&cm->mm, cm->bpos, y);

    cm->icm_st[cm->icm_idx] = g_nex[cm->icm_st[cm->icm_idx]][y];
    sm_update(&cm->icm_sm, y);

    cm->cls_st[cm->cls_idx] = g_nex[cm->cls_st[cm->cls_idx]][y];
    sm_update(&cm->cls_sm, y);

    cm->sk1_st[cm->sk1_idx] = g_nex[cm->sk1_st[cm->sk1_idx]][y];
    sm_update(&cm->sk1_sm, y);

    cm->col_st[cm->col_idx] = g_nex[cm->col_st[cm->col_idx]][y];
    sm_update(&cm->col_sm, y);

    for (int i = 0; i < NUM_HASH_MODELS; i++) hm_update(&cm->hm[i], y);

    mixer_update(&cm->mx, y, cm->last_p_meta);
    sse_update(&cm->sse1, y);
    sse_update(&cm->sse2, y);

    cm->c0 = (cm->c0 << 1) | (uint32_t)y;
    cm->bpos++;

    if (cm->bpos == 8) {
        uint8_t b = (uint8_t)(cm->c0 & 0xFFU);
        cm->c0   = 1U;
        cm->bpos = 0;

        for (int k = 7; k > 0; k--) cm->hist[k] = cm->hist[k - 1];
        cm->hist[0] = b;
        mm_update_byte(&cm->mm, b);

        /* Column & XML/macro/token state tracking */
        if (b == '\n') {
            cm->col = 0;
        } else if (cm->col < 65000U) {
            cm->col++;
        }

        if (cm->is_wrt) {
            if (cm->phase == PHASE_ESC) {
                cm->phase = PHASE_NORM;
                cm->cur_word = (cm->cur_word * 16777619U) ^ b;
            } else if (cm->phase == PHASE_D2LO) {
                cm->phase = PHASE_NORM;
                uint32_t tok = 0x10000U | ((uint32_t)cm->d2_hi << 8) | b;
                cm->tok2 = cm->tok1;
                cm->tok1 = tok;
                cm->cur_word = 0U;
            } else {
                if (b == ESC_LIT) {
                    cm->phase = PHASE_ESC;
                } else if (b >= 0xE0U) {
                    cm->phase = PHASE_D2LO;
                    cm->d2_hi = (uint16_t)(b - 0xE0U);
                } else if (b >= 0x80U) {
                    cm->tok2 = cm->tok1;
                    cm->tok1 = 0x20000U | b;
                    cm->cur_word = 0U;
                } else if (g_macro_by_code[b] >= 0) {
                    cm->last_macro = b;
                    cm->tok2 = cm->tok1;
                    cm->tok1 = 0x30000U | b;
                    cm->xml_tag_hash = (cm->xml_tag_hash * 131U) ^ b;
                    cm->in_xml_tag = 0;
                    cm->cur_word = 0U;
                } else {
                    if (b == '<') {
                        cm->in_xml_tag = 1;
                        cm->cur_tag_hash = 2166136261U;
                    } else if (b == '>') {
                        cm->in_xml_tag = 0;
                        cm->xml_tag_hash = cm->cur_tag_hash;
                    } else if (cm->in_xml_tag) {
                        cm->cur_tag_hash = (cm->cur_tag_hash ^ b) * 16777619U;
                    }
                    if (is_ascii_alpha(b)) {
                        cm->cur_word = (cm->cur_word * 16777619U) ^ (uint8_t)(b | 32U);
                    } else if (cm->cur_word != 0U) {
                        cm->tok2 = cm->tok1;
                        cm->tok1 = cm->cur_word;
                        cm->cur_word = 0U;
                    }
                }
            }
        } else {
            if (b == '<') {
                cm->in_xml_tag = 1;
                cm->cur_tag_hash = 2166136261U;
            } else if (b == '>') {
                cm->in_xml_tag = 0;
                cm->xml_tag_hash = cm->cur_tag_hash;
            } else if (cm->in_xml_tag) {
                cm->cur_tag_hash = (cm->cur_tag_hash ^ b) * 16777619U;
            }
            if (is_ascii_alpha(b)) {
                cm->cur_word = (cm->cur_word * 16777619U) ^ (uint8_t)(b | 32U);
            } else if (cm->cur_word != 0U) {
                cm->tok2 = cm->tok1;
                cm->tok1 = cm->cur_word;
                cm->cur_word = 0U;
            }
        }

        cm_compute_byte_hashes(cm);
    }
}

/* ================= Archive Framing & End-to-End Codec ================= */

#define HDR_SIZE 24U

static void put_u32_le(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v & 0xFFU);
    p[1] = (uint8_t)((v >> 8) & 0xFFU);
    p[2] = (uint8_t)((v >> 16) & 0xFFU);
    p[3] = (uint8_t)((v >> 24) & 0xFFU);
}

static void put_u64_le(uint8_t *p, uint64_t v) {
    for (int i = 0; i < 8; i++) p[i] = (uint8_t)((v >> (i * 8)) & 0xFFU);
}

static uint32_t get_u32_le(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static uint64_t get_u64_le(const uint8_t *p) {
    uint64_t v = 0;
    for (int i = 0; i < 8; i++) v |= ((uint64_t)p[i] << (i * 8));
    return v;
}

/* force_mode: -1 = auto, MODE_RAW = 0, MODE_WRT = 1 */
static uint8_t *wwx_compress(const uint8_t *in, size_t raw_len, int force_mode,
                             size_t *out_len, uint8_t *used_mode) {
    uint8_t mode = MODE_RAW;
    Lexicon *lex = NULL;
    uint8_t *wrt_buf = NULL;
    const uint8_t *stream = in;
    size_t stream_len = raw_len;

    if (raw_len > 0 && force_mode != (int)MODE_RAW) {
        lex = (Lexicon *)malloc(sizeof(Lexicon));
        if (!lex) { fprintf(stderr, "OOM Lexicon\n"); exit(1); }
        build_lexicon(in, raw_len, lex);
        if (force_mode == (int)MODE_WRT || (raw_len >= 512 && (lex->v1_cnt + lex->v2_cnt) >= 8)) {
            wrt_buf = wrt_encode(in, raw_len, lex, &stream_len);
            if (force_mode == (int)MODE_WRT || stream_len < raw_len) {
                mode = MODE_WRT;
                stream = wrt_buf;
            } else {
                free(wrt_buf);
                wrt_buf = NULL;
                free(lex);
                lex = NULL;
                stream = in;
                stream_len = raw_len;
            }
        } else {
            free(lex);
            lex = NULL;
        }
    }

    AC ac;
    ac_init_enc(&ac, raw_len / 2 + 65536);
    for (size_t i = 0; i < HDR_SIZE; i++) ac_put(&ac, 0U);

    put_u32_le(ac.buf + 0, MAGIC_WWB);
    ac.buf[4] = mode;
    ac.buf[5] = 0U;
    ac.buf[6] = 0U;
    ac.buf[7] = 0U;
    put_u64_le(ac.buf + 8,  (uint64_t)raw_len);
    put_u64_le(ac.buf + 16, (uint64_t)stream_len);

    if (raw_len > 0) {
        if (mode == MODE_WRT) {
            if (code_lexicon(&ac, lex, 0) != 0) {
                fprintf(stderr, "Lexicon encode failed\n");
                exit(1);
            }
        }
        CM *cm = (CM *)malloc(sizeof(CM));
        if (!cm) { fprintf(stderr, "OOM CM\n"); exit(1); }
        cm_init(cm, mode == MODE_WRT);

        for (size_t i = 0; i < stream_len; i++) {
            uint8_t b = stream[i];
            for (int bit = 7; bit >= 0; bit--) {
                int y = (b >> bit) & 1;
                int p = cm_predict(cm);
                ac_enc_bit(&ac, p, y);
                cm_update(cm, y);
            }
        }
        ac_flush_enc(&ac);
        cm_free(cm);
        free(cm);
    }

    free(wrt_buf);
    free(lex);
    *out_len = ac.pos;
    if (used_mode) *used_mode = mode;
    return ac.buf;
}

static uint8_t *wwx_decompress(const uint8_t *arc, size_t arc_len, size_t *out_len) {
    if (arc_len < HDR_SIZE) return NULL;
    if (get_u32_le(arc + 0) != MAGIC_WWB) return NULL;

    uint8_t  mode       = arc[4];
    uint64_t raw_len64  = get_u64_le(arc + 8);
    uint64_t strm_len64 = get_u64_le(arc + 16);
    if (mode != MODE_RAW && mode != MODE_WRT) return NULL;
    if (mode == MODE_RAW && strm_len64 != raw_len64) return NULL;

    size_t raw_len    = (size_t)raw_len64;
    size_t stream_len = (size_t)strm_len64;
    uint8_t *out = (uint8_t *)malloc(raw_len ? raw_len : 1U);
    if (!out) { fprintf(stderr, "OOM decompress out\n"); exit(1); }

    if (raw_len == 0) {
        *out_len = 0;
        return out;
    }

    AC ac;
    ac_init_dec(&ac, arc + HDR_SIZE, arc_len - HDR_SIZE);

    Lexicon *lex = NULL;
    if (mode == MODE_WRT) {
        lex = (Lexicon *)calloc(1, sizeof(Lexicon));
        if (!lex) { fprintf(stderr, "OOM Lexicon dec\n"); exit(1); }
        if (code_lexicon(&ac, lex, 1) != 0) {
            free(lex);
            free(out);
            return NULL;
        }
    }

    uint8_t *stream = (mode == MODE_WRT) ? (uint8_t *)malloc(stream_len ? stream_len : 1U) : out;
    if (!stream) { fprintf(stderr, "OOM stream dec\n"); exit(1); }

    CM *cm = (CM *)malloc(sizeof(CM));
    if (!cm) { fprintf(stderr, "OOM CM dec\n"); exit(1); }
    cm_init(cm, mode == MODE_WRT);

    for (size_t i = 0; i < stream_len; i++) {
        uint8_t b = 0U;
        for (int bit = 7; bit >= 0; bit--) {
            int p = cm_predict(cm);
            int y = ac_dec_bit(&ac, p);
            cm_update(cm, y);
            b = (uint8_t)((b << 1) | (uint8_t)y);
        }
        stream[i] = b;
    }

    cm_free(cm);
    free(cm);

    if (mode == MODE_WRT) {
        size_t actual = 0;
        int rc = wrt_decode(stream, stream_len, lex, out, raw_len, &actual);
        free(stream);
        free(lex);
        if (rc != 0 || actual != raw_len) {
            free(out);
            return NULL;
        }
    }

    *out_len = raw_len;
    return out;
}

/* ================= File I/O & CLI Driver ================= */

static uint8_t *read_all(const char *path, size_t *out_len) {
    FILE *f = fopen(path, "rb");
    if (!f) { perror(path); return NULL; }
    if (fseek(f, 0, SEEK_END) != 0) { fclose(f); return NULL; }
    long sz = ftell(f);
    if (sz < 0) { fclose(f); return NULL; }
    rewind(f);
    size_t n = (size_t)sz;
    uint8_t *buf = (uint8_t *)malloc(n ? n : 1U);
    if (!buf) { fclose(f); fprintf(stderr, "OOM read_all\n"); return NULL; }
    if (n > 0 && fread(buf, 1, n, f) != n) {
        free(buf);
        fclose(f);
        fprintf(stderr, "Short read: %s\n", path);
        return NULL;
    }
    fclose(f);
    *out_len = n;
    return buf;
}

static int write_all(const char *path, const uint8_t *buf, size_t n) {
    FILE *f = fopen(path, "wb");
    if (!f) { perror(path); return -1; }
    if (n > 0 && fwrite(buf, 1, n, f) != n) {
        fclose(f);
        fprintf(stderr, "Short write: %s\n", path);
        return -1;
    }
    if (fclose(f) != 0) { perror(path); return -1; }
    return 0;
}

static double now_sec(void) {
    struct timespec ts;
    timespec_get(&ts, TIME_UTC);
    return (double)ts.tv_sec + (double)ts.tv_nsec * 1e-9;
}

static void usage(const char *prog) {
    fprintf(stderr,
            "Usage:\n"
            "  %s c [--raw|--wrt] <input> <output>   Compress\n"
            "  %s d <input> <output>                 Decompress\n"
            "  %s v [--raw|--wrt] <input>            Compress + decompress + bit-exact verify\n",
            prog, prog, prog);
}

int main(int argc, char **argv) {
    if (argc < 3) { usage(argv[0]); return 1; }
    init_tables();

    const char *cmd = argv[1];
    int force_mode = -1;
    int argi = 2;
    while (argi < argc && argv[argi][0] == '-') {
        if (strcmp(argv[argi], "--raw") == 0) force_mode = (int)MODE_RAW;
        else if (strcmp(argv[argi], "--wrt") == 0) force_mode = (int)MODE_WRT;
        else { usage(argv[0]); return 1; }
        argi++;
    }

    if (strcmp(cmd, "c") == 0) {
        if (argc - argi != 2) { usage(argv[0]); return 1; }
        size_t in_len = 0, out_len = 0;
        uint8_t *in = read_all(argv[argi], &in_len);
        if (!in) return 1;
        uint8_t mode = MODE_RAW;
        double t0 = now_sec();
        uint8_t *arc = wwx_compress(in, in_len, force_mode, &out_len, &mode);
        double dt = now_sec() - t0;
        int rc = write_all(argv[argi + 1], arc, out_len);
        double bpb = in_len ? (8.0 * (double)out_len / (double)in_len) : 0.0;
        fprintf(stderr, "[compress] mode=%s raw=%zu arc=%zu (%.4f bpb) time=%.3fs\n",
                mode == MODE_WRT ? "WRT" : "RAW", in_len, out_len, bpb, dt);
        free(arc);
        free(in);
        return rc == 0 ? 0 : 1;
    }

    if (strcmp(cmd, "d") == 0) {
        if (argc - argi != 2) { usage(argv[0]); return 1; }
        size_t arc_len = 0, out_len = 0;
        uint8_t *arc = read_all(argv[argi], &arc_len);
        if (!arc) return 1;
        double t0 = now_sec();
        uint8_t *raw = wwx_decompress(arc, arc_len, &out_len);
        double dt = now_sec() - t0;
        if (!raw) {
            fprintf(stderr, "[decompress] ERROR: corrupt or invalid WWB1 archive\n");
            free(arc);
            return 1;
        }
        int rc = write_all(argv[argi + 1], raw, out_len);
        fprintf(stderr, "[decompress] arc=%zu raw=%zu time=%.3fs\n", arc_len, out_len, dt);
        free(raw);
        free(arc);
        return rc == 0 ? 0 : 1;
    }

    if (strcmp(cmd, "v") == 0) {
        if (argc - argi != 1) { usage(argv[0]); return 1; }
        size_t in_len = 0, arc_len = 0, dec_len = 0;
        uint8_t *in = read_all(argv[argi], &in_len);
        if (!in) return 1;
        uint8_t mode = MODE_RAW;
        double t0 = now_sec();
        uint8_t *arc = wwx_compress(in, in_len, force_mode, &arc_len, &mode);
        double t1 = now_sec();
        uint8_t *dec = wwx_decompress(arc, arc_len, &dec_len);
        double t2 = now_sec();
        int ok = (dec != NULL && dec_len == in_len && (in_len == 0 || memcmp(in, dec, in_len) == 0));
        double bpb = in_len ? (8.0 * (double)arc_len / (double)in_len) : 0.0;
        fprintf(stderr, "[verify] %s mode=%s raw=%zu arc=%zu (%.4f bpb) enc=%.3fs dec=%.3fs\n",
                ok ? "PASS" : "FAIL", mode == MODE_WRT ? "WRT" : "RAW",
                in_len, arc_len, bpb, t1 - t0, t2 - t1);
        free(dec);
        free(arc);
        free(in);
        return ok ? 0 : 1;
    }

    usage(argv[0]);
    return 1;
}
