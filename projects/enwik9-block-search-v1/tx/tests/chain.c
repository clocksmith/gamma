#include <assert.h>
#include <string.h>
#include "../candidates/runs.h"

enum { CAP = 8200 };
static uint8_t a[CAP], b[CAP], verify[CAP], raw[CAP];
static _Alignas(64) uint8_t scratch[GAMMA_BLOCK_BYTES];
static gamma_tx_full_desc_t runs = RUNS_ENC;
static const uint8_t *out;
static size_t len, fallback;

static gamma_tx_status_t short_write(const gamma_ro_span_t *main, const gamma_ro_span_t *side,
    uint8_t n, uint8_t mode, uint8_t *dst, size_t expected, void *work,
    size_t cap, size_t *written) {
    gamma_tx_status_t st = runs_decode(main, side, n, mode, dst, expected, work, cap, written);
    if (st == GAMMA_TX_OK && *written) --*written;
    return st;
}

static gamma_tx_status_t decode(size_t size) {
    return gamma_tx_chain_decode_block(&runs.dec, 1, a, b, CAP, size,
                                       NULL, 0, &out, &len);
}

static void roundtrip(size_t size, size_t depth) {
    gamma_tx_full_desc_t enc[] = {runs, runs, runs};
    gamma_tx_dec_desc_t dec[] = {runs.dec, runs.dec, runs.dec};
    memcpy(a, raw, size);
    fallback = 0;
    assert(gamma_tx_chain_encode_block(enc, depth, a, b, verify, CAP, size, scratch,
            sizeof scratch, &out, &len, &fallback) == GAMMA_TX_OK);
    if (out != a) memcpy(a, out, len);
    assert(gamma_tx_chain_decode_block(dec, depth, a, b, CAP, len, NULL, 0,
                                      &out, &len) == GAMMA_TX_OK);
    assert(len == size && !memcmp(raw, out, len));
}

int main(void) {
    memset(raw, 'A', 4096);
    roundtrip(4096, 1);
    assert(!fallback && out == b);
    roundtrip(4096, 3);
    assert(fallback && fallback < 3);
    /* Two active frames with a zero-copy passthrough between them. */
    const uint8_t nested[] = {2,12,0,0,0, 12,0,0,0,
        1,1,1,1,1,1,1,1,1,1,1,1, 1,2,4,0,0,0,1,0,0,0,4,'x'};
    gamma_tx_dec_desc_t stack[] = {runs.dec, runs.dec, runs.dec};
    memcpy(a, nested, sizeof nested);
    assert(gamma_tx_chain_decode_block(stack, 3, a, b, CAP, sizeof nested,
            NULL, 0, &out, &len) == GAMMA_TX_OK);
    assert(out == a && len == 4 && !memcmp(out, "xxxx", 4));
    runs.dec.decode = short_write;
    roundtrip(4096, 1);
    assert(fallback == 1 && out == a + 1);
    runs.dec.decode = runs_decode;
    for (size_t i = 0; i < sizeof raw; ++i) raw[i] = (uint8_t)i;
    roundtrip(4096, 3);
    assert(fallback == 3 && out == a + 3);
    roundtrip(0, 1);
    roundtrip(8197, 3);

    assert(gamma_tx_chain_encode_block(&runs, 1, a, b, verify, CAP, CAP, scratch,
           sizeof scratch, &out, &len, &fallback) == GAMMA_TX_ERR_OVERFLOW);
    assert(gamma_tx_chain_encode_block(&runs, 1, a, b, verify, CAP, 1, scratch+1,
           sizeof scratch-1, &out, &len, &fallback) == GAMMA_TX_ERR_SCRATCH);
    const uint8_t frame[] = {2, 5,0,0,0, 1,0,0,0, 5,'x'};
    memcpy(a, frame, sizeof frame);
    assert(decode(sizeof frame) == GAMMA_TX_OK && len == 5);
    for (size_t n = 0; n < sizeof frame; ++n) assert(decode(n) != GAMMA_TX_OK);
    a[0] = 3;
    assert(decode(1) == GAMMA_TX_ERR_CORRUPT);
    a[0] = 10;
    assert(decode(1) == GAMMA_TX_ERR_CORRUPT);
    a[0] = 2;
    a[8] = 255;
    assert(decode(sizeof frame) == GAMMA_TX_ERR_TRUNCATED);
    a[4] = 255;
    assert(decode(sizeof frame) == GAMMA_TX_ERR_OVERFLOW);
    assert(decode(CAP+1) == GAMMA_TX_ERR_OVERFLOW);

    size_t end = sizeof scratch;
    assert(gamma_block_size(scratch, 123) == 123);
    memset(scratch, 0, end);
    assert(gamma_block_size(scratch, end) == end);
    scratch[end-200] = '\n';
    assert(gamma_block_size(scratch, end) == end-199);
    memcpy(scratch+end-10, "</page>", 7);
    assert(gamma_block_size(scratch, end) == end-3);
}
