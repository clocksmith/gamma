#ifndef GAMMA_TX_ABI_H
#define GAMMA_TX_ABI_H
#include <stddef.h>
#include <stdint.h>

#define GAMMA_TX_ABI_VERSION 1u
#define GAMMA_MAX_SIDE_STREAMS 4u
#define GAMMA_SBLK_PASSTHROUGH 1u
#define GAMMA_BLOCK_BYTES (8u << 20)
#define GAMMA_SNAP_BYTES (256u << 10)

typedef enum {
    GAMMA_TX_OK, GAMMA_TX_PASSTHROUGH, GAMMA_TX_ERR_TRUNCATED,
    GAMMA_TX_ERR_CORRUPT, GAMMA_TX_ERR_OVERFLOW, GAMMA_TX_ERR_SCRATCH
} gamma_tx_status_t;

typedef struct { const uint8_t *data; size_t len; } gamma_ro_span_t;

static inline uint32_t gamma_rd_u32_le(const uint8_t *p) {
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 |
           (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static inline void gamma_copy_bytes(uint8_t *dst, const uint8_t *src, size_t n) {
    for (size_t i = 0; i < n; ++i) dst[i] = src[i];
}

/* Consume all spans. Success requires reporting exactly expected bytes. */
typedef gamma_tx_status_t (*gamma_tx_decode_fn)(
    const gamma_ro_span_t *main_in, const gamma_ro_span_t *side_in,
    uint8_t side_count, uint8_t mode, uint8_t *out, size_t expected,
    void *scratch, size_t scratch_cap, size_t *written);

typedef struct {
    uint16_t tx_id, domain_id;
    uint32_t dec_scratch_bytes;
    gamma_tx_decode_fn decode;
} gamma_tx_dec_desc_t;

/* Distinct arenas of cap bytes each. Scratch, if needed, is 64-byte aligned
   and disjoint. The result borrows an arena and may start inside it. */
gamma_tx_status_t gamma_tx_chain_decode_block(
    const gamma_tx_dec_desc_t *stack, size_t count, uint8_t *a, uint8_t *b,
    size_t cap, size_t len, void *scratch, size_t scratch_cap,
    const uint8_t **result, size_t *result_len);
#endif
