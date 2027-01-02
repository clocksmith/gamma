#ifndef GAMMA_RUNS_H
#define GAMMA_RUNS_H
#include "gamma_tx_enc.h"

gamma_tx_status_t runs_encode(const gamma_ro_span_t *, gamma_rw_span_t *,
    gamma_rw_span_t *, uint8_t *, uint8_t *, void *, size_t);
gamma_tx_status_t runs_decode(const gamma_ro_span_t *, const gamma_ro_span_t *,
    uint8_t, uint8_t, uint8_t *, size_t, void *, size_t, size_t *);

#define RUNS_DEC {1, 1, 0, runs_decode}
#define RUNS_ENC {RUNS_DEC, GAMMA_BLOCK_BYTES, runs_encode}
#endif
