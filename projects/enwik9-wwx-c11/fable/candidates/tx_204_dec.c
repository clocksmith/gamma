/* SPDX-License-Identifier: MIT
 * Transform 204, inverse: puts ids and revision timestamps back into
 * MediaWiki XML. Freestanding, and keeps nothing between calls.
 *
 * In the main stream every "<id></id>" and "<timestamp></timestamp>" is a
 * site. Side stream 0 holds one token per id site and side stream 1 one per
 * timestamp site, in order. A token is a little-endian base-128 number in its
 * shortest form, at most five bytes. Token 0 leaves the site empty. Any other
 * token t carries a signed step s: t - 1 is 2s for s at or above zero and
 * -2s - 1 below. An id is the last id written at the same run of spaces
 * before "<id>" (0..15) plus s, starting from 0. A timestamp is the last one
 * written plus s seconds, starting from 2006-01-01T00:00:00Z. Neither pattern
 * overlaps itself or the other, so a left-to-right scan finds each site once.
 */
#include <stddef.h>
#include <stdint.h>
#include "gamma_tx_abi.h"

enum {
    TX204_DEPTHS = 16,
    TX204_TOKEN_BYTES = 5,
    TX204_ID_DIGITS = 10,
    TX204_STAMP_BYTES = 20,
    TX204_STAMP_EPOCH = 1136073600
};

static const uint8_t tx204_id_site[9] = {'<', 'i', 'd', '>', '<', '/', 'i', 'd', '>'};
static const uint8_t tx204_stamp_site[23] = {'<', 't', 'i', 'm', 'e', 's', 't', 'a',
                                             'm', 'p', '>', '<', '/', 't', 'i', 'm',
                                             'e', 's', 't', 'a', 'm', 'p', '>'};

typedef struct tx204_reader {
    const uint8_t *data;
    size_t len;
    size_t pos;
} tx204_reader;

typedef struct tx204_writer {
    uint8_t *data;
    size_t cap;
    size_t pos;
} tx204_writer;

static int tx204_starts(const uint8_t *here, size_t left, const uint8_t *pattern, size_t length) {
    if (left < length) {
        return 0;
    }
    for (size_t i = 0u; i < length; ++i) {
        if (here[i] != pattern[i]) {
            return 0;
        }
    }
    return 1;
}

static int tx204_put(tx204_writer *writer, const uint8_t *data, size_t length) {
    if (length > writer->cap - writer->pos) {
        return 0;
    }
    gamma_copy_bytes(writer->data + writer->pos, data, length);
    writer->pos += length;
    return 1;
}

/* Reads one token. Fails on a short stream, a sixth byte or a padded form. */
static int tx204_token(tx204_reader *reader, uint64_t *token_out) {
    uint64_t token = 0u;
    for (uint32_t i = 0u; i < TX204_TOKEN_BYTES; ++i) {
        if (reader->pos >= reader->len) {
            return 0;
        }
        const uint32_t byte = reader->data[reader->pos];
        reader->pos += 1u;
        token |= (uint64_t)(byte & 127u) << (7u * i);
        if ((byte & 128u) == 0u) {
            if (i > 0u && byte == 0u) {
                return 0;
            }
            *token_out = token;
            return 1;
        }
    }
    return 0;
}

/* Applies a nonzero token's step to `last`. Fails outside 0..2^32-1. */
static int tx204_step(uint64_t token, uint32_t last, uint32_t *value_out) {
    const uint64_t coded = token - 1u;
    const uint64_t size = (coded + 1u) >> 1;
    uint64_t value = 0u;
    if ((coded & 1u) == 0u) {
        value = (uint64_t)last + size;
        if (value > UINT32_MAX) {
            return 0;
        }
    } else {
        if (size > last) {
            return 0;
        }
        value = (uint64_t)last - size;
    }
    *value_out = (uint32_t)value;
    return 1;
}

static int tx204_put_id(tx204_writer *writer, uint32_t value) {
    uint8_t digits[TX204_ID_DIGITS];
    size_t first = TX204_ID_DIGITS;
    uint32_t rest = value;
    do {
        first -= 1u;
        digits[first] = (uint8_t)('0' + rest % 10u);
        rest /= 10u;
    } while (rest != 0u);
    return tx204_put(writer, tx204_id_site, 4u) &&
           tx204_put(writer, digits + first, TX204_ID_DIGITS - first) &&
           tx204_put(writer, tx204_id_site + 4, 5u);
}

static void tx204_two(uint8_t *out, uint32_t value) {
    out[0] = (uint8_t)('0' + value / 10u);
    out[1] = (uint8_t)('0' + value % 10u);
}

/* Writes seconds since 1970-01-01T00:00:00Z as YYYY-MM-DDTHH:MM:SSZ. The
 * date steps are the days-to-civil conversion over 400-year eras that start
 * on 1 March, so a leap day is the last day of its year. */
