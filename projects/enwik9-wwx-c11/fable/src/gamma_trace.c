/* SPDX-License-Identifier: MIT
 * Residual ledger for research builds. Compiled only with
 * -DGAMMA_TRACE_RESIDUAL; a release build links none of it.
 */
#include "gamma_trace_ledger.h"

#include "gamma_trace.h"

_Static_assert(sizeof(gamma_trace_rec_t) == GAMMA_TRACE_RECORD_BYTES, "record layout");

enum { TRACE_ENTITY_MAX = 10, TRACE_NEST_MAX = 3 };

static int trace_is_letter(uint32_t byte) {
    return (byte >= 'a' && byte <= 'z') || (byte >= 'A' && byte <= 'Z');
}

static gamma_trace_regime trace_class(uint32_t byte) {
    if (byte >= 0x80u) {
        return GAMMA_TRACE_REGIME_HIGH;
    }
    if (trace_is_letter(byte)) {
        return GAMMA_TRACE_REGIME_LETTER;
    }
    if (byte >= '0' && byte <= '9') {
        return GAMMA_TRACE_REGIME_DIGIT;
    }
    if (byte == ' ' || byte == '\n' || byte == '\t' || byte == '\r') {
        return GAMMA_TRACE_REGIME_SPACE;
    }
    if (byte > ' ' && byte < 0x7Fu) {
        return GAMMA_TRACE_REGIME_PUNCT;
    }
    return GAMMA_TRACE_REGIME_OTHER;
}

/* A tag just closed: track whether the bytes that follow are article text. */
static void trace_tag_closed(gamma_trace_ledger *ledger) {
    static const uint8_t text_name[4] = {'t', 'e', 'x', 't'};
    const uint32_t closing = ledger->name_len > 0u && ledger->name[0] == '/' ? 1u : 0u;
    const uint32_t self_closed = ledger->previous == '/' ? 1u : 0u;
    if (ledger->name_len != sizeof(text_name) + closing) {
        return;
    }
    for (uint32_t i = 0u; i < sizeof(text_name); ++i) {
        if (ledger->name[closing + i] != text_name[i]) {
            return;
        }
    }
    ledger->in_text = closing == 0u && self_closed == 0u ? 1u : 0u;
    ledger->link_depth = 0u;
    ledger->template_depth = 0u;
}

/* Moves the nesting counters for a doubled bracket or brace. */
static void trace_nest(uint32_t *depth, uint32_t byte, uint32_t previous, uint32_t open,
                       uint32_t close) {
    if (byte == open && previous == open && *depth < TRACE_NEST_MAX) {
        *depth += 1u;
    } else if (byte == close && previous == close && *depth > 0u) {
        *depth -= 1u;
    }
}

/* Classifies `byte` and advances the regime state. */
static gamma_trace_regime trace_regime(gamma_trace_ledger *ledger, uint32_t byte) {
    gamma_trace_regime regime = GAMMA_TRACE_REGIME_VALUE;
    if (ledger->in_tag != 0u) {
        regime = GAMMA_TRACE_REGIME_MARKUP;
        if (byte == '>') {
            trace_tag_closed(ledger);
            ledger->in_tag = 0u;
        } else if (ledger->in_tag == 1u && ledger->name_len < sizeof(ledger->name) &&
                   (trace_is_letter(byte) || (byte == '/' && ledger->name_len == 0u))) {
            ledger->name[ledger->name_len] = (uint8_t)byte;
            ledger->name_len += 1u;
        } else {
            ledger->in_tag = 2u; /* past the name */
        }
    } else if (byte == '<') {
        regime = GAMMA_TRACE_REGIME_MARKUP;
        ledger->in_tag = 1u;
        ledger->name_len = 0u;
        ledger->in_entity = 0u;
    } else if (ledger->in_text != 0u) {
        const uint32_t was_linked = ledger->link_depth;
        const uint32_t was_templated = ledger->template_depth;
        trace_nest(&ledger->link_depth, byte, ledger->previous, '[', ']');
        trace_nest(&ledger->template_depth, byte, ledger->previous, '{', '}');
        if (byte == '&') {
            ledger->in_entity = 1u;
        }
        if (ledger->in_entity != 0u) {
            regime = GAMMA_TRACE_REGIME_ENTITY;
            ledger->in_entity = byte == ';' || ledger->in_entity > TRACE_ENTITY_MAX
                                    ? 0u
                                    : ledger->in_entity + 1u;
        } else if ((was_templated | ledger->template_depth) != 0u) {
            regime = GAMMA_TRACE_REGIME_TEMPLATE;
        } else if ((was_linked | ledger->link_depth) != 0u) {
            regime = GAMMA_TRACE_REGIME_LINK;
        } else {
            regime = trace_class(byte);
        }
    }
    ledger->previous = byte;
    return regime;
}

void gamma_trace_ledger_begin(gamma_trace_ledger *ledger, uint8_t *records, uint8_t *coded,
                              size_t capacity) {
    ledger->records = records;
    ledger->coded = coded;
    ledger->capacity = capacity;
    ledger->count = 0u;
    ledger->offered = 0u;
    ledger->sum_loss_q8_8 = 0u;
    ledger->high_loss_bytes = 0u;
    ledger->in_tag = 0u;
    ledger->in_text = 0u;
    ledger->in_entity = 0u;
    ledger->link_depth = 0u;
    ledger->template_depth = 0u;
    ledger->previous = 0u;
    ledger->name_len = 0u;
}

void gamma_trace_ledger_attach(gamma_trace_ledger *ledger, gamma_codec_encoder *encoder) {
    encoder->coder.trace = ledger;
}

void gamma_trace_ledger_commit(struct gamma_trace_ledger *ledger, const gamma_b0_trace_byte *byte,
                               uint32_t raw_byte) {
    const gamma_trace_regime regime = trace_regime(ledger, raw_byte);
    uint32_t strongest = 0u;
    for (uint32_t i = 1u; i < GAMMA_B0_INPUTS; ++i) {
        if (byte->pull[i] > byte->pull[strongest]) {
            strongest = i;
        }
    }
    ledger->offered += 1u;
    ledger->sum_loss_q8_8 += byte->loss_q8_8;
    if (byte->loss_q8_8 >= GAMMA_LOSS_HIGH_Q8_8) {
        ledger->high_loss_bytes += 1u;
    }
    if (ledger->count >= ledger->capacity) {
        return; /* the caller sees offered above count */
    }
    uint8_t *record = ledger->records + GAMMA_TRACE_RECORD_BYTES * ledger->count;
    record[0] = (uint8_t)byte->loss_q8_8;
    record[1] = (uint8_t)(byte->loss_q8_8 >> 8);
    record[2] = (uint8_t)byte->err_mask;
    record[3] = (uint8_t)((strongest << 4) | (uint32_t)regime);
    ledger->coded[ledger->count] = (uint8_t)raw_byte;
    ledger->count += 1u;
}
