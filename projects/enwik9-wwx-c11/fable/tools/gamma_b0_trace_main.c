/* SPDX-License-Identifier: MIT
 * gamma_b0_trace: the research build. Codes a file exactly as gamma_b0 does
 * and also writes what every coded byte cost.
 *
 *   gamma_b0_trace [-m ..] [-w ..] [-b ..] [-t TX_ID]... IN ARCHIVE RECORDS CODED
 *
 * ARCHIVE is byte for byte what gamma_b0 writes. RECORDS holds four bytes per
 * byte the model coded and CODED holds those bytes: the transformed frames,
 * which are the input itself when no transform is named. The three outputs
 * must not exist. Build with -DGAMMA_TRACE_RESIDUAL.
 */
#include <stdlib.h>

#include "cli_support.h"
#include "gamma_trace_ledger.h"

static void attach(gamma_codec_encoder *encoder, void *userdata) {
    gamma_trace_ledger_attach(userdata, encoder);
}

/* Writes `length` bytes to a new file. Returns 0 on success. */
static int write_new(const char *path, const uint8_t *data, size_t length) {
    FILE *file = cli_create_file(path);
    if (file == NULL) {
        return 1;
    }
    const int short_write = fwrite(data, 1u, length, file) != length;
    if (fclose(file) != 0 || short_write) {
        fprintf(stderr, "cannot write %s\n", path);
        (void)remove(path);
        return 1;
    }
    return 0;
}

int main(int argc, char **argv) {
    cli_options options;
    int at = 1;
    if (cli_parse_options(argc, argv, &at, &options) != 0 || argc - at != 4) {
        fprintf(stderr, "usage: gamma_b0_trace [-m HASH_BITS] [-w HISTORY_BITS] [-b BLOCK_BYTES] "
                        "[-t TX_ID]... IN ARCHIVE RECORDS CODED\n");
        return 2;
    }
    cli_buffer input = {NULL, 0u};
    if (cli_read_file(argv[at], &input) != 0) {
        return 1;
    }
    /* Each stage adds at most one byte to a block, and no block is shorter
     * than 31/32 of the cap unless it is the last. */
    const size_t cap = options.config.block_cap;
    const size_t shortest = cap - cap / GAMMA_CODEC_SNAP_DIVISOR;
    const size_t blocks = input.len / (shortest == 0u ? 1u : shortest) + 2u;
    const size_t capacity = input.len + blocks * GAMMA_CODEC_MAX_STAGES;
    uint8_t *records = malloc(capacity * GAMMA_TRACE_RECORD_BYTES);
    uint8_t *coded = malloc(capacity);
    gamma_trace_ledger ledger;
    gamma_trace_ledger_begin(&ledger, records, coded, capacity);
    gamma_codec_totals totals;
    FILE *archive = records != NULL && coded != NULL ? cli_create_file(argv[at + 1]) : NULL;
    int failed = archive == NULL;
    if (archive != NULL) {
        failed = cli_encode(&options, &input, archive, attach, &ledger, &totals);
        if (fclose(archive) != 0) {
            failed = 1;
        }
    }
    if (!failed && (ledger.offered != ledger.count || (ledger.count == 0u && input.len != 0u))) {
        fprintf(stderr, "the trace is incomplete: %zu records for %llu coded bytes; was this "
                        "built with -DGAMMA_TRACE_RESIDUAL?\n",
                ledger.count, (unsigned long long)ledger.offered);
        failed = 1;
    }
    /* Only files this run created are removed when it fails. */
    const int wrote_records =
        !failed && write_new(argv[at + 2], records, ledger.count * GAMMA_TRACE_RECORD_BYTES) == 0;
    const int wrote_coded = wrote_records && write_new(argv[at + 3], coded, ledger.count) == 0;
    if (!wrote_coded) {
        failed = 1;
        if (archive != NULL) {
            (void)remove(argv[at + 1]);
        }
        if (wrote_records) {
            (void)remove(argv[at + 2]);
        }
        fprintf(stderr, "no trace written\n");
    } else {
        cli_print_totals(&totals, options.stage_count);
        fprintf(stderr, "{\"coded_bytes\":%zu,\"sum_loss_q8_8\":%llu,\"high_loss_bytes\":%llu}\n",
                ledger.count, (unsigned long long)ledger.sum_loss_q8_8,
                (unsigned long long)ledger.high_loss_bytes);
    }
    free(coded);
    free(records);
    free(input.data);
    return failed ? 1 : 0;
}
