/* SPDX-License-Identifier: MIT
 * Constant integer tables shared by the B_0 predictor and the residual trace.
 * No floating point: the tables are generated offline by tools/gen_tables.c.
 */
#ifndef GAMMA_TABLES_H
#define GAMMA_TABLES_H

#include <stdint.h>

#define GAMMA_PROB_BITS 12u
#define GAMMA_PROB_ONE 4096u          /* probabilities are 1..4095 of 4096 */
#define GAMMA_STRETCH_LIMIT 3072      /* |256 * log2(odds)| at 1/4096 */
#define GAMMA_SQUASH_COUNT 6145u      /* 2 * GAMMA_STRETCH_LIMIT + 1 */
#define GAMMA_RATE_COUNT 256u

/* Cost in Q8.8 bits (256 = one bit) of an event of probability q / 4096.
 * Entry 0 is 3328 (13 bits), a sentinel that no coded bit can reach. */
extern const uint16_t gamma_neg_log2_q8_8[GAMMA_PROB_ONE];
/* Probability in 1..4095 for a log2-odds value d, at index d + GAMMA_STRETCH_LIMIT. */
extern const uint16_t gamma_squash_q12[GAMMA_SQUASH_COUNT];
/* round(65536 / (n + 1.5)): adaptation step of a counter after n observations. */
extern const uint16_t gamma_rate_q16[GAMMA_RATE_COUNT];

/* 256 * log2(p / (4096 - p)) for p1 in 1..4095; the result is in
 * -GAMMA_STRETCH_LIMIT..GAMMA_STRETCH_LIMIT. Other inputs are a caller error. */
static inline int32_t gamma_stretch(uint32_t p1) {
    const int32_t cost_of_one = (int32_t)gamma_neg_log2_q8_8[p1];
    const int32_t cost_of_zero = (int32_t)gamma_neg_log2_q8_8[GAMMA_PROB_ONE - p1];
    return cost_of_zero - cost_of_one;
}

/* Inverse of gamma_stretch. Any d is accepted and clamped to the table. */
static inline uint32_t gamma_squash(int32_t d) {
    int32_t clamped = d;
    if (clamped > GAMMA_STRETCH_LIMIT) {
        clamped = GAMMA_STRETCH_LIMIT;
    }
    if (clamped < -GAMMA_STRETCH_LIMIT) {
        clamped = -GAMMA_STRETCH_LIMIT;
    }
    return gamma_squash_q12[(uint32_t)(clamped + GAMMA_STRETCH_LIMIT)];
}

#endif /* GAMMA_TABLES_H */
