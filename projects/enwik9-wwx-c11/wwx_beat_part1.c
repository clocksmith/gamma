/*
 * wwx_beat.c — Part 1 of 2
 * Self-contained C11 lossless Wikipedia/XML compressor (WRT + 16-ch CM/Mixer/SSE)
 *
 * Build (after appending Part 2):
 *   cat wwx_beat_part1.c wwx_beat_part2.c > wwx_beat.c
 *   cc -O3 -march=native -std=c11 -Wall -Wextra wwx_beat.c -lm -o wwx_beat
 */

#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAGIC_WWB       0x31425757U /* "WWB1" */
#define MODE_RAW        0U
#define MODE_WRT        1U

#define ESC_LIT         0x00U
#define ESC_CAP1        0x01U
#define ESC_CAPALL      0x02U
#define ESC_NOSP        0x03U

#define PHASE_NORM      0
#define PHASE_ESC       1
#define PHASE_D2LO      2

#define MAX_V1          96          /* 0x80 .. 0xDF */
#define MAX_V2          8192        /* 0xE0 .. 0xFF (32) x 256 */
#define MAX_WLEN        26
#define LEX_HT_BITS     16
#define LEX_HT_SIZE     (1 << LEX_HT_BITS)

#define NUM_HASH_MODELS 9
#define NUM_CH          16

typedef struct {
    uint8_t code;
    uint8_t len;
    uint8_t auto_sp;
    const char *str;
} MacroDef;

/* 26 fixed MediaWiki/XML boilerplate & entity macros (sorted longest-first) */
static const MacroDef G_MACROS[26] = {
    {0x08U, 52, 0, "Z</timestamp>\n      <contributor>\n        <username>"},
    {0x13U, 46, 0, "Z</timestamp>\n      <contributor>\n        <ip>"},
    {0x07U, 33, 0, "</id>\n      </contributor>\n      "},
    {0x14U, 33, 0, "</ip>\n      </contributor>\n      "},
    {0x12U, 33, 0, "</text>\n    </revision>\n  </page>"},
    {0x06U, 31, 0, "</id>\n    <revision>\n      <id>"},
    {0x11U, 27, 0, "<text xml:space=\"preserve\">"},
    {0x0BU, 26, 0, "</id>\n      <timestamp>200"},
    {0x0CU, 24, 0, "</username>\n        <id>"},
    {0x04U, 21, 0, "\n  <page>\n    <title>"},
    {0x05U, 17, 0, "</title>\n    <id>"},
    {0x10U, 17, 0, "</comment>\n      "},
    {0x0EU, 16, 0, "<minor />\n      "},
    {0x1AU, 11, 1, "http://www."},
    {0x1CU, 11, 0, "[[Category:"},
    {0x0FU,  9, 0, "<comment>"},
    {0x1BU,  7, 1, "http://"},
    {0x15U,  6, 0, "&quot;"},
    {0x19U,  6, 0, "&nbsp;"},
    {0x16U,  5, 0, "&amp;"},
    {0x17U,  4, 0, "&lt;"},
    {0x18U,  4, 0, "&gt;"},
    {0x1DU,  2, 1, "[["},
    {0x1EU,  2, 0, "]]"},
    {0x1FU,  2, 1, "{{"},
    {0x7FU,  2, 0, "}}"}
};

static int16_t  g_squash_tab[4096];
static int16_t  g_stretch_tab[4096];
static int32_t  g_dt[1024];
static uint8_t  g_nex[256][2];
static uint32_t g_state_p0[256];
static int8_t   g_macro_by_code[256];
static uint8_t  g_direct_ascii[256];
static uint8_t  g_auto_sp_byte[256];

static inline int stretch_p(int p) {
    if (p < 1) p = 1;
    if (p > 4095) p = 4095;
    return g_stretch_tab[p];
}

static inline int squash_d(int d) {
    if (d < -2047) return 1;
    if (d >  2047) return 4095;
    return g_squash_tab[d + 2048];
}

typedef struct { uint8_t n0, n1, lb; } StDesc;