static int tx204_put_stamp(tx204_writer *writer, uint32_t seconds) {
    const uint32_t days = seconds / 86400u;
    const uint32_t in_day = seconds % 86400u;
    const uint32_t shifted = days + 719468u;
    const uint32_t era = shifted / 146097u;
    const uint32_t day_of_era = shifted - era * 146097u;
    const uint32_t year_of_era =
        (day_of_era - day_of_era / 1460u + day_of_era / 36524u - day_of_era / 146096u) / 365u;
    const uint32_t day_of_year =
        day_of_era - (365u * year_of_era + year_of_era / 4u - year_of_era / 100u);
    const uint32_t shifted_month = (5u * day_of_year + 2u) / 153u;
    const uint32_t day = day_of_year - (153u * shifted_month + 2u) / 5u + 1u;
    const uint32_t month = shifted_month < 10u ? shifted_month + 3u : shifted_month - 9u;
    const uint32_t year = year_of_era + era * 400u + (month <= 2u ? 1u : 0u);
    uint8_t text[TX204_STAMP_BYTES];
    tx204_two(text, year / 100u);
    tx204_two(text + 2, year % 100u);
    text[4] = '-';
    tx204_two(text + 5, month);
    text[7] = '-';
    tx204_two(text + 8, day);
    text[10] = 'T';
    tx204_two(text + 11, in_day / 3600u);
    text[13] = ':';
    tx204_two(text + 14, in_day / 60u % 60u);
    text[16] = ':';
    tx204_two(text + 17, in_day % 60u);
    text[19] = 'Z';
    return tx204_put(writer, tx204_stamp_site, 11u) && tx204_put(writer, text, sizeof(text)) &&
           tx204_put(writer, tx204_stamp_site + 11, 12u);
}

/* Spaces directly before the write position, 0..15. */
static uint32_t tx204_depth(const tx204_writer *writer) {
    uint32_t depth = 0u;
    while (depth < TX204_DEPTHS - 1 && depth < writer->pos &&
           writer->data[writer->pos - 1u - depth] == ' ') {
        depth += 1u;
    }
    return depth;
}

gamma_tx_status_t gamma_tx204_decode(const gamma_ro_span_t *main_in, const gamma_ro_span_t *side_in,
                                     uint8_t side_count, uint8_t mode, uint8_t *out,
                                     size_t expected, void *scratch, size_t scratch_cap,
                                     size_t *written) {
    (void)scratch;
    (void)scratch_cap;
    if (mode != 0u || side_count != 2u) {
        return GAMMA_TX_ERR_CORRUPT;
    }
    tx204_reader ids = {side_in[0].data, side_in[0].len, 0u};
    tx204_reader stamps = {side_in[1].data, side_in[1].len, 0u};
    tx204_writer writer = {out, expected, 0u};
    uint32_t last_id[TX204_DEPTHS];
    for (uint32_t i = 0u; i < TX204_DEPTHS; ++i) {
        last_id[i] = 0u;
    }
    uint32_t last_stamp = TX204_STAMP_EPOCH;
    size_t at = 0u;
    while (at < main_in->len) {
        const uint8_t *here = main_in->data + at;
        const size_t left = main_in->len - at;
        const int id_site = tx204_starts(here, left, tx204_id_site, sizeof(tx204_id_site));
        const int stamp_site = tx204_starts(here, left, tx204_stamp_site, sizeof(tx204_stamp_site));
        if (!id_site && !stamp_site) {
            if (!tx204_put(&writer, here, 1u)) {
                return GAMMA_TX_ERR_CORRUPT;
            }
            at += 1u;
            continue;
        }
        const size_t site_len = id_site ? sizeof(tx204_id_site) : sizeof(tx204_stamp_site);
        uint64_t token = 0u;
        if (!tx204_token(id_site ? &ids : &stamps, &token)) {
            return GAMMA_TX_ERR_CORRUPT;
        }
        int ok = 0;
        if (token == 0u) {
            ok = tx204_put(&writer, here, site_len);
        } else if (id_site) {
            uint32_t *last = &last_id[tx204_depth(&writer)];
            ok = tx204_step(token, *last, last) && tx204_put_id(&writer, *last);
        } else {
            ok = tx204_step(token, last_stamp, &last_stamp) && tx204_put_stamp(&writer, last_stamp);
        }
        if (!ok) {
            return GAMMA_TX_ERR_CORRUPT;
        }
        at += site_len;
    }
    if (ids.pos != ids.len || stamps.pos != stamps.len) {
        return GAMMA_TX_ERR_CORRUPT;
    }
    if (writer.pos != expected) {
        return GAMMA_TX_ERR_TRUNCATED;
    }
    *written = writer.pos;
    return GAMMA_TX_OK;
}
