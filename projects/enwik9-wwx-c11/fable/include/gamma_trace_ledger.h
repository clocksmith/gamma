/* SPDX-License-Identifier: MIT
 * Research builds only: one residual record for every byte the model coded.
 *
 * A record is the kit's gamma_trace_rec_t: u16 cost in Q8.8 bits, the mask of
 * bits predicted below one half, and a tag whose upper nibble is the input
 * that pulled hardest on the mix and whose lower nibble is the text regime.
 * The kit's trace.mjs packs the records into a .gtrace file unchanged.
 */
#ifndef GAMMA_TRACE_LEDGER_H
#define GAMMA_TRACE_LEDGER_H

#include "gamma_b0_trace.h"
#include "gamma_codec_enc.h"

#define GAMMA_TRACE_RECORD_BYTES 4u

/* What kind of text a byte sits in: the lower nibble of a record's tag. */
typedef enum gamma_trace_regime {
    GAMMA_TRACE_REGIME_OTHER = 0,    /* control bytes and anything unplaced */
    GAMMA_TRACE_REGIME_LETTER = 1,
    GAMMA_TRACE_REGIME_SPACE = 2,    /* space, tab and line ends inside text */
    GAMMA_TRACE_REGIME_DIGIT = 3,
    GAMMA_TRACE_REGIME_MARKUP = 4,   /* from '<' to '>' */
    GAMMA_TRACE_REGIME_ENTITY = 5,   /* from '&' to ';' */
    GAMMA_TRACE_REGIME_LINK = 6,     /* inside [[ ]] */
    GAMMA_TRACE_REGIME_TEMPLATE = 7, /* inside {{ }} */
    GAMMA_TRACE_REGIME_PUNCT = 8,
    GAMMA_TRACE_REGIME_HIGH = 9,     /* bytes at or above 0x80 */
    GAMMA_TRACE_REGIME_VALUE = 10    /* between tags, outside a <text> element */
} gamma_trace_regime;

/* Record storage is borrowed from the caller. The regime fields are private
 * to src/gamma_trace.c. */
typedef struct gamma_trace_ledger {
    uint8_t *records;         /* GAMMA_TRACE_RECORD_BYTES per coded byte */
    uint8_t *coded;           /* the coded bytes themselves, one per record */
    size_t capacity;          /* records that fit */
    size_t count;             /* records written */
    uint64_t offered;         /* bytes the coder reported, whether or not they fit */
    uint64_t sum_loss_q8_8;   /* over every offered byte */
    uint64_t high_loss_bytes; /* offered bytes that cost GAMMA_LOSS_HIGH_Q8_8 or more */
    uint32_t in_tag;
    uint32_t in_text;
    uint32_t in_entity;
    uint32_t link_depth;
    uint32_t template_depth;
    uint32_t previous;
    uint32_t name_len;
    uint8_t name[8];
} gamma_trace_ledger;

/* Starts an empty ledger over `capacity` records of caller storage. */
void gamma_trace_ledger_begin(gamma_trace_ledger *ledger, uint8_t *records, uint8_t *coded,
                              size_t capacity);
/* Makes `encoder` report every byte it codes to `ledger` from now on. The
 * ledger must outlive the encoder. A run lost records if `offered` ends above
 * `count`. */
void gamma_trace_ledger_attach(gamma_trace_ledger *ledger, gamma_codec_encoder *encoder);

#endif /* GAMMA_TRACE_LEDGER_H */
