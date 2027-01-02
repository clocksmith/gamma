/* SPDX-License-Identifier: MIT
 * The one seam between B_0 and the residual trace.
 *
 * A release build compiles both hooks to nothing, so the coder carries no
 * trace code and no table lookup. -DGAMMA_TRACE_RESIDUAL makes them record
 * the cost of every bit. The coded bytes are the same in both builds: the
 * hooks only read the model.
 */
#ifndef GAMMA_B0_TRACE_H
#define GAMMA_B0_TRACE_H

#include "gamma_b0.h"

/* What one byte cost. Reset to zero before its first bit. */
typedef struct gamma_b0_trace_byte {
    uint32_t loss_q8_8;               /* -log2 P(byte) in Q8.8 bits */
    uint32_t err_mask;                /* bit k set: P(true bit k) was below one half */
    uint64_t pull[GAMMA_B0_INPUTS];   /* sum over the bits of |weight * stretch| */
} gamma_b0_trace_byte;

#ifdef GAMMA_TRACE_RESIDUAL
#include "gamma_tables.h"

/* Appends one record. Defined in src/gamma_trace.c; `ledger` is not NULL. */
void gamma_trace_ledger_commit(struct gamma_trace_ledger *ledger,
                               const gamma_b0_trace_byte *byte, uint32_t raw_byte);

/* Call after gamma_b0_predict and before gamma_b0_update, with the true bit.
 * `bit_index` is 7 for the first bit of a byte down to 0; `p1` is 1..4095. */
static inline void gamma_b0_trace_bit(gamma_b0_trace_byte *byte, const gamma_b0_model *model,
                                      uint32_t bit_index, uint32_t bit, uint32_t p1) {
    const uint32_t q = bit != 0u ? p1 : GAMMA_PROB_ONE - p1;
    byte->loss_q8_8 += gamma_neg_log2_q8_8[q];
    if (q < GAMMA_PROB_ONE / 2u) {
        byte->err_mask |= 1u << bit_index;
    }
    for (uint32_t i = 0u; i < GAMMA_B0_INPUTS; ++i) {
        const int64_t term = model->term[i];
        byte->pull[i] += (uint64_t)(term < 0 ? -term : term);
    }
}

static inline void gamma_b0_trace_byte_end(struct gamma_trace_ledger *ledger,
                                           const gamma_b0_trace_byte *byte, uint32_t raw_byte) {
    if (ledger != NULL) {
        gamma_trace_ledger_commit(ledger, byte, raw_byte);
    }
}
#else
static inline void gamma_b0_trace_bit(gamma_b0_trace_byte *byte, const gamma_b0_model *model,
                                      uint32_t bit_index, uint32_t bit, uint32_t p1) {
    (void)byte;
    (void)model;
    (void)bit_index;
    (void)bit;
    (void)p1;
}

static inline void gamma_b0_trace_byte_end(struct gamma_trace_ledger *ledger,
                                           const gamma_b0_trace_byte *byte, uint32_t raw_byte) {
    (void)ledger;
    (void)byte;
    (void)raw_byte;
}
#endif

#endif /* GAMMA_B0_TRACE_H */
