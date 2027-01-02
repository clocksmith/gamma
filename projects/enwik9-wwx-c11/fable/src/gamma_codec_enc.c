/* SPDX-License-Identifier: MIT
 * Archive encoder. Freestanding: no libc call.
 */
#include "gamma_codec_enc.h"
#include "gamma_codec_private.h"

enum { CODER_OUT_BYTES = (GAMMA_CODEC_CHUNK + 8) * GAMMA_B0_MAX_OUT_PER_BYTE };

typedef struct codec_enc_layout {
    size_t model;
    size_t model_bytes;
    size_t arena_a;
    size_t arena_b;
    size_t arena_check;
    size_t arena_cap;
    size_t scratch;
    size_t scratch_cap;
    size_t coder_out;
    size_t total;
} codec_enc_layout;

size_t gamma_codec_block_size(const uint8_t *data, size_t available, uint32_t block_cap) {
    static const uint8_t page_end[7] = {'<', '/', 'p', 'a', 'g', 'e', '>'};
    if (data == NULL || block_cap == 0u || available < block_cap) {
        return data == NULL ? 0u : available;
    }
    const size_t cap = block_cap;
    const size_t window = cap / GAMMA_CODEC_SNAP_DIVISOR;
    for (size_t end = cap; end > cap - window; --end) {
        if (data[end - 1u] == '\n') {
            return end;
        }
        if (end >= sizeof(page_end) &&
            gamma_codec_same(data + end - sizeof(page_end), page_end, sizeof(page_end))) {
            return end;
        }
    }
    return cap;
}

static gamma_codec_status codec_enc_from_b0(gamma_b0_status status) {
    switch (status) {
    case GAMMA_B0_OK:
        return GAMMA_CODEC_OK;
    case GAMMA_B0_ERR_ARGUMENT:
        return GAMMA_CODEC_ERR_ARGUMENT;
    case GAMMA_B0_ERR_STORAGE:
    case GAMMA_B0_ERR_OUTPUT_FULL:
    case GAMMA_B0_ERR_INPUT_END:
    case GAMMA_B0_ERR_CORRUPT:
        return GAMMA_CODEC_ERR_WORKSPACE;
    }
    return GAMMA_CODEC_ERR_ARGUMENT;
}

static gamma_codec_status codec_enc_layout_for(const gamma_codec_config *config,
                                               const gamma_tx_full_desc_t *stack,
                                               size_t stage_count, codec_enc_layout *layout) {
    if (config == NULL || (stack == NULL && stage_count != 0u) ||
        stage_count > GAMMA_CODEC_MAX_STAGES || config->block_cap == 0u ||
        config->block_cap > GAMMA_CODEC_BLOCK_CAP_MAX) {
        return GAMMA_CODEC_ERR_ARGUMENT;
    }
    codec_enc_layout next = {0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u};
    const gamma_codec_status status = codec_enc_from_b0(gamma_b0_model_bytes(&config->model,
                                                                             &next.model_bytes));
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    next.arena_cap = (size_t)config->block_cap + stage_count;
    for (size_t i = 0u; i < stage_count; ++i) {
        if (stack[i].encode == NULL || stack[i].dec.decode == NULL) {
            return GAMMA_CODEC_ERR_ARGUMENT;
        }
        if (stack[i].enc_scratch_bytes > next.scratch_cap) {
            next.scratch_cap = stack[i].enc_scratch_bytes;
        }
        if (stack[i].dec.dec_scratch_bytes > next.scratch_cap) {
            next.scratch_cap = stack[i].dec.dec_scratch_bytes;
        }
    }
    if (!gamma_codec_place(&next.total, next.model_bytes, &next.model) ||
        !gamma_codec_place(&next.total, next.arena_cap, &next.arena_a) ||
        !gamma_codec_place(&next.total, next.arena_cap, &next.arena_b) ||
        !gamma_codec_place(&next.total, next.arena_cap, &next.arena_check) ||
        !gamma_codec_place(&next.total, next.scratch_cap, &next.scratch) ||
        !gamma_codec_place(&next.total, CODER_OUT_BYTES, &next.coder_out)) {
        return GAMMA_CODEC_ERR_ARGUMENT;
    }
    *layout = next;
    return GAMMA_CODEC_OK;
}

gamma_codec_status gamma_codec_encoder_bytes(const gamma_codec_config *config,
                                             const gamma_tx_full_desc_t *stack, size_t stage_count,
                                             size_t *bytes_out) {
    if (bytes_out == NULL) {
        return GAMMA_CODEC_ERR_ARGUMENT;
    }
    codec_enc_layout layout;
    const gamma_codec_status status = codec_enc_layout_for(config, stack, stage_count, &layout);
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    *bytes_out = layout.total;
    return GAMMA_CODEC_OK;
}

