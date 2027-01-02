#include "gamma_tx_abi.h"

/* Synthetic control. Each main byte has one nonzero run length. */
gamma_tx_status_t runs_decode(const gamma_ro_span_t *main, const gamma_ro_span_t *side,
    uint8_t n, uint8_t mode, uint8_t *out, size_t expected, void *scratch,
    size_t scratch_cap, size_t *written) {
    (void)scratch;
    (void)scratch_cap;
    if (mode || n != 1 || side[0].len != main->len) return GAMMA_TX_ERR_CORRUPT;
    size_t pos = 0;
    for (size_t i = 0; i < main->len; ++i) {
        unsigned count = side[0].data[i];
        if (!count || count > expected - pos) return GAMMA_TX_ERR_CORRUPT;
        while (count--) out[pos++] = main->data[i];
    }
    *written = pos;
    return pos == expected ? GAMMA_TX_OK : GAMMA_TX_ERR_TRUNCATED;
}
