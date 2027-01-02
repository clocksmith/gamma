/* SPDX-License-Identifier: MIT
 * B_0 binary arithmetic coder over a 32-bit interval [low, high].
 *
 * Each bit splits the interval in proportion to its 12-bit probability and
 * keeps one side. Leading bytes that low and high share are final and leave
 * the interval. After at most four such bytes low is 0 and high is all ones,
 * so one bit emits at most four bytes: the bound behind
 * GAMMA_B0_MAX_OUT_PER_BYTE. Entering a bit, low and high differ in their top
 * byte, so the interval is never empty.
 */
#include "gamma_b0.h"
#include "gamma_b0_trace.h"
#include "gamma_tables.h"

#define CODER_TOP_MASK 0xFF000000u
#define CODER_HALF (GAMMA_PROB_ONE / 2u)

/* The point below which the next bit is a 1. `p1` is 1..4095. */
static uint32_t coder_split(uint32_t low, uint32_t high, uint32_t p1) {
    const uint32_t range = high - low;
    const uint32_t whole = (range >> GAMMA_PROB_BITS) * p1;
    const uint32_t part = ((range & (GAMMA_PROB_ONE - 1u)) * p1) >> GAMMA_PROB_BITS;
    return low + whole + part;
}

/* The caller has proved room for four bytes per coded bit. */
static void encoder_bit(gamma_b0_encoder *encoder, uint32_t bit, uint32_t p1) {
    const uint32_t split = coder_split(encoder->low, encoder->high, p1);
    if (bit != 0u) {
        encoder->high = split;
    } else {
        encoder->low = split + 1u;
    }
    while (((encoder->low ^ encoder->high) & CODER_TOP_MASK) == 0u) {
        encoder->out[encoder->out_len] = (uint8_t)(encoder->high >> 24);
        encoder->out_len += 1u;
        encoder->total_out += 1u;
        encoder->low <<= 8;
        encoder->high = (encoder->high << 8) | 255u;
    }
}

static uint32_t decoder_next_byte(gamma_b0_decoder *decoder) {
    if (decoder->in_pos >= decoder->in_len) {
        decoder->ran_out = 1u;
        return 0u;
    }
    const uint32_t byte = decoder->in[decoder->in_pos];
    decoder->in_pos += 1u;
    return byte;
}

static uint32_t decoder_bit(gamma_b0_decoder *decoder, uint32_t p1) {
    const uint32_t split = coder_split(decoder->low, decoder->high, p1);
    const uint32_t bit = decoder->code <= split ? 1u : 0u;
    if (bit != 0u) {
        decoder->high = split;
    } else {
        decoder->low = split + 1u;
    }
    while (((decoder->low ^ decoder->high) & CODER_TOP_MASK) == 0u) {
        const uint32_t byte = decoder_next_byte(decoder);
        decoder->low <<= 8;
        decoder->high = (decoder->high << 8) | 255u;
        decoder->code = (decoder->code << 8) | byte;
    }
    return bit;
}

static size_t encoder_room(const gamma_b0_encoder *encoder) {
    return encoder->out_cap - encoder->out_len;
}

gamma_b0_status gamma_b0_encoder_begin(gamma_b0_encoder *encoder, uint8_t *out, size_t out_cap) {
    if (encoder == NULL || out == NULL) {
        return GAMMA_B0_ERR_ARGUMENT;
    }
    encoder->out = out;
    encoder->out_cap = out_cap;
    encoder->out_len = 0u;
    encoder->total_out = 0u;
    encoder->low = 0u;
    encoder->high = 0xFFFFFFFFu;
    encoder->trace = NULL;
    return GAMMA_B0_OK;
}

gamma_b0_status gamma_b0_encode_bytes(gamma_b0_model *model, gamma_b0_encoder *encoder,
                                      const uint8_t *source, size_t length) {
    if (model == NULL || encoder == NULL || (source == NULL && length != 0u)) {
        return GAMMA_B0_ERR_ARGUMENT;
    }
    if (encoder->out_len > encoder->out_cap) {
        return GAMMA_B0_ERR_ARGUMENT;
    }
    if (length > encoder_room(encoder) / GAMMA_B0_MAX_OUT_PER_BYTE) {
        return GAMMA_B0_ERR_OUTPUT_FULL;
    }
    for (size_t i = 0u; i < length; ++i) {
        const uint32_t byte = source[i];
        gamma_b0_trace_byte cost = {0u, 0u, {0u}};
        for (uint32_t bit_index = 8u; bit_index-- > 0u;) {
            const uint32_t bit = (byte >> bit_index) & 1u;
            const uint32_t p1 = gamma_b0_predict(model);
            gamma_b0_trace_bit(&cost, model, bit_index, bit, p1);
            encoder_bit(encoder, bit, p1);
            gamma_b0_update(model, bit);
        }
        gamma_b0_trace_byte_end(encoder->trace, &cost, byte);
    }
    return GAMMA_B0_OK;
}

