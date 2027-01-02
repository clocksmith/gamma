#ifndef GAMMA_TRACE_H
#define GAMMA_TRACE_H
#include <stddef.h>
#include <stdint.h>

#define GAMMA_TRACE_VERSION 1u
#define GAMMA_LOSS_HIGH_Q8_8 768u
#define GAMMA_LOSS_BASE_Q8_8 102u
#define GAMMA_SPAN_GAP_BRIDGE_MAX 2u
#define GAMMA_TRACE_FLAG_HAS_SPANS 2u

/* Layout reference only. The host serializes integers explicitly as LE. */
typedef struct {
    uint8_t magic[8];
    uint16_t version, record_bytes, prob_bits, flags;
    uint64_t slice_offset, slice_len, span_table_offset;
    uint32_t span_count, baseline_q8_8;
    uint8_t b0_build_id[16], raw_sha256[32];
} gamma_trace_hdr_t;
typedef struct {
    uint16_t loss_q8_8;
    uint8_t err_mask, ctx_tag;
} gamma_trace_rec_t;
typedef struct {
    uint32_t rel_offset;
    uint16_t byte_len;
    uint8_t dom_ctx_tag, or_err_mask;
    uint32_t sum_loss_q8_8, excess_loss_q8_8;
} gamma_loss_span_t;
typedef struct {
    uint64_t sum_loss_q8_8, actual_ac_bytes, high_loss_bytes;
    uint8_t end_magic[8];
} gamma_trace_ftr_t;
_Static_assert(sizeof(gamma_trace_hdr_t) == 96, "header");
_Static_assert(sizeof(gamma_trace_rec_t) == 4, "record");
_Static_assert(sizeof(gamma_loss_span_t) == 16, "span");
_Static_assert(sizeof(gamma_trace_ftr_t) == 32, "footer");

typedef struct { uint16_t loss_q8_8; uint8_t err_mask; } gamma_byte_acc_t;
#ifdef GAMMA_TRACE_RESIDUAL
extern const uint16_t GAMMA_NEG_LOG2_Q8_8[4096];

/* Call before the predictor updates, on the actual prefix. Ties follow truth. */
static inline void gamma_trace_acc_bit(gamma_byte_acc_t *a, unsigned k,
                                       unsigned bit, uint32_t p1) {
    if (k > 7 || bit > 1) { a->loss_q8_8 = UINT16_MAX; return; }
    if (a->loss_q8_8 == UINT16_MAX) return;
    if (p1 < 1) p1 = 1;
    if (p1 > 4095) p1 = 4095;
    uint32_t q = bit ? p1 : 4096 - p1;
    a->loss_q8_8 += GAMMA_NEG_LOG2_Q8_8[q];
    if (q < 2048) a->err_mask |= (uint8_t)(1u << k);
}

/* The host supplies a sink. A nonzero return aborts trace collection. */
int gamma_trace_write(const uint8_t record[4]);
static inline int gamma_trace_commit_byte(gamma_byte_acc_t a, unsigned model, unsigned regime) {
    if (a.loss_q8_8 == UINT16_MAX || model > 15 || regime > 15) return -1;
    const uint8_t r[4] = {(uint8_t)a.loss_q8_8, (uint8_t)(a.loss_q8_8 >> 8),
                          a.err_mask, (uint8_t)((model << 4) | regime)};
    return gamma_trace_write(r);
}
#else
/* sizeof marks locals used without evaluating diagnostic expressions. */
#define gamma_trace_acc_bit(a,k,b,p) ((void)sizeof(a))
#define gamma_trace_commit_byte(a,m,r) ((void)sizeof(a), 0)
#endif
#endif
