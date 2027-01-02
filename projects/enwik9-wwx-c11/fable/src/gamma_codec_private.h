/* SPDX-License-Identifier: MIT
 * Shared by the archive encoder and decoder: storage placement, little-endian
 * fields and the two magics. Not an installed header.
 */
#ifndef GAMMA_CODEC_PRIVATE_H
#define GAMMA_CODEC_PRIVATE_H

#include "gamma_codec.h"

#define GAMMA_CODEC_CHUNK 4096u /* frame bytes per coder call */
#define GAMMA_CODEC_MAGIC_BYTES 8u
/* The shortest stream: the block cap, the end marker and the coder's flush. */
#define GAMMA_CODEC_STREAM_MIN (8u + GAMMA_B0_FLUSH_BYTES)

extern const uint8_t gamma_codec_magic[GAMMA_CODEC_MAGIC_BYTES];
extern const uint8_t gamma_codec_end_magic[GAMMA_CODEC_MAGIC_BYTES];

/* Reserves `bytes` at the next 64-byte boundary of `*total`. Returns 0, with
 * nothing changed, if the sum does not fit in size_t. */
int gamma_codec_place(size_t *total, size_t bytes, size_t *offset_out);
/* 1 when `storage` is non-null and 64-byte aligned. */
int gamma_codec_aligned(const void *storage);
/* 1 when the first `length` bytes are equal. */
int gamma_codec_same(const uint8_t *left, const uint8_t *right, size_t length);

void gamma_codec_put_u16(uint8_t *out, uint32_t value);
void gamma_codec_put_u32(uint8_t *out, uint32_t value);
void gamma_codec_put_u64(uint8_t *out, uint64_t value);
uint32_t gamma_codec_get_u16(const uint8_t *in);
uint64_t gamma_codec_get_u64(const uint8_t *in);

#endif /* GAMMA_CODEC_PRIVATE_H */