/* Hands the coder's pending bytes to the sink and empties its buffer. */
static gamma_codec_status codec_drain(gamma_codec_encoder *encoder) {
    const size_t pending = encoder->coder.out_len;
    if (pending == 0u) {
        return GAMMA_CODEC_OK;
    }
    if (encoder->sink.write(encoder->sink.userdata, encoder->coder.out, pending) != 0) {
        return GAMMA_CODEC_ERR_SINK;
    }
    encoder->coder.out_len = 0u;
    encoder->totals.archive_bytes += pending;
    return GAMMA_CODEC_OK;
}

gamma_codec_status gamma_codec_encoder_init(gamma_codec_encoder *encoder,
                                            const gamma_codec_config *config,
                                            const gamma_tx_full_desc_t *stack, size_t stage_count,
                                            void *storage, size_t storage_bytes,
                                            gamma_codec_sink sink) {
    if (encoder == NULL) {
        return GAMMA_CODEC_ERR_ARGUMENT;
    }
    encoder->open = 0u;
    if (sink.write == NULL) {
        return GAMMA_CODEC_ERR_ARGUMENT;
    }
    codec_enc_layout layout;
    gamma_codec_status status = codec_enc_layout_for(config, stack, stage_count, &layout);
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    gamma_codec_header header;
    header.model = config->model;
    header.block_cap = config->block_cap;
    header.stage_count = (uint32_t)stage_count;
    for (size_t i = 0u; i < GAMMA_CODEC_MAX_STAGES; ++i) {
        header.tx_id[i] = i < stage_count ? stack[i].dec.tx_id : 0u;
    }
    uint8_t header_bytes[GAMMA_CODEC_HEADER_MAX];
    const size_t header_len = gamma_codec_header_write(&header, header_bytes);
    if (header_len == 0u) {
        return GAMMA_CODEC_ERR_ARGUMENT;
    }
    if (!gamma_codec_aligned(storage) || storage_bytes < layout.total) {
        return GAMMA_CODEC_ERR_WORKSPACE;
    }
    uint8_t *base = storage;
    status = codec_enc_from_b0(gamma_b0_model_init(&encoder->model, &config->model,
                                                   base + layout.model, layout.model_bytes));
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    status = codec_enc_from_b0(gamma_b0_encoder_begin(&encoder->coder, base + layout.coder_out,
                                                      CODER_OUT_BYTES));
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    status = codec_enc_from_b0(gamma_b0_encode_u32(&encoder->coder, config->block_cap));
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    gamma_sha256_begin(&encoder->digest);
    encoder->sink = sink;
    for (size_t i = 0u; i < stage_count; ++i) {
        encoder->stack[i] = stack[i];
    }
    encoder->stage_count = stage_count;
    encoder->arena_a = base + layout.arena_a;
    encoder->arena_b = base + layout.arena_b;
    encoder->arena_check = base + layout.arena_check;
    encoder->arena_cap = layout.arena_cap;
    encoder->scratch = base + layout.scratch;
    encoder->scratch_cap = layout.scratch_cap;
    encoder->block_cap = config->block_cap;
    encoder->totals.raw_bytes = 0u;
    encoder->totals.archive_bytes = 0u;
    encoder->totals.blocks = 0u;
    for (size_t i = 0u; i < GAMMA_CODEC_MAX_STAGES; ++i) {
        encoder->totals.fallback_blocks[i] = 0u;
    }
    for (size_t i = 0u; i < GAMMA_SHA256_BYTES; ++i) {
        encoder->totals.raw_sha256[i] = 0u;
    }
    if (sink.write(sink.userdata, header_bytes, header_len) != 0) {
        return GAMMA_CODEC_ERR_SINK;
    }
    encoder->totals.archive_bytes = header_len;
    encoder->open = 1u;
    return GAMMA_CODEC_OK;
}

