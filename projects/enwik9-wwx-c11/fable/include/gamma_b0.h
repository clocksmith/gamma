/* SPDX-License-Identifier: MIT
 * B_0: a bitwise context-mixing predictor and a binary arithmetic coder.
 *
 * Integer arithmetic only: no floating point, no libm, no heap, no mutable
 * globals. The caller owns every byte of storage. Encoder and decoder run the
 * same predictor on the same history, so a stream decodes to its input on any
 * host that implements C11 integer arithmetic.
 */
#ifndef GAMMA_B0_H
#define GAMMA_B0_H

#include <stddef.h>
#include <stdint.h>

#define GAMMA_B0_MODEL_VERSION 2u /* raise whenever a coded bit could change */
#define GAMMA_B0_INPUTS 8u          /* predictions mixed for every bit */
#define GAMMA_B0_HASHED 5u          /* orders 2, 3, 4, 6 and the word context */
#define GAMMA_B0_HASH_BITS_MIN 12u
#define GAMMA_B0_HASH_BITS_MAX 28u
#define GAMMA_B0_HISTORY_BITS_MIN 12u
#define GAMMA_B0_HISTORY_BITS_MAX 28u
#define GAMMA_B0_STORAGE_ALIGN 64u
/* Hard ceiling on coder output: one coded bit emits at most four bytes. */
#define GAMMA_B0_MAX_OUT_PER_BYTE 32u
#define GAMMA_B0_FLUSH_BYTES 4u

typedef enum gamma_b0_status {
    GAMMA_B0_OK = 0,
    GAMMA_B0_ERR_ARGUMENT = 1,    /* null pointer, bad configuration or alignment */
    GAMMA_B0_ERR_STORAGE = 2,     /* caller storage is too small */
    GAMMA_B0_ERR_OUTPUT_FULL = 3, /* nothing was coded; give more output room */
    GAMMA_B0_ERR_INPUT_END = 4,   /* the coded stream ended early */
    GAMMA_B0_ERR_CORRUPT = 5      /* not a stream the encoder writes */
} gamma_b0_status;

/* Input index of each prediction, also the model nibble of a trace tag. */
typedef enum gamma_b0_input {
    GAMMA_B0_INPUT_ORDER0 = 0,
    GAMMA_B0_INPUT_ORDER1 = 1,
    GAMMA_B0_INPUT_ORDER2 = 2,
    GAMMA_B0_INPUT_ORDER3 = 3,
    GAMMA_B0_INPUT_ORDER4 = 4,
    GAMMA_B0_INPUT_ORDER6 = 5,
    GAMMA_B0_INPUT_WORD = 6,
    GAMMA_B0_INPUT_MATCH = 7
} gamma_b0_input;

typedef struct gamma_b0_config {
    uint8_t hash_bits;    /* log2 of the slots in each hashed table */
    uint8_t history_bits; /* log2 of the bytes of match history */
} gamma_b0_config;

/* Predictor state. Every pointer borrows the caller's storage block for the
 * life of the model. Fields are private to src/gamma_b0_model.c, apart from
 * `term`, which the residual trace reads after gamma_b0_predict. */
typedef struct gamma_b0_model {
    uint32_t *order0;                    /* 256 slots */
    uint32_t *order1;                    /* 65536 slots */
    uint32_t *hashed[GAMMA_B0_HASHED];   /* 1 << hash_bits slots each */
    uint32_t *match_slots;               /* 64 slots */
    uint32_t *match_heads;               /* 1 << (history_bits - 2) ring indices */
    int32_t *weights;                    /* 256 sets of GAMMA_B0_INPUTS, Q16 */
    uint8_t *history;                    /* 1 << history_bits bytes */
    uint32_t bucket_mask;
    uint32_t history_mask;
    uint32_t heads_mask;
    uint32_t partial;                    /* bits of this byte under a leading 1 */
    uint32_t bit_count;                  /* 0..7 */
    uint32_t last4;                      /* the last four bytes */
    uint32_t prior4;                     /* the four bytes before those */
    uint32_t position;                   /* bytes seen, modulo 2^32 */
    uint32_t word_hash;
    uint32_t match_next;                 /* ring index of the predicted byte */
    uint32_t match_length;               /* 0 when there is no match */
    uint32_t context_hash[GAMMA_B0_HASHED];
    uint32_t bucket[GAMMA_B0_HASHED];    /* first slot of the current bucket */
    uint32_t *slot[GAMMA_B0_INPUTS];     /* NULL when an input abstains */
    int32_t stretch[GAMMA_B0_INPUTS];
    int64_t term[GAMMA_B0_INPUTS];       /* weight * stretch of the last prediction */
    int32_t *weight_set;
    uint32_t prediction;                 /* P(next bit is 1), 1..4095 of 4096 */
} gamma_b0_model;