static int find_state_idx(const StDesc *st, uint8_t n0, uint8_t n1, uint8_t lb) {
    for (;;) {
        for (int i = 0; i < 256; i++) {
            if (st[i].n0 == n0 && st[i].n1 == n1) {
                if (st[i].lb == 2 || st[i].lb == lb) return i;
            }
        }
        if (n1 == 0) { if (n0 > 46) n0 = 46; continue; }
        if (n0 == 0) { if (n1 > 46) n1 = 46; continue; }
        if (n1 == 1 && n0 > 28) { n0 = 28; continue; }
        if (n0 == 1 && n1 > 28) { n1 = 28; continue; }
        if (n0 == 2 && n1 > 20 && n1 <= 28) { n1 = 20; continue; }
        if (n1 == 2 && n0 > 20 && n0 <= 28) { n0 = 20; continue; }
        if (n0 > 1) n0 = (uint8_t)((n0 * 3 + 1) / 4);
        if (n1 > 1) n1 = (uint8_t)((n1 * 3 + 1) / 4);
    }
}

static void init_tables(void) {
    for (int i = 0; i < 4096; i++) {
        double d = (double)(i - 2048) / 256.0;
        int p = (int)floor(4096.0 / (1.0 + exp(-d)) + 0.5);
        if (p < 1) p = 1;
        if (p > 4095) p = 4095;
        g_squash_tab[i] = (int16_t)p;
    }
    for (int p = 1; p < 4096; p++) {
        double pr = (double)p / 4096.0;
        int s = (int)floor(256.0 * log(pr / (1.0 - pr)) + 0.5);
        if (s < -2047) s = -2047;
        if (s >  2047) s =  2047;
        g_stretch_tab[p] = (int16_t)s;
    }
    g_stretch_tab[0] = -2047;

    for (int i = 0; i < 1024; i++) {
        g_dt[i] = 16384 / (i + i + 3);
    }

    /* 256-state FSM: 1 + 92 + 30 + 90 + 42 + 1 = 256 */
    StDesc st[256];
    int idx = 0;
    st[idx++] = (StDesc){0, 0, 2};                                        /* 1  */
    for (uint8_t n = 1; n <= 46; n++) {                                   /* 92 */
        st[idx++] = (StDesc){n, 0, 0};
        st[idx++] = (StDesc){0, n, 1};
    }
    for (uint8_t s = 2; s <= 6; s++) {                                    /* 30 */
        for (uint8_t n0 = 1; n0 < s; n0++) {
            uint8_t n1 = (uint8_t)(s - n0);
            st[idx++] = (StDesc){n0, n1, 0};
            st[idx++] = (StDesc){n0, n1, 1};
        }
    }
    for (uint8_t s = 7; s <= 15; s++) {                                   /* 90 */
        for (uint8_t n0 = 1; n0 < s; n0++) {
            st[idx++] = (StDesc){n0, (uint8_t)(s - n0), 2};
        }
    }
    for (uint8_t n = 15; n <= 28; n++) {                                  /* 28 */
        st[idx++] = (StDesc){n, 1, 0};
        st[idx++] = (StDesc){1, n, 1};
    }
    for (uint8_t n = 14; n <= 20; n++) {                                  /* 14 */
        st[idx++] = (StDesc){n, 2, 0};
        st[idx++] = (StDesc){2, n, 1};
    }
    st[idx++] = (StDesc){10, 10, 2};                                      /* 1  */
    if (idx != 256) {
        fprintf(stderr, "FSM init error: %d states\n", idx);
        exit(1);
    }

    for (int i = 0; i < 256; i++) {
        uint8_t n0 = st[i].n0, n1 = st[i].n1;
        uint8_t d1_on_0 = (n1 > 2) ? (uint8_t)((n1 + 1) / 2) : n1;
        uint8_t d0_on_1 = (n0 > 2) ? (uint8_t)((n0 + 1) / 2) : n0;
        g_nex[i][0] = (uint8_t)find_state_idx(st, (uint8_t)(n0 + 1), d1_on_0, 0);
        g_nex[i][1] = (uint8_t)find_state_idx(st, d0_on_1, (uint8_t)(n1 + 1), 1);
        uint32_t num = (uint32_t)(2U * n1 + 1U) << 20;
        uint32_t den = (uint32_t)(2U * (n0 + n1) + 2U);
        uint32_t p20 = num / den;
        if (p20 < 256U) p20 = 256U;
        if (p20 > (1048575U - 256U)) p20 = 1048575U - 256U;
        uint32_t cnt = (uint32_t)(n0 + n1);
        if (cnt > 63U) cnt = 63U;
        g_state_p0[i] = (cnt << 20) | p20;
    }

    memset(g_macro_by_code, -1, sizeof(g_macro_by_code));
    memset(g_direct_ascii, 0, sizeof(g_direct_ascii));
    memset(g_auto_sp_byte, 0, sizeof(g_auto_sp_byte));

    g_direct_ascii[0x09] = 1;
    g_direct_ascii[0x0A] = 1;
    g_direct_ascii[0x0D] = 1;
    for (int c = 0x20; c <= 0x7E; c++) g_direct_ascii[c] = 1;

    for (int c = 'A'; c <= 'Z'; c++) g_auto_sp_byte[c] = 1;
    for (int c = 'a'; c <= 'z'; c++) g_auto_sp_byte[c] = 1;
    for (int c = '0'; c <= '9'; c++) g_auto_sp_byte[c] = 1;
    g_auto_sp_byte['('] = 1;
    g_auto_sp_byte['"'] = 1;
    g_auto_sp_byte['$'] = 1;

    for (int m = 0; m < 26; m++) {
        g_macro_by_code[G_MACROS[m].code] = (int8_t)m;
        if (G_MACROS[m].auto_sp) g_auto_sp_byte[G_MACROS[m].code] = 1;
    }
}

