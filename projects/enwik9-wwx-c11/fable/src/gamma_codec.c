/* SPDX-License-Identifier: MIT
 * Archive header, shared helpers and the decoder. Freestanding: no libc call.
 */
#include "gamma_codec_private.h"

const uint8_t gamma_codec_magic[GAMMA_CODEC_MAGIC_BYTES] = {'G', 'M', 'B', '0', 'A', 'R', 'C', '1'};
const uint8_t gamma_codec_end_magic[GAMMA_CODEC_MAGIC_BYTES] = {'G', 'M', 'B', '0',
                                                                'E', 'N', 'D', '1'};

enum {
    HEADER_VERSION_AT = 8,
    HEADER_HASH_BITS_AT = 10,
    HEADER_HISTORY_BITS_AT = 11,
    HEADER_STAGE_COUNT_AT = 12,
    HEADER_ZERO_A_AT = 13,
    HEADER_BLOCK_CAP_AT = 16,
    HEADER_MODEL_VERSION_AT = 20,
    HEADER_ZERO_B_AT = 24,
    TRAILER_LENGTH_AT = 0,
    TRAILER_DIGEST_AT = 8,
    TRAILER_MAGIC_AT = 40
};

typedef struct codec_dec_layout {
    size_t model;
    size_t model_bytes;
    size_t arena_a;
    size_t arena_b;
    size_t arena_cap;
    size_t scratch;
    size_t scratch_cap;
    size_t total;
} codec_dec_layout;

int gamma_codec_place(size_t *total, size_t bytes, size_t *offset_out) {
    const size_t mask = (size_t)GAMMA_CODEC_ALIGN - 1u;
    if (*total > SIZE_MAX - mask) {
        return 0;
    }
    const size_t aligned = (*total + mask) & ~mask;
    if (bytes > SIZE_MAX - aligned) {
        return 0;
    }
    *offset_out = aligned;
    *total = aligned + bytes;
    return 1;
}

int gamma_codec_aligned(const void *storage) {
    return storage != NULL && ((uintptr_t)storage & ((uintptr_t)GAMMA_CODEC_ALIGN - 1u)) == 0u;
}

int gamma_codec_same(const uint8_t *left, const uint8_t *right, size_t length) {
    uint32_t difference = 0u;
    for (size_t i = 0u; i < length; ++i) {
        difference |= (uint32_t)(left[i] ^ right[i]);
    }
    return difference == 0u;
}

void gamma_codec_put_u16(uint8_t *out, uint32_t value) {
    out[0] = (uint8_t)value;
    out[1] = (uint8_t)(value >> 8);
}

void gamma_codec_put_u32(uint8_t *out, uint32_t value) {
    gamma_codec_put_u16(out, value & 0xFFFFu);
    gamma_codec_put_u16(out + 2, value >> 16);
}

void gamma_codec_put_u64(uint8_t *out, uint64_t value) {
    gamma_codec_put_u32(out, (uint32_t)value);
    gamma_codec_put_u32(out + 4, (uint32_t)(value >> 32));
}

uint32_t gamma_codec_get_u16(const uint8_t *in) {
    return (uint32_t)in[0] | ((uint32_t)in[1] << 8);
}

uint64_t gamma_codec_get_u64(const uint8_t *in) {
    return (uint64_t)gamma_rd_u32_le(in) | ((uint64_t)gamma_rd_u32_le(in + 4) << 32);
}

static gamma_codec_status codec_from_b0(gamma_b0_status status) {
    switch (status) {
    case GAMMA_B0_OK:
        return GAMMA_CODEC_OK;
    case GAMMA_B0_ERR_ARGUMENT:
        return GAMMA_CODEC_ERR_ARGUMENT;
    case GAMMA_B0_ERR_STORAGE:
    case GAMMA_B0_ERR_OUTPUT_FULL:
        return GAMMA_CODEC_ERR_WORKSPACE;
    case GAMMA_B0_ERR_INPUT_END:
        return GAMMA_CODEC_ERR_TRUNCATED;
    case GAMMA_B0_ERR_CORRUPT:
        return GAMMA_CODEC_ERR_CORRUPT;
    }
    return GAMMA_CODEC_ERR_ARGUMENT;
}

