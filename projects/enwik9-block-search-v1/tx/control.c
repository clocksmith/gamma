/* Host-side synthetic control. Frame lengths and the end marker are charged. */
#include <stdio.h>
#include <string.h>
#include "candidates/runs.h"

enum { CAP = GAMMA_BLOCK_BYTES + 1 };
static uint8_t a[CAP], b[CAP];

#ifdef CONTROL_ENCODE
static uint8_t check[CAP];
static _Alignas(64) uint8_t scratch[GAMMA_BLOCK_BYTES];

static int put_length(size_t n) {
    for (unsigned i = 0; i < 4; ++i)
        if (putchar((int)((n >> (i * 8)) & 255)) == EOF) return 1;
    return 0;
}

int main(void) {
    const gamma_tx_full_desc_t tx = RUNS_ENC;
    size_t tail = 0, blocks = 0, fallback = 0;
    for (;;) {
        size_t got = tail + fread(a + tail, 1, GAMMA_BLOCK_BYTES - tail, stdin);
        if (ferror(stdin)) return 1;
        if (!got) break;
        size_t size = gamma_block_size(a, got);
        const uint8_t *out;
        size_t len;
        if (gamma_tx_chain_encode_block(&tx, 1, a, b, check, CAP, size, scratch,
            sizeof scratch, &out, &len, &fallback) != GAMMA_TX_OK) return 1;
        if (put_length(len) || fwrite(out, 1, len, stdout) != len) return 1;
        /* This one-stage control writes only to b. Retain the unconsumed tail. */
        tail = got - size;
        memmove(a, a + size, tail);
        ++blocks;
    }
    fprintf(stderr, "{\"blocks\":%zu,\"fallback_blocks\":%zu}\n", blocks, fallback);
    return put_length(0) || fflush(stdout);
}
#else
int main(void) {
    const gamma_tx_dec_desc_t tx = RUNS_DEC;
    uint8_t header[4];
    while (fread(header, 1, 4, stdin) == 4) {
        size_t n = gamma_rd_u32_le(header);
        if (!n) return getchar() != EOF || ferror(stdin) || fflush(stdout);
        if (n > CAP || fread(a, 1, n, stdin) != n) return 1;
        const uint8_t *out;
        size_t len;
        if (gamma_tx_chain_decode_block(&tx, 1, a, b, CAP, n, NULL, 0, &out, &len)
            != GAMMA_TX_OK || !len || len > GAMMA_BLOCK_BYTES) return 1;
        if (fwrite(out, 1, len, stdout) != len) return 1;
    }
    return 1;
}
#endif