/* Bytes of 64-byte-aligned storage that `config` needs. `*bytes_out` is
 * written only on GAMMA_B0_OK. */
gamma_b0_status gamma_b0_model_bytes(const gamma_b0_config *config, size_t *bytes_out);

/* Lays the model out in `storage` and resets it. The model keeps `storage`
 * until the caller drops both; nothing is freed here. On failure `*model` is
 * untouched. */
gamma_b0_status gamma_b0_model_init(gamma_b0_model *model, const gamma_b0_config *config,
                                    void *storage, size_t storage_bytes);

/* P(next bit is 1) as 1..4095 of 4096. Call once, then gamma_b0_update. */
uint32_t gamma_b0_predict(gamma_b0_model *model);
/* Learns the bit that followed the last gamma_b0_predict. `bit` is 0 or 1. */
void gamma_b0_update(gamma_b0_model *model, uint32_t bit);

struct gamma_trace_ledger; /* research builds only; see gamma_b0_trace.h */

/* Arithmetic encoder. `out` is borrowed; the caller may drain out[0..out_len)
 * and set out_len back to 0 between calls. */
typedef struct gamma_b0_encoder {
    uint8_t *out;
    size_t out_cap;
    size_t out_len;
    uint64_t total_out;                  /* bytes emitted since begin */
    uint32_t low;
    uint32_t high;
    struct gamma_trace_ledger *trace;    /* NULL unless a research build traces */
} gamma_b0_encoder;

typedef struct gamma_b0_decoder {
    const uint8_t *in;
    size_t in_len;
    size_t in_pos;
    uint32_t low;
    uint32_t high;
    uint32_t code;
    uint32_t ran_out;                    /* set once input was read past its end */
} gamma_b0_decoder;

gamma_b0_status gamma_b0_encoder_begin(gamma_b0_encoder *encoder, uint8_t *out, size_t out_cap);
/* Codes `length` bytes through the model. Needs
 * length * GAMMA_B0_MAX_OUT_PER_BYTE free output bytes and codes nothing
 * without them. */
gamma_b0_status gamma_b0_encode_bytes(gamma_b0_model *model, gamma_b0_encoder *encoder,
                                      const uint8_t *source, size_t length);
/* Codes 32 bits at probability one half, without touching any model. Needs
 * 4 * GAMMA_B0_MAX_OUT_PER_BYTE free output bytes. */
gamma_b0_status gamma_b0_encode_u32(gamma_b0_encoder *encoder, uint32_t value);
/* Writes the last GAMMA_B0_FLUSH_BYTES bytes. The encoder is finished. */
gamma_b0_status gamma_b0_encoder_finish(gamma_b0_encoder *encoder);

gamma_b0_status gamma_b0_decoder_begin(gamma_b0_decoder *decoder, const uint8_t *in, size_t in_len);
/* On GAMMA_B0_ERR_INPUT_END the bytes written to `out` are not the input. */
gamma_b0_status gamma_b0_decode_bytes(gamma_b0_model *model, gamma_b0_decoder *decoder,
                                      uint8_t *out, size_t length);
gamma_b0_status gamma_b0_decode_u32(gamma_b0_decoder *decoder, uint32_t *value_out);
/* Bytes of the stream the decoder has consumed. After the last decode of a
 * complete stream this equals the encoder's total output. */
size_t gamma_b0_decoder_consumed(const gamma_b0_decoder *decoder);
/* Call after the last decode. GAMMA_B0_OK only when no byte is unread, none
 * was missing, and the last four are the encoder's own. This makes the stream
 * canonical. The decoder's interval always contains its code, so every byte
 * it drops is the byte an encoder emits for the same symbols; this check
 * covers the four it never drops. A changed stream therefore decodes to
 * different symbols or is refused here. */
gamma_b0_status gamma_b0_decoder_finish(const gamma_b0_decoder *decoder);

#endif /* GAMMA_B0_H */
