/* SPDX-License-Identifier: MIT
 * gen_corpus BYTES SEED OUT: writes the generated pages the tests use, so a
 * command-line run has an input that is not a corpus from disk. OUT must not
 * exist.
 */
#include "test_support.h"

int main(int argc, char **argv) {
    if (argc != 4) {
        fprintf(stderr, "usage: gen_corpus BYTES SEED OUT\n");
        return 2;
    }
    const unsigned long cap = strtoul(argv[1], NULL, 10);
    const unsigned long seed = strtoul(argv[2], NULL, 10);
    if (cap < 4096u || cap > (1ul << 30) || seed > UINT32_MAX) {
        fprintf(stderr, "BYTES is 4096 to 1073741824 and SEED fits 32 bits\n");
        return 2;
    }
    uint8_t *data = malloc(cap);
    FILE *out = data != NULL ? fopen(argv[3], "wbx") : NULL;
    if (out == NULL) {
        fprintf(stderr, "cannot create %s\n", argv[3]);
        free(data);
        return 1;
    }
    const size_t length = test_corpus(data, cap, (uint32_t)seed);
    const int short_write = fwrite(data, 1u, length, out) != length;
    free(data);
    if (fclose(out) != 0 || short_write) {
        (void)remove(argv[3]);
        return 1;
    }
    return 0;
}
