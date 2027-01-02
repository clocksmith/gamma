/* SPDX-License-Identifier: MIT
 * Archive encoder: raw blocks in, header, one warm B_0 stream and trailer out.
 * Each block goes through the transform stack one stage at a time, so raw
 * fallbacks are counted per stage.
 */
#ifndef GAMMA_CODEC_ENC_H
#define GAMMA_CODEC_ENC_H

#include "gamma_codec.h"
#include "gamma_tx_enc.h"

/* A full block is cut back to the last newline or "</page>" found in its
 * final 1/32, the ratio of the kit's 256 KiB window to its 8 MiB block. */
#define GAMMA_CODEC_SNAP_DIVISOR 32u

typedef struct gamma_codec_config {
    gamma_b0_config model;
    uint32_t block_cap; /* 1..GAMMA_CODEC_BLOCK_CAP_MAX */
} gamma_codec_config;

/* Encoder state. Pointers borrow the caller's storage block until the caller
 * drops both. Fields are private to src/gamma_codec_enc.c; a research build's
 * src/gamma_trace.c also sets coder.trace. */
typedef struct gamma_codec_encoder {
    gamma_b0_model model;
    gamma_b0_encoder coder;
    gamma_sha256 digest;
    gamma_codec_sink sink;
    gamma_tx_full_desc_t stack[GAMMA_CODEC_MAX_STAGES];
    size_t stage_count;
    uint8_t *arena_a;
    uint8_t *arena_b;
    uint8_t *arena_check;
    size_t arena_cap;
    void *scratch;
    size_t scratch_cap;
    uint32_t block_cap;
    uint32_t open; /* 1 from a successful init until finish or the first failure */
    gamma_codec_totals totals;
} gamma_codec_encoder;

/* Length of the next block to cut from `available` bytes at `data`: all of
 * them when fewer than `block_cap` remain, else `block_cap` snapped back as
 * described at GAMMA_CODEC_SNAP_DIVISOR. Where to cut is the encoder's choice;
 * a decoder accepts any block of 1..block_cap bytes. */
size_t gamma_codec_block_size(const uint8_t *data, size_t available, uint32_t block_cap);

/* Bytes of 64-byte-aligned storage for an encoder with this stack. */
gamma_codec_status gamma_codec_encoder_bytes(const gamma_codec_config *config,
                                             const gamma_tx_full_desc_t *stack, size_t stage_count,
                                             size_t *bytes_out);

/* Lays the encoder out in `storage`, copies the stack descriptors and sends
 * the header to `sink`. On failure the encoder is not open. */
gamma_codec_status gamma_codec_encoder_init(gamma_codec_encoder *encoder,
                                            const gamma_codec_config *config,
                                            const gamma_tx_full_desc_t *stack, size_t stage_count,
                                            void *storage, size_t storage_bytes,
                                            gamma_codec_sink sink);

/* Codes one raw block of 1..block_cap bytes. After any failure the stream is
 * unfinished and the encoder refuses further calls. */
gamma_codec_status gamma_codec_encode_block(gamma_codec_encoder *encoder, const uint8_t *raw,
                                            size_t length);

/* Ends the stream and sends the trailer. `*totals_out` is written only on
 * GAMMA_CODEC_OK. */
gamma_codec_status gamma_codec_encoder_finish(gamma_codec_encoder *encoder,
                                              gamma_codec_totals *totals_out);

#endif /* GAMMA_CODEC_ENC_H */
