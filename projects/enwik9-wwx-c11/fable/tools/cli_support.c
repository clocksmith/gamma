/* SPDX-License-Identifier: MIT
 * Hosted helpers for the command-line programs.
 */
#include "cli_support.h"

#include <errno.h>
#include <stdlib.h>
#include <string.h>

#include "../candidates/tx_204.h"

enum { CLI_HASH_BITS = 22, CLI_HISTORY_BITS = 22 };

static const gamma_tx_full_desc_t cli_known[] = {GAMMA_TX204_ENC};
static const size_t cli_known_count = sizeof(cli_known) / sizeof(cli_known[0]);

int cli_read_file(const char *path, cli_buffer *out) {
    FILE *file = fopen(path, "rb");
    if (file == NULL) {
        fprintf(stderr, "cannot open %s: %s\n", path, strerror(errno));
        return 1;
    }
    size_t cap = 1u << 16;
    size_t len = 0u;
    uint8_t *data = malloc(cap);
    int failed = data == NULL;
    while (!failed) {
        len += fread(data + len, 1u, cap - len, file);
        if (len < cap) {
            break;
        }
        uint8_t *grown = cap <= SIZE_MAX / 2u ? realloc(data, cap * 2u) : NULL;
        if (grown == NULL) {
            failed = 1;
        } else {
            data = grown;
            cap *= 2u;
        }
    }
    failed = failed || ferror(file) != 0;
    if (fclose(file) != 0 || failed) {
        fprintf(stderr, "cannot read %s\n", path);
        free(data);
        return 1;
    }
    out->data = data;
    out->len = len;
    return 0;
}

FILE *cli_create_file(const char *path) {
    FILE *file = fopen(path, "wbx");
    if (file == NULL) {
        fprintf(stderr, "cannot create %s: %s\n", path, strerror(errno));
    }
    return file;
}

void *cli_storage(size_t bytes) {
    const size_t align = GAMMA_CODEC_ALIGN;
    if (bytes > SIZE_MAX - align) {
        fprintf(stderr, "storage size does not fit\n");
        return NULL;
    }
    void *storage = aligned_alloc(align, (bytes + align) / align * align);
    if (storage == NULL) {
        fprintf(stderr, "cannot allocate %zu bytes\n", bytes);
    }
    return storage;
}

int cli_sink_file(void *userdata, const uint8_t *data, size_t length) {
    return fwrite(data, 1u, length, userdata) == length ? 0 : 1;
}

static int cli_number(const char *text, unsigned long low, unsigned long high,
                      unsigned long *value_out) {
    char *end = NULL;
    errno = 0;
    const unsigned long value = strtoul(text, &end, 10);
    if (errno != 0 || end == text || *end != '\0' || text[0] == '-' || value < low ||
        value > high) {
        fprintf(stderr, "%s is not a number from %lu to %lu\n", text, low, high);
        return 1;
    }
    *value_out = value;
    return 0;
}

static int cli_add_stage(cli_options *options, unsigned long tx_id) {
    if (options->stage_count == GAMMA_CODEC_MAX_STAGES) {
        fprintf(stderr, "at most %u transforms\n", GAMMA_CODEC_MAX_STAGES);
        return 1;
    }
    for (size_t i = 0u; i < cli_known_count; ++i) {
        if (cli_known[i].dec.tx_id == tx_id) {
            options->stack[options->stage_count] = cli_known[i];
            options->stage_count += 1u;
            return 0;
        }
    }
    fprintf(stderr, "this build has no transform %lu\n", tx_id);
    return 1;
}