static int codec_header_valid(const gamma_codec_header *header) {
    if (header->model.hash_bits < GAMMA_B0_HASH_BITS_MIN ||
        header->model.hash_bits > GAMMA_B0_HASH_BITS_MAX) {
        return 0;
    }
    if (header->model.history_bits < GAMMA_B0_HISTORY_BITS_MIN ||
        header->model.history_bits > GAMMA_B0_HISTORY_BITS_MAX) {
        return 0;
    }
    if (header->block_cap == 0u || header->block_cap > GAMMA_CODEC_BLOCK_CAP_MAX) {
        return 0;
    }
    if (header->stage_count > GAMMA_CODEC_MAX_STAGES) {
        return 0;
    }
    for (uint32_t i = 0u; i < header->stage_count; ++i) {
        if (header->tx_id[i] == 0u) {
            return 0;
        }
        for (uint32_t j = 0u; j < i; ++j) {
            if (header->tx_id[j] == header->tx_id[i]) {
                return 0; /* a stack names each transform once */
            }
        }
    }
    return 1;
}

size_t gamma_codec_header_write(const gamma_codec_header *header, uint8_t *out) {
    if (header == NULL || out == NULL || !codec_header_valid(header)) {
        return 0u;
    }
    for (size_t i = 0u; i < GAMMA_CODEC_HEADER_BYTES; ++i) {
        out[i] = 0u;
    }
    gamma_copy_bytes(out, gamma_codec_magic, GAMMA_CODEC_MAGIC_BYTES);
    gamma_codec_put_u16(out + HEADER_VERSION_AT, GAMMA_CODEC_VERSION);
    out[HEADER_HASH_BITS_AT] = header->model.hash_bits;
    out[HEADER_HISTORY_BITS_AT] = header->model.history_bits;
    out[HEADER_STAGE_COUNT_AT] = (uint8_t)header->stage_count;
    gamma_codec_put_u32(out + HEADER_BLOCK_CAP_AT, header->block_cap);
    gamma_codec_put_u32(out + HEADER_MODEL_VERSION_AT, GAMMA_B0_MODEL_VERSION);
    for (uint32_t i = 0u; i < header->stage_count; ++i) {
        gamma_codec_put_u16(out + GAMMA_CODEC_HEADER_BYTES + 2u * i, header->tx_id[i]);
    }
    return GAMMA_CODEC_HEADER_BYTES + 2u * (size_t)header->stage_count;
}

gamma_codec_status gamma_codec_header_read(const uint8_t *archive, size_t archive_len,
                                           gamma_codec_header *header_out, size_t *header_len_out) {
    if (archive == NULL || header_out == NULL || header_len_out == NULL) {
        return GAMMA_CODEC_ERR_ARGUMENT;
    }
    if (archive_len < GAMMA_CODEC_HEADER_BYTES) {
        return GAMMA_CODEC_ERR_TRUNCATED;
    }
    if (!gamma_codec_same(archive, gamma_codec_magic, GAMMA_CODEC_MAGIC_BYTES)) {
        return GAMMA_CODEC_ERR_HEADER;
    }
    if (gamma_codec_get_u16(archive + HEADER_VERSION_AT) != GAMMA_CODEC_VERSION ||
        gamma_rd_u32_le(archive + HEADER_MODEL_VERSION_AT) != GAMMA_B0_MODEL_VERSION) {
        return GAMMA_CODEC_ERR_HEADER;
    }
    uint32_t reserved = 0u;
    for (size_t i = HEADER_ZERO_A_AT; i < HEADER_BLOCK_CAP_AT; ++i) {
        reserved |= archive[i];
    }
    for (size_t i = HEADER_ZERO_B_AT; i < GAMMA_CODEC_HEADER_BYTES; ++i) {
        reserved |= archive[i];
    }
    if (reserved != 0u) {
        return GAMMA_CODEC_ERR_HEADER;
    }
    gamma_codec_header header;
    header.model.hash_bits = archive[HEADER_HASH_BITS_AT];
    header.model.history_bits = archive[HEADER_HISTORY_BITS_AT];
    header.block_cap = gamma_rd_u32_le(archive + HEADER_BLOCK_CAP_AT);
    header.stage_count = archive[HEADER_STAGE_COUNT_AT];
    if (header.stage_count > GAMMA_CODEC_MAX_STAGES) {
        return GAMMA_CODEC_ERR_HEADER;
    }
    const size_t header_len = GAMMA_CODEC_HEADER_BYTES + 2u * (size_t)header.stage_count;
    if (archive_len < header_len) {
        return GAMMA_CODEC_ERR_TRUNCATED;
    }
    for (uint32_t i = 0u; i < GAMMA_CODEC_MAX_STAGES; ++i) {
        header.tx_id[i] = 0u;
    }
    for (uint32_t i = 0u; i < header.stage_count; ++i) {
        header.tx_id[i] = (uint16_t)gamma_codec_get_u16(archive + GAMMA_CODEC_HEADER_BYTES + 2u * i);
    }
    if (!codec_header_valid(&header)) {
        return GAMMA_CODEC_ERR_HEADER;
    }
    *header_out = header;
    *header_len_out = header_len;
    return GAMMA_CODEC_OK;
}