/* ================= 32-Bit Big-Endian Range / Arithmetic Coder ================= */

typedef struct {
    uint32_t x1, x2, x;
    uint8_t *buf;
    size_t   pos, cap;
} AC;

static void ac_put(AC *ac, uint8_t b) {
    if (ac->pos == ac->cap) {
        ac->cap = ac->cap ? (ac->cap * 2) : 65536;
        uint8_t *nb = (uint8_t *)realloc(ac->buf, ac->cap);
        if (!nb) { fprintf(stderr, "OOM ac_put\n"); exit(1); }
        ac->buf = nb;
    }
    ac->buf[ac->pos++] = b;
}

static inline uint8_t ac_get(AC *ac) {
    return (ac->pos < ac->cap) ? ac->buf[ac->pos++] : 0U;
}

static void ac_init_enc(AC *ac, size_t init_cap) {
    ac->x1 = 0U;
    ac->x2 = 0xFFFFFFFFU;
    ac->x  = 0U;
    ac->buf = (uint8_t *)malloc(init_cap ? init_cap : 65536);
    if (!ac->buf) { fprintf(stderr, "OOM ac_init_enc\n"); exit(1); }
    ac->pos = 0;
    ac->cap = init_cap ? init_cap : 65536;
}

static void ac_init_dec(AC *ac, const uint8_t *src, size_t len) {
    ac->x1 = 0U;
    ac->x2 = 0xFFFFFFFFU;
    ac->x  = 0U;
    ac->buf = (uint8_t *)src;
    ac->pos = 0;
    ac->cap = len;
    for (int i = 0; i < 4; i++) ac->x = (ac->x << 8) | ac_get(ac);
}

static inline void ac_enc_bit(AC *ac, int p12, int y) {
    uint32_t r = ac->x2 - ac->x1;
    uint32_t xmid = ac->x1 + (r >> 12) * (uint32_t)p12 + (((r & 0xFFFU) * (uint32_t)p12) >> 12);
    if (y) ac->x2 = xmid;
    else   ac->x1 = xmid + 1U;
    while (((ac->x1 ^ ac->x2) & 0xFF000000U) == 0U) {
        ac_put(ac, (uint8_t)(ac->x2 >> 24));
        ac->x1 <<= 8;
        ac->x2 = (ac->x2 << 8) | 0xFFU;
    }
}

