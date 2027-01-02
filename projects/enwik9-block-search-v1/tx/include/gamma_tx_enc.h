#ifndef GAMMA_TX_ENC_H
#define GAMMA_TX_ENC_H
#include "gamma_tx_abi.h"

typedef struct { uint8_t *data; size_t cap, len; } gamma_rw_span_t;
/* Fill the provided main span. Return side spans inside encoder scratch. */
typedef gamma_tx_status_t (*gamma_tx_encode_fn)(
    const gamma_ro_span_t *raw, gamma_rw_span_t *main_out,
    gamma_rw_span_t *side_out, uint8_t *count, uint8_t *mode,
    void *scratch, size_t scratch_cap);

typedef struct {
    gamma_tx_dec_desc_t dec;
    uint32_t enc_scratch_bytes;
    gamma_tx_encode_fn encode;
} gamma_tx_full_desc_t;

size_t gamma_block_size(const uint8_t *data, size_t available);
/* Three disjoint cap-byte buffers. Scratch can be reused for self-check.
   Reserve one extra byte per stage for the all-passthrough case. */
gamma_tx_status_t gamma_tx_chain_encode_block(
    const gamma_tx_full_desc_t *stack, size_t count, uint8_t *a, uint8_t *b,
    uint8_t *check, size_t cap, size_t len, void *scratch, size_t scratch_cap,
    const uint8_t **result, size_t *result_len, size_t *fallback_blocks);
#endif