/* Fills `stack` with the descriptor of each stage, in forward order. */
static gamma_codec_status codec_resolve(const gamma_codec_header *header,
                                        const gamma_tx_dec_desc_t *known, size_t known_count,
                                        gamma_tx_dec_desc_t stack[GAMMA_CODEC_MAX_STAGES]) {
    if (known == NULL && known_count != 0u) {
        return GAMMA_CODEC_ERR_ARGUMENT;
    }
    for (uint32_t i = 0u; i < header->stage_count; ++i) {
        size_t found = known_count;
        for (size_t k = 0u; k < known_count && found == known_count; ++k) {
            if (known[k].tx_id == header->tx_id[i] && known[k].decode != NULL) {
                found = k;
            }
        }
        if (found == known_count) {
            return GAMMA_CODEC_ERR_UNKNOWN_TX;
        }
        stack[i] = known[found];
    }
    return GAMMA_CODEC_OK;
}

static gamma_codec_status codec_dec_layout_for(const gamma_codec_header *header,
                                               const gamma_tx_dec_desc_t *stack,
                                               codec_dec_layout *layout) {
    codec_dec_layout next = {0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u};
    const gamma_codec_status status = codec_from_b0(gamma_b0_model_bytes(&header->model,
                                                                         &next.model_bytes));
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    next.arena_cap = (size_t)header->block_cap + header->stage_count;
    for (uint32_t i = 0u; i < header->stage_count; ++i) {
        if (stack[i].dec_scratch_bytes > next.scratch_cap) {
            next.scratch_cap = stack[i].dec_scratch_bytes;
        }
    }
    if (!gamma_codec_place(&next.total, next.model_bytes, &next.model) ||
        !gamma_codec_place(&next.total, next.arena_cap, &next.arena_a) ||
        !gamma_codec_place(&next.total, next.arena_cap, &next.arena_b) ||
        !gamma_codec_place(&next.total, next.scratch_cap, &next.scratch)) {
        return GAMMA_CODEC_ERR_ARGUMENT;
    }
    *layout = next;
    return GAMMA_CODEC_OK;
}

gamma_codec_status gamma_codec_decoder_bytes(const gamma_codec_header *header,
                                             const gamma_tx_dec_desc_t *known, size_t known_count,
                                             size_t *bytes_out) {
    if (header == NULL || bytes_out == NULL || !codec_header_valid(header)) {
        return GAMMA_CODEC_ERR_ARGUMENT;
    }
    gamma_tx_dec_desc_t stack[GAMMA_CODEC_MAX_STAGES];
    gamma_codec_status status = codec_resolve(header, known, known_count, stack);
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    codec_dec_layout layout;
    status = codec_dec_layout_for(header, stack, &layout);
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    *bytes_out = layout.total;
    return GAMMA_CODEC_OK;
}

/* Everything one decode run needs; nothing here outlives the call. */
typedef struct codec_dec_run {
    gamma_b0_model model;
    gamma_b0_decoder coder;
    gamma_sha256 digest;
    gamma_tx_dec_desc_t stack[GAMMA_CODEC_MAX_STAGES];
    size_t stage_count;
    uint8_t *arena_a;
    uint8_t *arena_b;
    size_t arena_cap;
    void *scratch;
    size_t scratch_cap;
    uint32_t block_cap;
    gamma_codec_sink sink;
    uint64_t raw_bytes;
    uint64_t blocks;
} codec_dec_run;