static inline int ac_dec_bit(AC *ac, int p12) {
    uint32_t r = ac->x2 - ac->x1;
    uint32_t xmid = ac->x1 + (r >> 12) * (uint32_t)p12 + (((r & 0xFFFU) * (uint32_t)p12) >> 12);
    int y = (ac->x <= xmid);
    if (y) ac->x2 = xmid;
    else   ac->x1 = xmid + 1U;
    while (((ac->x1 ^ ac->x2) & 0xFF000000U) == 0U) {
        ac->x1 <<= 8;
        ac->x2 = (ac->x2 << 8) | 0xFFU;
        ac->x  = (ac->x  << 8) | ac_get(ac);
    }
    return y;
}

static void ac_flush_enc(AC *ac) {
    ac_put(ac, (uint8_t)(ac->x2 >> 24));
    ac_put(ac, (uint8_t)(ac->x2 >> 16));
    ac_put(ac, (uint8_t)(ac->x2 >>  8));
    ac_put(ac, (uint8_t)(ac->x2));
}

/* Packed (c:12 | p:20) adaptive bit coder for lexicon headers */
static int dict_sm_bit(AC *ac, uint32_t *cell, int y, int is_dec) {
    uint32_t v = *cell;
    uint32_t c = v >> 20;
    int32_t  p = (int32_t)(v & 0xFFFFFU);
    int p12 = (p >> 8);
    if (p12 < 1) p12 = 1;
    if (p12 > 4095) p12 = 4095;
    if (is_dec) y = ac_dec_bit(ac, p12);
    else        ac_enc_bit(ac, p12, y);
    int32_t err = (y << 20) - p;
    p += (int32_t)(((int64_t)err * g_dt[c < 1023U ? c : 1023U]) >> 14);
    if (p < 256) p = 256;
    if (p > 1048319) p = 1048319;
    if (c < 1023U) c++;
    *cell = (c << 20) | (uint32_t)p;
    return y;
}

/* ================= Atomic Single-Word MDL Lexicon & Coder ================= */

typedef struct {
    int v1_cnt;
    int v2_cnt;
    uint8_t v1_len[MAX_V1];
    char    v1_str[MAX_V1][MAX_WLEN + 1];
    uint8_t v2_len[MAX_V2];
    char    v2_str[MAX_V2][MAX_WLEN + 1];
    int32_t ht[LEX_HT_SIZE];
} Lexicon;

typedef struct {
    uint32_t cnt;
    uint32_t mod_cnt;
    uint32_t sp_cnt;
    int32_t  score1;
    int32_t  score2;
    uint8_t  len;
    char     w[MAX_WLEN + 1];
} WordCand;

static inline uint32_t hash_word(const char *s, int len) {
    uint32_t h = 2166136261U;
    for (int i = 0; i < len; i++) {
        h ^= (uint8_t)s[i];
        h *= 16777619U;
    }
    return h;
}

static void lex_rebuild_ht(Lexicon *lex) {
    for (int i = 0; i < LEX_HT_SIZE; i++) lex->ht[i] = -1;
    for (int id = 0; id < lex->v1_cnt; id++) {
        uint32_t slot = hash_word(lex->v1_str[id], lex->v1_len[id]) & (LEX_HT_SIZE - 1);
        while (lex->ht[slot] != -1) slot = (slot + 1) & (LEX_HT_SIZE - 1);
        lex->ht[slot] = (1 << 16) | id;
    }
    for (int id = 0; id < lex->v2_cnt; id++) {
        uint32_t slot = hash_word(lex->v2_str[id], lex->v2_len[id]) & (LEX_HT_SIZE - 1);
        while (lex->ht[slot] != -1) slot = (slot + 1) & (LEX_HT_SIZE - 1);
        lex->ht[slot] = (2 << 16) | id;
    }
}

static int lex_lookup(const Lexicon *lex, const char *lw, int len) {
    uint32_t slot = hash_word(lw, len) & (LEX_HT_SIZE - 1);
    for (;;) {
        int32_t v = lex->ht[slot];
        if (v == -1) return -1;
        int tier = v >> 16;
        int id   = v & 0xFFFF;
        if (tier == 1) {
            if (lex->v1_len[id] == len && memcmp(lex->v1_str[id], lw, (size_t)len) == 0) return v;
        } else {
            if (lex->v2_len[id] == len && memcmp(lex->v2_str[id], lw, (size_t)len) == 0) return v;
        }
        slot = (slot + 1) & (LEX_HT_SIZE - 1);
    }
}

