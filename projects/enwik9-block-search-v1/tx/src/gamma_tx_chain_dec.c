#include "gamma_tx_abi.h"

gamma_tx_status_t gamma_tx_chain_decode_block(
    const gamma_tx_dec_desc_t *stack, size_t count, uint8_t *a, uint8_t *b,
    size_t cap, size_t len, void *scratch, size_t scratch_cap,
    const uint8_t **result, size_t *result_len) {
    if ((count && !stack) || !a || !b || a == b || !result || !result_len)
        return GAMMA_TX_ERR_CORRUPT;
    if (len > cap) return GAMMA_TX_ERR_OVERFLOW;
    const uint8_t *src = a;
    uint8_t *dst = b;
    while (count) {
        const gamma_tx_dec_desc_t *tx = &stack[--count];
        if (!len) return GAMMA_TX_ERR_TRUNCATED;
        const uint8_t ctrl = *src++;
        --len;
        if (ctrl == GAMMA_SBLK_PASSTHROUGH) continue;
        const uint8_t n = (ctrl >> 1) & 7u;
        if ((ctrl & 1u) || n > GAMMA_MAX_SIDE_STREAMS || !tx->decode)
            return GAMMA_TX_ERR_CORRUPT;
        const size_t header = 4u + 4u * n;
        if (len < header) return GAMMA_TX_ERR_TRUNCATED;
        const size_t expected = gamma_rd_u32_le(src);
        if (expected > cap) return GAMMA_TX_ERR_OVERFLOW;
        if (tx->dec_scratch_bytes && (!scratch || ((uintptr_t)scratch & 63u) ||
                                      tx->dec_scratch_bytes > scratch_cap))
            return GAMMA_TX_ERR_SCRATCH;
        gamma_ro_span_t side[GAMMA_MAX_SIDE_STREAMS];
        size_t pos = header;
        for (size_t i = 0; i < n; ++i) {
            size_t bytes = gamma_rd_u32_le(src + 4 + 4*i);
            if (bytes > len - pos) return GAMMA_TX_ERR_TRUNCATED;
            side[i].data = src + pos;
            side[i].len = bytes;
            pos += bytes;
        }
        gamma_ro_span_t main = {src + pos, len - pos};
        size_t written = SIZE_MAX;
        gamma_tx_status_t status = tx->decode(&main, side, n, ctrl >> 4,
            dst, expected, scratch, tx->dec_scratch_bytes, &written);
        if (status == GAMMA_TX_PASSTHROUGH) return GAMMA_TX_ERR_CORRUPT;
        if (status != GAMMA_TX_OK) return status;
        if (written != expected) return GAMMA_TX_ERR_CORRUPT;
        src = dst;
        dst = dst == b ? a : b;
        len = expected;
    }
    *result = src;
    *result_len = len;
    return GAMMA_TX_OK;
}