int cli_parse_options(int argc, char **argv, int *at, cli_options *options) {
    options->config.model.hash_bits = CLI_HASH_BITS;
    options->config.model.history_bits = CLI_HISTORY_BITS;
    options->config.block_cap = GAMMA_BLOCK_BYTES;
    options->stage_count = 0u;
    while (*at + 1 < argc && argv[*at][0] == '-' && argv[*at][1] != '\0' && argv[*at][2] == '\0') {
        const char flag = argv[*at][1];
        const char *text = argv[*at + 1];
        unsigned long value = 0u;
        int failed = 0;
        if (flag == 'm') {
            failed = cli_number(text, GAMMA_B0_HASH_BITS_MIN, GAMMA_B0_HASH_BITS_MAX, &value);
            options->config.model.hash_bits = (uint8_t)value;
        } else if (flag == 'w') {
            failed = cli_number(text, GAMMA_B0_HISTORY_BITS_MIN, GAMMA_B0_HISTORY_BITS_MAX, &value);
            options->config.model.history_bits = (uint8_t)value;
        } else if (flag == 'b') {
            failed = cli_number(text, 1u, GAMMA_CODEC_BLOCK_CAP_MAX, &value);
            options->config.block_cap = (uint32_t)value;
        } else if (flag == 't') {
            failed = cli_number(text, 1u, 65535u, &value) || cli_add_stage(options, value);
        } else {
            fprintf(stderr, "unknown option -%c\n", flag);
            failed = 1;
        }
        if (failed) {
            return 1;
        }
        *at += 2;
    }
    return 0;
}

size_t cli_known_decoders(gamma_tx_dec_desc_t out[GAMMA_CODEC_MAX_STAGES]) {
    size_t count = 0u;
    for (size_t i = 0u; i < cli_known_count && count < GAMMA_CODEC_MAX_STAGES; ++i) {
        out[count] = cli_known[i].dec;
        count += 1u;
    }
    return count;
}

int cli_encode(const cli_options *options, const cli_buffer *input, FILE *out,
               cli_encoder_hook hook, void *hook_userdata, gamma_codec_totals *totals) {
    size_t bytes = 0u;
    gamma_codec_status status =
        gamma_codec_encoder_bytes(&options->config, options->stack, options->stage_count, &bytes);
    if (status != GAMMA_CODEC_OK) {
        fprintf(stderr, "bad configuration (codec status %d)\n", (int)status);
        return 1;
    }
    void *storage = cli_storage(bytes);
    if (storage == NULL) {
        return 1;
    }
    gamma_codec_encoder encoder;
    const gamma_codec_sink sink = {cli_sink_file, out};
    status = gamma_codec_encoder_init(&encoder, &options->config, options->stack,
                                      options->stage_count, storage, bytes, sink);
    if (status == GAMMA_CODEC_OK && hook != NULL) {
        hook(&encoder, hook_userdata);
    }
    for (size_t at = 0u; status == GAMMA_CODEC_OK && at < input->len;) {
        const size_t size =
            gamma_codec_block_size(input->data + at, input->len - at, options->config.block_cap);
        status = gamma_codec_encode_block(&encoder, input->data + at, size);
        at += size;
    }
    if (status == GAMMA_CODEC_OK) {
        status = gamma_codec_encoder_finish(&encoder, totals);
    }
    free(storage);
    if (status != GAMMA_CODEC_OK) {
        fprintf(stderr, "encoding failed (codec status %d)\n", (int)status);
        return 1;
    }
    return 0;
}

void cli_print_totals(const gamma_codec_totals *totals, size_t stage_count) {
    fprintf(stderr, "{\"raw_bytes\":%llu,\"archive_bytes\":%llu,\"blocks\":%llu,\"fallback_blocks\":[",
            (unsigned long long)totals->raw_bytes, (unsigned long long)totals->archive_bytes,
            (unsigned long long)totals->blocks);
    for (size_t i = 0u; i < stage_count; ++i) {
        fprintf(stderr, "%s%llu", i == 0u ? "" : ",",
                (unsigned long long)totals->fallback_blocks[i]);
    }
    fprintf(stderr, "],\"raw_sha256\":\"");
    for (size_t i = 0u; i < GAMMA_SHA256_BYTES; ++i) {
        fprintf(stderr, "%02x", totals->raw_sha256[i]);
    }
    fprintf(stderr, "\"}\n");
}