static int cmp_cand_s1(const void *a, const void *b) {
    const WordCand *x = (const WordCand *)a, *y = (const WordCand *)b;
    if (y->score1 != x->score1) return (y->score1 > x->score1) ? 1 : -1;
    return strcmp(x->w, y->w);
}

static int cmp_cand_s2(const void *a, const void *b) {
    const WordCand *x = (const WordCand *)a, *y = (const WordCand *)b;
    if (y->score2 != x->score2) return (y->score2 > x->score2) ? 1 : -1;
    return strcmp(x->w, y->w);
}

static int cmp_cstr_slot(const void *a, const void *b) {
    return strcmp((const char *)a, (const char *)b);
}

static inline int is_ascii_alpha(uint8_t c) {
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');
}

static void build_lexicon(const uint8_t *in, size_t n, Lexicon *lex) {
    memset(lex, 0, sizeof(*lex));
    const uint32_t CAP_SLOTS = 1U << 19; /* 524,288 slots */
    WordCand *tab = (WordCand *)calloc(CAP_SLOTS, sizeof(WordCand));
    if (!tab) { fprintf(stderr, "OOM build_lexicon\n"); exit(1); }
    uint32_t used = 0;

    size_t i = 0;
    while (i < n) {
        if (!is_ascii_alpha(in[i]) || (i > 0 && in[i - 1] >= 0x80U)) {
            i++;
            continue;
        }
        size_t j = i;
        while (j < n && is_ascii_alpha(in[j])) j++;
        size_t wlen = j - i;
        if (wlen >= 2 && wlen <= MAX_WLEN && !(j < n && in[j] >= 0x80U)) {
            char lw[MAX_WLEN + 1];
            int up_cnt = 0;
            for (size_t k = 0; k < wlen; k++) {
                uint8_t c = in[i + k];
                if (c >= 'A' && c <= 'Z') { up_cnt++; lw[k] = (char)(c + 32); }
                else lw[k] = (char)c;
            }
            lw[wlen] = '\0';
            int valid_case = (up_cnt == 0) ||
                             (up_cnt == 1 && in[i] >= 'A' && in[i] <= 'Z') ||
                             (up_cnt == (int)wlen);
            if (valid_case) {
                uint32_t h = hash_word(lw, (int)wlen) & (CAP_SLOTS - 1);
                while (tab[h].cnt != 0) {
                    if (tab[h].len == wlen && memcmp(tab[h].w, lw, wlen) == 0) break;
                    h = (h + 1) & (CAP_SLOTS - 1);
                }
                if (tab[h].cnt == 0 && used < (CAP_SLOTS * 3U) / 4U) {
                    tab[h].len = (uint8_t)wlen;
                    memcpy(tab[h].w, lw, wlen + 1);
                    used++;
                }
                if (tab[h].len == wlen) {
                    tab[h].cnt++;
                    if (up_cnt > 0) tab[h].mod_cnt++;
                    if (j + 1 < n && in[j] == ' ' && g_auto_sp_byte[in[j + 1]]) {
                        tab[h].sp_cnt++;
                    }
                }
            }
        }
        i = j;
    }

    WordCand *list = (WordCand *)malloc((size_t)used * sizeof(WordCand));
    if (!list && used > 0) { fprintf(stderr, "OOM cand list\n"); exit(1); }
    uint32_t m = 0;
    for (uint32_t s = 0; s < CAP_SLOTS; s++) {
        if (tab[s].cnt >= 3) {
            WordCand c = tab[s];
            c.score1 = (int32_t)c.cnt * ((int32_t)c.len - 1) + (int32_t)c.sp_cnt - (int32_t)c.mod_cnt;
            c.score2 = (int32_t)c.cnt * ((int32_t)c.len - 2) + (int32_t)c.sp_cnt - (int32_t)c.mod_cnt;
            if (c.score1 > 12) list[m++] = c;
        }
    }
    free(tab);

    qsort(list, m, sizeof(WordCand), cmp_cand_s1);
    uint32_t idx = 0;
    while (idx < m && lex->v1_cnt < MAX_V1 && list[idx].score1 > 12) {
        int id = lex->v1_cnt++;
        memcpy(lex->v1_str[id], list[idx].w, MAX_WLEN + 1);
        idx++;
    }
    if (idx < m) {
        qsort(list + idx, m - idx, sizeof(WordCand), cmp_cand_s2);
        while (idx < m && lex->v2_cnt < MAX_V2 && list[idx].score2 > 22) {
            int id = lex->v2_cnt++;
            memcpy(lex->v2_str[id], list[idx].w, MAX_WLEN + 1);
            idx++;
        }
    }
    free(list);

    if (lex->v1_cnt > 1) qsort(lex->v1_str, (size_t)lex->v1_cnt, MAX_WLEN + 1, cmp_cstr_slot);
    if (lex->v2_cnt > 1) qsort(lex->v2_str, (size_t)lex->v2_cnt, MAX_WLEN + 1, cmp_cstr_slot);
    for (int k = 0; k < lex->v1_cnt; k++) lex->v1_len[k] = (uint8_t)strlen(lex->v1_str[k]);
    for (int k = 0; k < lex->v2_cnt; k++) lex->v2_len[k] = (uint8_t)strlen(lex->v2_str[k]);
    lex_rebuild_ht(lex);
}

