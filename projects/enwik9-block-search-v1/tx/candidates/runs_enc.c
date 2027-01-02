#include "gamma_tx_enc.h"

gamma_tx_status_t runs_encode(const gamma_ro_span_t *raw, gamma_rw_span_t *main,
    gamma_rw_span_t *side, uint8_t *n, uint8_t *mode, void *scratch, size_t cap) {
    *n = 1;
    *mode = 0;
    side[0].data = scratch;
    side[0].cap = cap;
    size_t runs = 0;
    for (size_t i = 0; i < raw->len;) {
        if (runs >= cap || runs >= main->cap) return GAMMA_TX_PASSTHROUGH;
        uint8_t value = raw->data[i++];
        unsigned count = 1;
        while (i < raw->len && raw->data[i] == value && count < 255) {
            ++count;
            ++i;
        }
        main->data[runs] = value;
        side[0].data[runs++] = (uint8_t)count;
    }
    side[0].len = main->len = runs;
    return GAMMA_TX_OK;
}
