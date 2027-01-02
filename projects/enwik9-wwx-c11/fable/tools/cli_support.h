/* SPDX-License-Identifier: MIT
 * Hosted helpers shared by the two command-line programs: files, options,
 * the transforms this build knows, and the encode loop.
 */
#ifndef GAMMA_CLI_SUPPORT_H
#define GAMMA_CLI_SUPPORT_H

#include <stdio.h>

#include "gamma_codec_enc.h"

typedef struct cli_buffer {
    uint8_t *data; /* heap; the caller frees it */
    size_t len;
} cli_buffer;

typedef struct cli_options {
    gamma_codec_config config;
    gamma_tx_full_desc_t stack[GAMMA_CODEC_MAX_STAGES];
    size_t stage_count;
} cli_options;

/* Called once, after the encoder is open and before the first block. */
typedef void (*cli_encoder_hook)(gamma_codec_encoder *encoder, void *userdata);

/* Reads a whole file. Returns 0 and fills `*out` on success; on failure
 * prints the reason and leaves `*out` alone. */
int cli_read_file(const char *path, cli_buffer *out);
/* Opens `path` for writing and fails if it already exists. */
FILE *cli_create_file(const char *path);
/* 64-byte-aligned heap storage, or NULL after printing the reason. */
void *cli_storage(size_t bytes);
/* A gamma_codec_write_fn over a FILE * userdata. */
int cli_sink_file(void *userdata, const uint8_t *data, size_t length);

/* Reads "-m HASH_BITS -w HISTORY_BITS -b BLOCK_BYTES -t TX_ID" from
 * argv[*at..] and advances `*at` past them. Returns 0 on success. */
int cli_parse_options(int argc, char **argv, int *at, cli_options *options);
/* Fills `out` with the inverse of every transform this build knows and
 * returns how many. */
size_t cli_known_decoders(gamma_tx_dec_desc_t out[GAMMA_CODEC_MAX_STAGES]);

/* Codes `input` to `out` block by block. Returns 0 and fills `*totals` on
 * success; otherwise prints the reason. */
int cli_encode(const cli_options *options, const cli_buffer *input, FILE *out,
               cli_encoder_hook hook, void *hook_userdata, gamma_codec_totals *totals);
/* Prints totals as one JSON line on stderr. */
void cli_print_totals(const gamma_codec_totals *totals, size_t stage_count);

#endif /* GAMMA_CLI_SUPPORT_H */