static int code_5bit(AC *ac, uint32_t *dsm, int base, int val, int is_dec) {
    int node = 1;
    for (int b = 4; b >= 0; b--) {
        int bit = is_dec ? 0 : ((val >> b) & 1);
        bit = dict_sm_bit(ac, &dsm[base + node], bit, is_dec);
        node = (node << 1) | bit;
    }
    return node - 32;
}

/* Prefix-compressed adaptive lexicon coder (max base = 864, peak index 895 < 1024) */
static int code_lexicon(AC *ac, Lexicon *lex, int is_dec) {
    uint32_t dsm[1024];
    for (int i = 0; i < 1024; i++) dsm[i] = (1U << 20) | 524288U;

    for (int tier = 0; tier < 2; tier++) {
        int cnt = (tier == 0) ? lex->v1_cnt : lex->v2_cnt;
        int max_cnt = (tier == 0) ? MAX_V1 : MAX_V2;
        if (is_dec) {
            cnt = 0;
            for (int b = 13; b >= 0; b--) {
                cnt = (cnt << 1) | dict_sm_bit(ac, &dsm[960 + tier * 16 + b], 0, 1);
            }
            if (cnt < 0 || cnt > max_cnt) return -1;
            if (tier == 0) lex->v1_cnt = cnt;
            else           lex->v2_cnt = cnt;
        } else {
            for (int b = 13; b >= 0; b--) {
                dict_sm_bit(ac, &dsm[960 + tier * 16 + b], (cnt >> b) & 1, 0);
            }
        }

        char prev[MAX_WLEN + 1];
        int prev_len = 0;
        memset(prev, 0, sizeof(prev));

        for (int id = 0; id < cnt; id++) {
            char *w = (tier == 0) ? lex->v1_str[id] : lex->v2_str[id];
            uint8_t *wl = (tier == 0) ? &lex->v1_len[id] : &lex->v2_len[id];
            if (!is_dec) {
                int len = (int)(*wl);
                int pc = 0;
                while (pc < prev_len && pc < len && prev[pc] == w[pc]) pc++;
                code_5bit(ac, dsm, 0, pc, 0);
                for (int pos = pc; pos < len; pos++) {
                    code_5bit(ac, dsm, (pos + 1) * 32, (w[pos] - 'a') + 1, 0);
                }
                if (len < MAX_WLEN) code_5bit(ac, dsm, (len + 1) * 32, 0, 0);
                memcpy(prev, w, (size_t)len + 1);
                prev_len = len;
            } else {
                int pc = code_5bit(ac, dsm, 0, 0, 1);
                if (pc < 0 || pc > prev_len || pc > MAX_WLEN) return -1;
                if (pc > 0) memcpy(w, prev, (size_t)pc);
                int pos = pc;
                while (pos < MAX_WLEN) {
                    int sym = code_5bit(ac, dsm, (pos + 1) * 32, 0, 1);
                    if (sym == 0) break;
                    if (sym < 1 || sym > 26) return -1;
                    w[pos++] = (char)('a' + sym - 1);
                }
                if (pos < 2) return -1;
                w[pos] = '\0';
                *wl = (uint8_t)pos;
                memcpy(prev, w, (size_t)pos + 1);
                prev_len = pos;
            }
        }
    }
    if (is_dec) lex_rebuild_ht(lex);
    return 0;
}

