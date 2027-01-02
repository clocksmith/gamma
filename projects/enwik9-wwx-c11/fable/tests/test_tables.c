/* SPDX-License-Identifier: MIT
 * The generated tables: anchor values, order, symmetry and the inverse pair.
 */
#include "gamma_tables.h"
#include "test_support.h"

int main(void) {
    /* -log2(q / 4096) in Q8.8 is exact at powers of two. */
    assert(gamma_neg_log2_q8_8[0] == 3328u);
    for (uint32_t power = 0u; power <= GAMMA_PROB_BITS - 1u; ++power) {
        assert(gamma_neg_log2_q8_8[1u << power] == 256u * (GAMMA_PROB_BITS - power));
    }
    assert(gamma_neg_log2_q8_8[GAMMA_PROB_ONE - 1u] == 0u);
    for (uint32_t q = 1u; q < GAMMA_PROB_ONE; ++q) {
        assert(gamma_neg_log2_q8_8[q] <= gamma_neg_log2_q8_8[q - 1u]);
    }

    /* stretch is odd around one half and rises with the probability. */
    assert(gamma_stretch(GAMMA_PROB_ONE / 2u) == 0);
    for (uint32_t p = 1u; p < GAMMA_PROB_ONE; ++p) {
        assert(gamma_stretch(p) == -gamma_stretch(GAMMA_PROB_ONE - p));
        assert(p == 1u || gamma_stretch(p) >= gamma_stretch(p - 1u));
        assert(gamma_stretch(p) >= -GAMMA_STRETCH_LIMIT && gamma_stretch(p) <= GAMMA_STRETCH_LIMIT);
    }

    /* squash inverts it to within three steps, stays inside 1..4095, mirrors
     * around one half and never falls. */
    assert(gamma_squash(0) == GAMMA_PROB_ONE / 2u);
    uint32_t worst = 0u;
    for (uint32_t p = 1u; p < GAMMA_PROB_ONE; ++p) {
        const uint32_t back = gamma_squash(gamma_stretch(p));
        const uint32_t miss = back > p ? back - p : p - back;
        worst = miss > worst ? miss : worst;
    }
    assert(worst <= 3u);
    for (int32_t d = -GAMMA_STRETCH_LIMIT; d <= GAMMA_STRETCH_LIMIT; ++d) {
        const uint32_t p = gamma_squash(d);
        assert(p >= 1u && p <= GAMMA_PROB_ONE - 1u);
        assert(p + gamma_squash(-d) == GAMMA_PROB_ONE);
        assert(d == -GAMMA_STRETCH_LIMIT || p >= gamma_squash(d - 1));
    }
    assert(gamma_squash(GAMMA_STRETCH_LIMIT + 1000) == gamma_squash(GAMMA_STRETCH_LIMIT));
    assert(gamma_squash(-GAMMA_STRETCH_LIMIT - 1000) == gamma_squash(-GAMMA_STRETCH_LIMIT));

    /* rate[n] is 1 / (n + 1.5) in Q16, rounded to nearest. */
    for (uint32_t n = 0u; n < GAMMA_RATE_COUNT; ++n) {
        assert(gamma_rate_q16[n] == (131072u + n + 1u) / (2u * n + 3u));
    }
    printf("tables: anchors, order, symmetry and inverse within %u PASS\n", (unsigned)worst);
    return 0;
}
