/* SPDX-License-Identifier: MIT
 * Archive container around B_0 and the reversible transform stack: format,
 * shared types and the decoder. The encoder is in gamma_codec_enc.h, so a
 * decoder build never sees encoder code.
 *
 * Layout, all integers little-endian:
 *   header   magic "GMB0ARC1", u16 version, u8 hash_bits, u8 history_bits,
 *            u8 stage_count, 3 zero bytes, u32 block_cap, u32 model_version,
 *            8 zero bytes, then u16 tx_id per stage in forward order
 *   stream   one B_0 stream. First block_cap again, as a u32 coded at
 *            probability one half, so a changed header cannot pass. Then per
 *            block a u32 frame length coded the same way and the frame bytes
 *            coded through the model; a zero length ends the stream. The
 *            model stays warm across blocks.
 *   trailer  u64 raw length, SHA-256 of the raw bytes, magic "GMB0END1"
 * A frame is what gamma_tx_chain_encode_block returned for one raw block.
 */
#ifndef GAMMA_CODEC_H
#define GAMMA_CODEC_H

#include <stddef.h>
#include <stdint.h>

#include "gamma_b0.h"
#include "gamma_sha256.h"
#include "gamma_tx_abi.h"

#define GAMMA_CODEC_VERSION 1u
#define GAMMA_CODEC_MAX_STAGES 8u
#define GAMMA_CODEC_HEADER_BYTES 32u   /* before the transform identifiers */
#define GAMMA_CODEC_HEADER_MAX (GAMMA_CODEC_HEADER_BYTES + 2u * GAMMA_CODEC_MAX_STAGES)
#define GAMMA_CODEC_TRAILER_BYTES 48u
#define GAMMA_CODEC_BLOCK_CAP_MAX 0x40000000u
#define GAMMA_CODEC_ALIGN 64u

typedef enum gamma_codec_status {
    GAMMA_CODEC_OK = 0,
    GAMMA_CODEC_ERR_ARGUMENT = 1,   /* null pointer, bad configuration or call order */
    GAMMA_CODEC_ERR_WORKSPACE = 2,  /* storage too small or not 64-byte aligned */
    GAMMA_CODEC_ERR_SINK = 3,       /* the sink refused bytes */
    GAMMA_CODEC_ERR_HEADER = 4,     /* not an archive of this format and model */
    GAMMA_CODEC_ERR_UNKNOWN_TX = 5, /* the archive names a transform the caller lacks */
    GAMMA_CODEC_ERR_TRUNCATED = 6,  /* too short, no end magic, or the stream runs out */
    GAMMA_CODEC_ERR_CORRUPT = 7,    /* the archive contradicts itself */
    GAMMA_CODEC_ERR_DIGEST = 8,     /* decoded bytes do not match the recorded digest */
    GAMMA_CODEC_ERR_TRANSFORM = 9   /* a transform stage failed other than by fallback */
} gamma_codec_status;

/* Receives output in order. Returns 0 when it took all `length` bytes. It is
 * called with no codec state half-updated and may be called many times. */
typedef int (*gamma_codec_write_fn)(void *userdata, const uint8_t *data, size_t length);

typedef struct gamma_codec_sink {
    gamma_codec_write_fn write;
    void *userdata; /* passed back unchanged; the codec never reads it */
} gamma_codec_sink;

typedef struct gamma_codec_header {
    gamma_b0_config model;
    uint32_t block_cap;   /* no raw block is longer than this */
    uint32_t stage_count; /* 0..GAMMA_CODEC_MAX_STAGES */
    uint16_t tx_id[GAMMA_CODEC_MAX_STAGES];
} gamma_codec_header;

typedef struct gamma_codec_totals {
    uint64_t raw_bytes;
    uint64_t archive_bytes;
    uint64_t blocks;
    uint64_t fallback_blocks[GAMMA_CODEC_MAX_STAGES]; /* per stage; encoder only */
    uint8_t raw_sha256[GAMMA_SHA256_BYTES];
} gamma_codec_totals;

/* Validates and reads a header. Outputs are written only on GAMMA_CODEC_OK. */
gamma_codec_status gamma_codec_header_read(const uint8_t *archive, size_t archive_len,
                                           gamma_codec_header *header_out, size_t *header_len_out);
/* Writes a header into `out`, which holds GAMMA_CODEC_HEADER_MAX bytes, and
 * returns its length, or 0 when `header` is not a valid one. */
size_t gamma_codec_header_write(const gamma_codec_header *header, uint8_t *out);

/* Bytes of 64-byte-aligned storage needed to decode an archive with `header`.
 * `known` lists the transforms the caller can invert. */
gamma_codec_status gamma_codec_decoder_bytes(const gamma_codec_header *header,
                                             const gamma_tx_dec_desc_t *known, size_t known_count,
                                             size_t *bytes_out);

/* Decodes a whole archive held in memory and passes the raw bytes to `sink`
 * block by block. The sink sees bytes before the final digest check, so on any
 * status but GAMMA_CODEC_OK the caller must discard what the sink received.
 * `storage` is borrowed for the call. `*totals_out` is written only on
 * GAMMA_CODEC_OK. */
gamma_codec_status gamma_codec_decode(const uint8_t *archive, size_t archive_len,
                                      const gamma_tx_dec_desc_t *known, size_t known_count,
                                      void *storage, size_t storage_bytes, gamma_codec_sink sink,
                                      gamma_codec_totals *totals_out);

#endif /* GAMMA_CODEC_H */