/* ================= Bijective WRT + MediaWiki Macro Transform ================= */

typedef struct {
    uint8_t bytes[3];
    uint8_t nbytes;
    uint8_t raw_len;
    uint8_t auto_sp;
    uint8_t sets_ps;
} WrtTok;

static WrtTok scan_wrt_token(const uint8_t *in, size_t n, size_t i, const Lexicon *lex) {
    WrtTok t;
    /* 1. Greedy check on 26 fixed MediaWiki/XML boilerplate macros */
    for (int m = 0; m < 26; m++) {
        uint8_t ml = G_MACROS[m].len;
        if (i + ml <= n && in[i] == (uint8_t)G_MACROS[m].str[0] &&
            memcmp(in + i, G_MACROS[m].str, ml) == 0) {
            t.bytes[0] = G_MACROS[m].code;
            t.nbytes   = 1;
            t.raw_len  = ml;
            t.auto_sp  = G_MACROS[m].auto_sp;
            t.sets_ps  = 0;
            return t;
        }
    }

    /* 2. Atomic dictionary stem (guarded against splitting UTF-8 / alpha runs) */
    if (is_ascii_alpha(in[i]) && !(i > 0 && (is_ascii_alpha(in[i - 1]) || in[i - 1] >= 0x80U))) {
        size_t j = i;
        while (j < n && is_ascii_alpha(in[j])) j++;
        size_t wlen = j - i;
        if (wlen >= 2 && wlen <= MAX_WLEN && !(j < n && in[j] >= 0x80U)) {
            char lw[MAX_WLEN + 1];
            int up_cnt = 0;
            for (size_t k = 0; k < wlen; k++) {
                uint8_t c = in[i + k];
                if (c >= 'A' && c <= 'Z') { up_cnt++; lw[k] = (char)(c + 32); }
                else lw[k] = (char)c;
            }
            lw[wlen] = '\0';
            int cap_mode = -1;
            if (up_cnt == 0) cap_mode = 0;
            else if (up_cnt == 1 && in[i] >= 'A' && in[i] <= 'Z') cap_mode = 1;
            else if (up_cnt == (int)wlen) cap_mode = 2;

            if (cap_mode >= 0) {
                int v = lex_lookup(lex, lw, (int)wlen);
                if (v != -1) {
                    int tier = v >> 16, id = v & 0xFFFF, nb = 0;
                    if (cap_mode == 1) t.bytes[nb++] = ESC_CAP1;
                    else if (cap_mode == 2) t.bytes[nb++] = ESC_CAPALL;
                    if (tier == 1) {
                        t.bytes[nb++] = (uint8_t)(0x80U + id);
                    } else {
                        t.bytes[nb++] = (uint8_t)(0xE0U + (id >> 8));
                        t.bytes[nb++] = (uint8_t)(id & 0xFFU);
                    }
                    t.nbytes  = (uint8_t)nb;
                    t.raw_len = (uint8_t)wlen;
                    t.auto_sp = 1;
                    t.sets_ps = 1;
                    return t;
                }
            }
        }
    }

    /* 3. Direct printable ASCII or escaped literal */
    uint8_t c = in[i];
    if (g_direct_ascii[c]) {
        t.bytes[0] = c;
        t.nbytes   = 1;
        t.raw_len  = 1;
        t.auto_sp  = g_auto_sp_byte[c];
        t.sets_ps  = 0;
    } else {
        t.bytes[0] = ESC_LIT;
        t.bytes[1] = c;
        t.nbytes   = 2;
        t.raw_len  = 1;
        t.auto_sp  = 0;
        t.sets_ps  = 0;
    }
    return t;
}