/* Runs the stack one stage at a time and leaves the frame in `*frame_out`. */
static gamma_codec_status codec_transform(gamma_codec_encoder *encoder, size_t length,
                                          const uint8_t **frame_out, size_t *frame_len_out) {
    uint8_t *current = encoder->arena_a;
    uint8_t *other = encoder->arena_b;
    size_t current_len = length;
    for (size_t i = 0u; i < encoder->stage_count; ++i) {
        const uint8_t *result = NULL;
        size_t result_len = 0u;
        size_t fallback = 0u;
        const gamma_tx_status_t status = gamma_tx_chain_encode_block(
            &encoder->stack[i], 1u, current, other, encoder->arena_check, encoder->arena_cap,
            current_len, encoder->scratch, encoder->scratch_cap, &result, &result_len, &fallback);
        if (status != GAMMA_TX_OK || result != other || result_len == 0u ||
            result_len > encoder->arena_cap) {
            return GAMMA_CODEC_ERR_TRANSFORM;
        }
        encoder->totals.fallback_blocks[i] += fallback;
        other = current;
        current = encoder->arena_a == other ? encoder->arena_b : encoder->arena_a;
        current_len = result_len;
    }
    *frame_out = current;
    *frame_len_out = current_len;
    return GAMMA_CODEC_OK;
}

static gamma_codec_status codec_code_frame(gamma_codec_encoder *encoder, const uint8_t *frame,
                                           size_t frame_len) {
    gamma_codec_status status = codec_enc_from_b0(gamma_b0_encode_u32(&encoder->coder,
                                                                      (uint32_t)frame_len));
    for (size_t at = 0u; status == GAMMA_CODEC_OK && at < frame_len;) {
        const size_t part = frame_len - at < GAMMA_CODEC_CHUNK ? frame_len - at : GAMMA_CODEC_CHUNK;
        status = codec_enc_from_b0(gamma_b0_encode_bytes(&encoder->model, &encoder->coder,
                                                         frame + at, part));
        if (status == GAMMA_CODEC_OK) {
            status = codec_drain(encoder);
        }
        at += part;
    }
    return status;
}

gamma_codec_status gamma_codec_encode_block(gamma_codec_encoder *encoder, const uint8_t *raw,
                                            size_t length) {
    if (encoder == NULL || encoder->open == 0u) {
        return GAMMA_CODEC_ERR_ARGUMENT;
    }
    encoder->open = 0u; /* reopened only when the whole block was coded */
    if (raw == NULL || length == 0u || length > encoder->block_cap) {
        return GAMMA_CODEC_ERR_ARGUMENT;
    }
    gamma_copy_bytes(encoder->arena_a, raw, length);
    const uint8_t *frame = NULL;
    size_t frame_len = 0u;
    gamma_codec_status status = codec_transform(encoder, length, &frame, &frame_len);
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    status = codec_code_frame(encoder, frame, frame_len);
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    gamma_sha256_update(&encoder->digest, raw, length);
    encoder->totals.raw_bytes += length;
    encoder->totals.blocks += 1u;
    encoder->open = 1u;
    return GAMMA_CODEC_OK;
}

gamma_codec_status gamma_codec_encoder_finish(gamma_codec_encoder *encoder,
                                              gamma_codec_totals *totals_out) {
    if (encoder == NULL || totals_out == NULL || encoder->open == 0u) {
        return GAMMA_CODEC_ERR_ARGUMENT;
    }
    encoder->open = 0u;
    gamma_codec_status status = codec_enc_from_b0(gamma_b0_encode_u32(&encoder->coder, 0u));
    if (status == GAMMA_CODEC_OK) {
        status = codec_enc_from_b0(gamma_b0_encoder_finish(&encoder->coder));
    }
    if (status == GAMMA_CODEC_OK) {
        status = codec_drain(encoder);
    }
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    uint8_t trailer[GAMMA_CODEC_TRAILER_BYTES];
    gamma_codec_put_u64(trailer, encoder->totals.raw_bytes);
    gamma_sha256_finish(&encoder->digest, encoder->totals.raw_sha256);
    gamma_copy_bytes(trailer + 8, encoder->totals.raw_sha256, GAMMA_SHA256_BYTES);
    gamma_copy_bytes(trailer + 8 + GAMMA_SHA256_BYTES, gamma_codec_end_magic,
                     GAMMA_CODEC_MAGIC_BYTES);
    if (encoder->sink.write(encoder->sink.userdata, trailer, sizeof(trailer)) != 0) {
        return GAMMA_CODEC_ERR_SINK;
    }
    encoder->totals.archive_bytes += sizeof(trailer);
    totals_out->raw_bytes = encoder->totals.raw_bytes;
    totals_out->archive_bytes = encoder->totals.archive_bytes;
    totals_out->blocks = encoder->totals.blocks;
    for (size_t i = 0u; i < GAMMA_CODEC_MAX_STAGES; ++i) {
        totals_out->fallback_blocks[i] = encoder->totals.fallback_blocks[i];
    }
    gamma_copy_bytes(totals_out->raw_sha256, encoder->totals.raw_sha256, GAMMA_SHA256_BYTES);
    return GAMMA_CODEC_OK;
}
