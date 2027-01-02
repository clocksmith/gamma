/* Test-only binary range coder. Not an enwik9 baseline. */
#include <stdio.h>
#include "gamma_trace.h"

#ifdef GAMMA_TRACE_RESIDUAL
int gamma_trace_write(const uint8_t record[4]) {
    return fwrite(record, 1, 4, stderr) == 4 ? 0 : -1;
}
#endif

int main(void) {
    uint32_t lo = 0, hi = UINT32_MAX;
    int ch;
    while ((ch = getchar()) != EOF) {
        gamma_byte_acc_t acc = {0, 0};
        for (unsigned k = 8; k--;) {
            unsigned bit = (ch >> k) & 1;
            /* A 16-bit predictor strongly favoring zeros; clamp after reduction. */
            unsigned p = (k == 0 ? 15u : 16u) >> 4;
            gamma_trace_acc_bit(&acc, k, bit, p);
            if (p == 0) p = 1;
            uint32_t mid = lo + (uint32_t)(((uint64_t)(hi - lo) * p) >> 12);
            if (bit) hi = mid;
            else lo = mid + 1;
            while ((lo >> 24) == (hi >> 24)) {
                if (putchar(hi >> 24) == EOF) return 1;
                lo <<= 8;
                hi = (hi << 8) | 255u;
            }
        }
        if (gamma_trace_commit_byte(acc, 2, 7)) return 1;
    }
    for (unsigned i = 4; i--;) if (putchar((hi >> (8*i)) & 255) == EOF) return 1;
    return ferror(stdin) || fflush(stdout) || fflush(stderr);
}