/* Decodes frames until the zero length that ends the stream. */
static gamma_codec_status codec_decode_frames(codec_dec_run *run) {
    for (;;) {
        uint32_t frame_len = 0u;
        gamma_codec_status status = codec_from_b0(gamma_b0_decode_u32(&run->coder, &frame_len));
        if (status != GAMMA_CODEC_OK) {
            return status;
        }
        if (frame_len == 0u) {
            return GAMMA_CODEC_OK;
        }
        if (frame_len > run->arena_cap) {
            return GAMMA_CODEC_ERR_CORRUPT;
        }
        status = codec_from_b0(gamma_b0_decode_bytes(&run->model, &run->coder, run->arena_a,
                                                     frame_len));
        if (status != GAMMA_CODEC_OK) {
            return status;
        }
        const uint8_t *raw = NULL;
        size_t raw_len = 0u;
        const gamma_tx_status_t chain = gamma_tx_chain_decode_block(
            run->stack, run->stage_count, run->arena_a, run->arena_b, run->arena_cap, frame_len,
            run->scratch, run->scratch_cap, &raw, &raw_len);
        if (chain != GAMMA_TX_OK || raw == NULL || raw_len == 0u || raw_len > run->block_cap) {
            return GAMMA_CODEC_ERR_CORRUPT;
        }
        gamma_sha256_update(&run->digest, raw, raw_len);
        run->raw_bytes += raw_len;
        run->blocks += 1u;
        if (run->sink.write(run->sink.userdata, raw, raw_len) != 0) {
            return GAMMA_CODEC_ERR_SINK;
        }
    }
}

gamma_codec_status gamma_codec_decode(const uint8_t *archive, size_t archive_len,
                                      const gamma_tx_dec_desc_t *known, size_t known_count,
                                      void *storage, size_t storage_bytes, gamma_codec_sink sink,
                                      gamma_codec_totals *totals_out) {
    if (totals_out == NULL || sink.write == NULL) {
        return GAMMA_CODEC_ERR_ARGUMENT;
    }
    gamma_codec_header header;
    size_t header_len = 0u;
    gamma_codec_status status = gamma_codec_header_read(archive, archive_len, &header, &header_len);
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    codec_dec_run run;
    status = codec_resolve(&header, known, known_count, run.stack);
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    codec_dec_layout layout;
    status = codec_dec_layout_for(&header, run.stack, &layout);
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    if (!gamma_codec_aligned(storage) || storage_bytes < layout.total) {
        return GAMMA_CODEC_ERR_WORKSPACE;
    }
    if (archive_len - header_len < GAMMA_CODEC_STREAM_MIN + GAMMA_CODEC_TRAILER_BYTES) {
        return GAMMA_CODEC_ERR_TRUNCATED;
    }
    const uint8_t *trailer = archive + archive_len - GAMMA_CODEC_TRAILER_BYTES;
    if (!gamma_codec_same(trailer + TRAILER_MAGIC_AT, gamma_codec_end_magic,
                          GAMMA_CODEC_MAGIC_BYTES)) {
        return GAMMA_CODEC_ERR_TRUNCATED;
    }
    const size_t stream_len = archive_len - header_len - GAMMA_CODEC_TRAILER_BYTES;
    uint8_t *base = storage;
    status = codec_from_b0(gamma_b0_model_init(&run.model, &header.model, base + layout.model,
                                               layout.model_bytes));
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    status = codec_from_b0(gamma_b0_decoder_begin(&run.coder, archive + header_len, stream_len));
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    uint32_t coded_cap = 0u;
    status = codec_from_b0(gamma_b0_decode_u32(&run.coder, &coded_cap));
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    if (coded_cap != header.block_cap) {
        return GAMMA_CODEC_ERR_CORRUPT;
    }
    gamma_sha256_begin(&run.digest);
    run.stage_count = header.stage_count;
    run.arena_a = base + layout.arena_a;
    run.arena_b = base + layout.arena_b;
    run.arena_cap = layout.arena_cap;
    run.scratch = base + layout.scratch;
    run.scratch_cap = layout.scratch_cap;
    run.block_cap = header.block_cap;
    run.sink = sink;
    run.raw_bytes = 0u;
    run.blocks = 0u;
    status = codec_decode_frames(&run);
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    status = codec_from_b0(gamma_b0_decoder_finish(&run.coder));
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    if (gamma_codec_get_u64(trailer + TRAILER_LENGTH_AT) != run.raw_bytes) {
        return GAMMA_CODEC_ERR_CORRUPT;
    }
    uint8_t digest[GAMMA_SHA256_BYTES];
    gamma_sha256_finish(&run.digest, digest);
    if (!gamma_codec_same(digest, trailer + TRAILER_DIGEST_AT, GAMMA_SHA256_BYTES)) {
        return GAMMA_CODEC_ERR_DIGEST;
    }
    totals_out->raw_bytes = run.raw_bytes;
    totals_out->archive_bytes = archive_len;
    totals_out->blocks = run.blocks;
    for (uint32_t i = 0u; i < GAMMA_CODEC_MAX_STAGES; ++i) {
        totals_out->fallback_blocks[i] = 0u;
    }
    gamma_copy_bytes(totals_out->raw_sha256, digest, GAMMA_SHA256_BYTES);
    return GAMMA_CODEC_OK;
}