static uint8_t *wrt_encode(const uint8_t *in, size_t n, const Lexicon *lex, size_t *out_len) {
    size_t cap = n * 2 + 64;
    uint8_t *out = (uint8_t *)malloc(cap);
    if (!out) { fprintf(stderr, "OOM wrt_encode\n"); exit(1); }
    size_t olen = 0, i = 0;
    int ps = 0;

    while (i < n) {
        if (ps && in[i] == ' ') {
            if (i + 1 < n) {
                WrtTok tn = scan_wrt_token(in, n, i + 1, lex);
                if (tn.auto_sp) {
                    i++;
                    for (int k = 0; k < tn.nbytes; k++) out[olen++] = tn.bytes[k];
                    ps = tn.sets_ps;
                    i += tn.raw_len;
                    continue;
                }
            }
            out[olen++] = ' ';
            ps = 0;
            i++;
            continue;
        }
        WrtTok t = scan_wrt_token(in, n, i, lex);
        if (ps && t.auto_sp) {
            out[olen++] = ESC_NOSP;
            ps = 0;
        }
        for (int k = 0; k < t.nbytes; k++) out[olen++] = t.bytes[k];
        ps = t.sets_ps;
        i += t.raw_len;
    }
    *out_len = olen;
    return out;
}

static int wrt_decode(const uint8_t *z, size_t zlen, const Lexicon *lex,
                      uint8_t *out, size_t raw_expected, size_t *raw_actual) {
    size_t opos = 0, i = 0;
    int ps = 0, cap = 0;

    while (i < zlen) {
        uint8_t b = z[i++];
        if (b == ESC_LIT) {
            if (i >= zlen || opos >= raw_expected) return -1;
            ps = 0; cap = 0;
            out[opos++] = z[i++];
        } else if (b == ESC_CAP1) {
            cap = 1;
        } else if (b == ESC_CAPALL) {
            cap = 2;
        } else if (b == ESC_NOSP) {
            ps = 0;
        } else if (b >= 0x80U) {
            const char *w;
            int wl;
            if (b < 0xE0U) {
                int id1 = (int)(b - 0x80U);
                if (id1 >= lex->v1_cnt) return -1;
                w  = lex->v1_str[id1];
                wl = lex->v1_len[id1];
            } else {
                if (i >= zlen) return -1;
                int id2 = ((int)(b - 0xE0U) << 8) | (int)z[i++];
                if (id2 >= lex->v2_cnt) return -1;
                w  = lex->v2_str[id2];
                wl = lex->v2_len[id2];
            }
            if (ps) {
                if (opos >= raw_expected) return -1;
                out[opos++] = ' ';
            }
            if (opos + (size_t)wl > raw_expected) return -1;
            for (int k = 0; k < wl; k++) {
                char ch = w[k];
                if (cap == 2 || (cap == 1 && k == 0)) ch = (char)(ch - 32);
                out[opos++] = (uint8_t)ch;
            }
            cap = 0;
            ps  = 1;
        } else if (g_macro_by_code[b] >= 0) {
            const MacroDef *m = &G_MACROS[(int)g_macro_by_code[b]];
            if (ps && m->auto_sp) {
                if (opos >= raw_expected) return -1;
                out[opos++] = ' ';
            }
            ps = 0; cap = 0;
            if (opos + m->len > raw_expected) return -1;
            memcpy(out + opos, m->str, m->len);
            opos += m->len;
        } else {
            if (ps && g_auto_sp_byte[b]) {
                if (opos >= raw_expected) return -1;
                out[opos++] = ' ';
            }
            ps = 0; cap = 0;
            if (opos >= raw_expected) return -1;
            out[opos++] = b;
        }
    }
    *raw_actual = opos;
    return (opos == raw_expected) ? 0 : -1;
}

/* === END OF PART 1 — append Part 2 directly below === */
