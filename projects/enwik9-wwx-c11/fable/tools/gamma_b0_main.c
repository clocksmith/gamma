/* SPDX-License-Identifier: MIT
 * gamma_b0: compress and decompress one file.
 *
 *   gamma_b0 c [-m HASH_BITS] [-w HISTORY_BITS] [-b BLOCK_BYTES] [-t TX_ID]... IN OUT
 *   gamma_b0 d IN OUT
 *
 * OUT must not exist. Totals go to stderr as one JSON line. Exit status is 0
 * only when OUT is complete; a failed run removes it.
 */
#include <stdlib.h>
#include <string.h>

#include "cli_support.h"

static int usage(void) {
    fprintf(stderr, "usage: gamma_b0 c [-m HASH_BITS] [-w HISTORY_BITS] [-b BLOCK_BYTES] "
                    "[-t TX_ID]... IN OUT\n       gamma_b0 d IN OUT\n");
    return 2;
}

/* Closes `out`; on any failure removes the file. Returns the exit status. */
static int finish_output(FILE *out, const char *path, int failed) {
    if (fclose(out) != 0) {
        failed = 1;
    }
    if (failed) {
        (void)remove(path);
        return 1;
    }
    return 0;
}

static int compress(const cli_options *options, const char *in_path, const char *out_path) {
    cli_buffer input = {NULL, 0u};
    if (cli_read_file(in_path, &input) != 0) {
        return 1;
    }
    FILE *out = cli_create_file(out_path);
    if (out == NULL) {
        free(input.data);
        return 1;
    }
    gamma_codec_totals totals;
    const int failed = cli_encode(options, &input, out, NULL, NULL, &totals);
    free(input.data);
    const int status = finish_output(out, out_path, failed);
    if (status == 0) {
        cli_print_totals(&totals, options->stage_count);
    }
    return status;
}

static int decompress(const char *in_path, const char *out_path) {
    cli_buffer archive = {NULL, 0u};
    if (cli_read_file(in_path, &archive) != 0) {
        return 1;
    }
    gamma_tx_dec_desc_t known[GAMMA_CODEC_MAX_STAGES];
    const size_t known_count = cli_known_decoders(known);
    gamma_codec_header header;
    size_t header_len = 0u;
    size_t bytes = 0u;
    gamma_codec_status status =
        gamma_codec_header_read(archive.data, archive.len, &header, &header_len);
    if (status == GAMMA_CODEC_OK) {
        status = gamma_codec_decoder_bytes(&header, known, known_count, &bytes);
    }
    void *storage = status == GAMMA_CODEC_OK ? cli_storage(bytes) : NULL;
    FILE *out = storage != NULL ? cli_create_file(out_path) : NULL;
    if (out == NULL) {
        if (status != GAMMA_CODEC_OK) {
            fprintf(stderr, "%s is not an archive this build can read (codec status %d)\n", in_path,
                    (int)status);
        }
        free(storage);
        free(archive.data);
        return 1;
    }
    gamma_codec_totals totals;
    const gamma_codec_sink sink = {cli_sink_file, out};
    status = gamma_codec_decode(archive.data, archive.len, known, known_count, storage, bytes, sink,
                                &totals);
    free(storage);
    free(archive.data);
    if (status != GAMMA_CODEC_OK) {
        fprintf(stderr, "decoding failed (codec status %d); %s removed\n", (int)status, out_path);
    }
    const int exit_status = finish_output(out, out_path, status != GAMMA_CODEC_OK);
    if (exit_status == 0) {
        cli_print_totals(&totals, 0u);
    }
    return exit_status;
}

int main(int argc, char **argv) {
    if (argc < 4) {
        return usage();
    }
    if (strcmp(argv[1], "d") == 0) {
        return argc == 4 ? decompress(argv[2], argv[3]) : usage();
    }
    if (strcmp(argv[1], "c") != 0) {
        return usage();
    }
    cli_options options;
    int at = 2;
    if (cli_parse_options(argc, argv, &at, &options) != 0 || argc - at != 2) {
        return usage();
    }
    return compress(&options, argv[at], argv[at + 1]);
}
