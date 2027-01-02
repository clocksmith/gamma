#include "gamma_tx_enc.h"

size_t gamma_block_size(const uint8_t *data, size_t available) {
    if (available < GAMMA_BLOCK_BYTES) return available;
    const char end[] = "</page>";
    for (size_t i = GAMMA_BLOCK_BYTES; i > GAMMA_BLOCK_BYTES - GAMMA_SNAP_BYTES; --i) {
        if (data[i-1] == '\n') return i;
        size_t j = 0;
        while (j < sizeof end - 1 && data[i - (sizeof end - 1) + j] == end[j]) ++j;
        if (j == sizeof end - 1) return i;
    }
    return GAMMA_BLOCK_BYTES;
}

static void put32(uint8_t *p, size_t v) {
    for (size_t i = 0; i < 4; ++i) p[i] = (uint8_t)(v >> (8*i));
}

static gamma_tx_status_t stage(const gamma_tx_full_desc_t *tx, uint8_t *src,
    size_t len, uint8_t *dst, uint8_t *check, size_t cap, void *scratch,
    size_t scratch_cap, size_t *out) {
    if (!tx->encode || !tx->dec.decode) return GAMMA_TX_ERR_CORRUPT;
    if ((tx->enc_scratch_bytes || tx->dec.dec_scratch_bytes) &&
        (!scratch || ((uintptr_t)scratch & 63u) || tx->enc_scratch_bytes > scratch_cap ||
         tx->dec.dec_scratch_bytes > scratch_cap)) return GAMMA_TX_ERR_SCRATCH;
    gamma_ro_span_t input = {src, len};
    gamma_rw_span_t main = {check, len, 0}, side[GAMMA_MAX_SIDE_STREAMS] = {0};
    uint8_t n = 0, mode = 0;
    gamma_tx_status_t st = tx->encode(&input, &main, side, &n, &mode,
                                       scratch, tx->enc_scratch_bytes);
    if (st != GAMMA_TX_OK) return st;
    if (n > GAMMA_MAX_SIDE_STREAMS || mode > 15 || main.data != check ||
        main.len > len) return GAMMA_TX_ERR_CORRUPT;
    size_t pos = 5u + 4u * n;
    if (pos > len) return GAMMA_TX_PASSTHROUGH;
    dst[0] = (uint8_t)((mode << 4) | (n << 1));
    put32(dst+1, len);
    for (size_t s = 0; s < n; ++s) {
        size_t bytes = side[s].len;
        uintptr_t off = (uintptr_t)side[s].data - (uintptr_t)scratch;
        if (bytes > side[s].cap || (bytes && (off >= tx->enc_scratch_bytes ||
            bytes > tx->enc_scratch_bytes - off))) return GAMMA_TX_ERR_CORRUPT;
        if (bytes > len - pos) return GAMMA_TX_PASSTHROUGH;
        put32(dst + 5 + 4*s, bytes);
        gamma_copy_bytes(dst + pos, side[s].data, bytes);
        pos += bytes;
    }
    if (main.len > len - pos) return GAMMA_TX_PASSTHROUGH;
    gamma_copy_bytes(dst + pos, check, main.len);
    *out = pos + main.len;
    const uint8_t *decoded;
    size_t written;
    st = gamma_tx_chain_decode_block(&tx->dec, 1, dst, check, cap, *out,
                                    scratch, scratch_cap, &decoded, &written);
    if (st != GAMMA_TX_OK || written != len) return GAMMA_TX_PASSTHROUGH;
    for (size_t i = 0; i < len; ++i)
        if (decoded[i] != src[i]) return GAMMA_TX_PASSTHROUGH;
    return GAMMA_TX_OK;
}

gamma_tx_status_t gamma_tx_chain_encode_block(
    const gamma_tx_full_desc_t *stack, size_t count, uint8_t *a, uint8_t *b,
    uint8_t *check, size_t cap, size_t len, void *scratch, size_t scratch_cap,
    const uint8_t **result, size_t *result_len, size_t *fallback_blocks) {
    if ((count && !stack) || !a || !b || !check || a == b || a == check ||
        b == check || !result || !result_len || !fallback_blocks)
        return GAMMA_TX_ERR_CORRUPT;
    if (len > cap || count > cap - len || len + count > UINT32_MAX)
        return GAMMA_TX_ERR_OVERFLOW;
    for (size_t i = 0; i < count; ++i) {
        size_t next = 0;
        gamma_tx_status_t st = stage(&stack[i], a, len, b, check, cap,
                                     scratch, scratch_cap, &next);
        if (st == GAMMA_TX_PASSTHROUGH) {
            b[0] = GAMMA_SBLK_PASSTHROUGH;
            gamma_copy_bytes(b+1, a, len);
            next = len + 1;
            ++*fallback_blocks;
        } else if (st != GAMMA_TX_OK) return st;
        uint8_t *tmp = a;
        a = b;
        b = tmp;
        len = next;
    }
    *result = a;
    *result_len = len;
    return GAMMA_TX_OK;
}