gamma_b0_status gamma_b0_encode_u32(gamma_b0_encoder *encoder, uint32_t value) {
    if (encoder == NULL || encoder->out_len > encoder->out_cap) {
        return GAMMA_B0_ERR_ARGUMENT;
    }
    if (encoder_room(encoder) < 4u * GAMMA_B0_MAX_OUT_PER_BYTE) {
        return GAMMA_B0_ERR_OUTPUT_FULL;
    }
    for (uint32_t bit_index = 32u; bit_index-- > 0u;) {
        encoder_bit(encoder, (value >> bit_index) & 1u, CODER_HALF);
    }
    return GAMMA_B0_OK;
}

gamma_b0_status gamma_b0_encoder_finish(gamma_b0_encoder *encoder) {
    if (encoder == NULL || encoder->out_len > encoder->out_cap) {
        return GAMMA_B0_ERR_ARGUMENT;
    }
    if (encoder_room(encoder) < GAMMA_B0_FLUSH_BYTES) {
        return GAMMA_B0_ERR_OUTPUT_FULL;
    }
    /* Any value in [low, high] names the interval; low is one. */
    for (uint32_t shift = 32u; shift > 0u; shift -= 8u) {
        encoder->out[encoder->out_len] = (uint8_t)(encoder->low >> (shift - 8u));
        encoder->out_len += 1u;
        encoder->total_out += 1u;
    }
    return GAMMA_B0_OK;
}

gamma_b0_status gamma_b0_decoder_begin(gamma_b0_decoder *decoder, const uint8_t *in, size_t in_len) {
    if (decoder == NULL || (in == NULL && in_len != 0u)) {
        return GAMMA_B0_ERR_ARGUMENT;
    }
    decoder->in = in;
    decoder->in_len = in_len;
    decoder->in_pos = 0u;
    decoder->low = 0u;
    decoder->high = 0xFFFFFFFFu;
    decoder->code = 0u;
    decoder->ran_out = 0u;
    for (uint32_t i = 0u; i < GAMMA_B0_FLUSH_BYTES; ++i) {
        const uint32_t byte = decoder_next_byte(decoder);
        decoder->code = (decoder->code << 8) | byte;
    }
    return decoder->ran_out != 0u ? GAMMA_B0_ERR_INPUT_END : GAMMA_B0_OK;
}

gamma_b0_status gamma_b0_decode_bytes(gamma_b0_model *model, gamma_b0_decoder *decoder,
                                      uint8_t *out, size_t length) {
    if (model == NULL || decoder == NULL || (out == NULL && length != 0u)) {
        return GAMMA_B0_ERR_ARGUMENT;
    }
    for (size_t i = 0u; i < length; ++i) {
        uint32_t byte = 0u;
        for (uint32_t bit_index = 0u; bit_index < 8u; ++bit_index) {
            const uint32_t p1 = gamma_b0_predict(model);
            const uint32_t bit = decoder_bit(decoder, p1);
            gamma_b0_update(model, bit);
            byte = (byte << 1) | bit;
        }
        out[i] = (uint8_t)byte;
        if (decoder->ran_out != 0u) {
            return GAMMA_B0_ERR_INPUT_END;
        }
    }
    return GAMMA_B0_OK;
}

gamma_b0_status gamma_b0_decode_u32(gamma_b0_decoder *decoder, uint32_t *value_out) {
    if (decoder == NULL || value_out == NULL) {
        return GAMMA_B0_ERR_ARGUMENT;
    }
    uint32_t value = 0u;
    for (uint32_t bit_index = 0u; bit_index < 32u; ++bit_index) {
        value = (value << 1) | decoder_bit(decoder, CODER_HALF);
    }
    if (decoder->ran_out != 0u) {
        return GAMMA_B0_ERR_INPUT_END;
    }
    *value_out = value;
    return GAMMA_B0_OK;
}

size_t gamma_b0_decoder_consumed(const gamma_b0_decoder *decoder) {
    return decoder != NULL ? decoder->in_pos : 0u;
}

gamma_b0_status gamma_b0_decoder_finish(const gamma_b0_decoder *decoder) {
    if (decoder == NULL) {
        return GAMMA_B0_ERR_ARGUMENT;
    }
    if (decoder->ran_out != 0u) {
        return GAMMA_B0_ERR_INPUT_END;
    }
    /* The encoder ends with the four bytes of its low bound, and the decoder
     * holds the last four bytes it read. */
    if (decoder->in_pos != decoder->in_len || decoder->code != decoder->low) {
        return GAMMA_B0_ERR_CORRUPT;
    }
    return GAMMA_B0_OK;
}
