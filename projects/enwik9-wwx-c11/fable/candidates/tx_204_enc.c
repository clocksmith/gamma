/* SPDX-License-Identifier: MIT
 * Transform 204, forward: moves ids and revision timestamps out of MediaWiki
 * XML into two side streams of small steps. The format is described in
 * tx_204_dec.c. Freestanding, and keeps nothing between calls.
 *
 * Only text the inverse rebuilds byte for byte is moved: an id of one to ten
 * digits with no leading zero and a value below 2^32, and a timestamp
 * YYYY-MM-DDTHH:MM:SSZ that names a real second from 1970 through 2105.
 * Everything else stays in the main stream as it is. The caller checks the
 * inverse on every block and stores the block raw if it differs.
 */
#include <stddef.h>
#include <stdint.h>
#include "gamma_tx_enc.h"

enum {
    TX204_DEPTHS = 16,
    TX204_TOKEN_BYTES = 5,
    TX204_ID_DIGITS = 10,
    TX204_STAMP_BYTES = 20,
    TX204_STAMP_EPOCH = 1136073600,
    TX204_FRAME_BYTES = 13 /* control byte, raw length and two side lengths */
};

static const uint8_t tx204_id_site[9] = {'<', 'i', 'd', '>', '<', '/', 'i', 'd', '>'};
static const uint8_t tx204_stamp_site[23] = {'<', 't', 'i', 'm', 'e', 's', 't', 'a',
                                             'm', 'p', '>', '<', '/', 't', 'i', 'm',
                                             'e', 's', 't', 'a', 'm', 'p', '>'};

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

static int tx204_put_token(tx204_writer *writer, uint64_t token) {
    uint8_t bytes[TX204_TOKEN_BYTES];
    size_t count = 0u;
    uint64_t rest = token;
    do {
        const uint8_t low = (uint8_t)(rest & 127u);
        rest >>= 7;
        bytes[count] = rest != 0u ? (uint8_t)(low | 128u) : low;
        count += 1u;
    } while (rest != 0u && count < TX204_TOKEN_BYTES);
    return rest == 0u && tx204_put(writer, bytes, count);
}

/* The token for moving from `last` to `value`; never 0. */
static uint64_t tx204_step_token(uint32_t last, uint32_t value) {
    if (value >= last) {
        return (((uint64_t)value - last) << 1) + 1u;
    }
    return ((uint64_t)last - value) << 1;
}

/* Reads `count` digits at `text`. Fails on any other byte. */
static int tx204_digits(const uint8_t *text, size_t count, uint32_t *value_out) {
    uint32_t value = 0u;
    for (size_t i = 0u; i < count; ++i) {
        if (text[i] < '0' || text[i] > '9') {
            return 0;
        }
        value = value * 10u + (uint32_t)(text[i] - '0');
    }
    *value_out = value;
    return 1;
}

/* Length of "<id>N</id>" at `here` when N is in the form the inverse writes,
 * else 0. */
static size_t tx204_id_at(const uint8_t *here, size_t left, uint32_t *value_out) {
    uint64_t value = 0u;
    size_t digits = 0u;
    while (digits < TX204_ID_DIGITS && 4u + digits < left && here[4u + digits] >= '0' &&
           here[4u + digits] <= '9') {
        value = value * 10u + (uint64_t)(here[4u + digits] - '0');
        digits += 1u;
    }
    if (digits == 0u || (digits > 1u && here[4] == '0') || value > UINT32_MAX) {
        return 0u;
    }
    if (!tx204_starts(here + 4u + digits, left - 4u - digits, tx204_id_site + 4, 5u)) {
        return 0u;
    }
    *value_out = (uint32_t)value;
    return 9u + digits;
}

/* Seconds since 1970-01-01T00:00:00Z for the stamp text at `text`, by the
 * civil-to-days conversion over 400-year eras that start on 1 March. */
static int tx204_stamp_seconds(const uint8_t *text, uint32_t *seconds_out) {
    static const uint8_t month_days[12] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    uint32_t year = 0u;
    uint32_t month = 0u;
    uint32_t day = 0u;
    uint32_t hour = 0u;
    uint32_t minute = 0u;
    uint32_t second = 0u;
    if (!tx204_digits(text, 4u, &year) || text[4] != '-' || !tx204_digits(text + 5, 2u, &month) ||
        text[7] != '-' || !tx204_digits(text + 8, 2u, &day) || text[10] != 'T' ||
        !tx204_digits(text + 11, 2u, &hour) || text[13] != ':' ||
        !tx204_digits(text + 14, 2u, &minute) || text[16] != ':' ||
        !tx204_digits(text + 17, 2u, &second) || text[19] != 'Z') {
        return 0;
    }
    if (year < 1970u || year > 2105u || month < 1u || month > 12u || hour > 23u || minute > 59u ||
        second > 59u) {
        return 0;
    }
    const uint32_t leap = (year % 4u == 0u && (year % 100u != 0u || year % 400u == 0u)) ? 1u : 0u;
    const uint32_t last_day = month_days[month - 1u] + (month == 2u ? leap : 0u);
    if (day < 1u || day > last_day) {
        return 0;
    }
    const uint32_t shifted_year = month <= 2u ? year - 1u : year;
    const uint32_t era = shifted_year / 400u;
    const uint32_t year_of_era = shifted_year - era * 400u;
    const uint32_t shifted_month = month > 2u ? month - 3u : month + 9u;
    const uint32_t day_of_year = (153u * shifted_month + 2u) / 5u + day - 1u;
    const uint32_t day_of_era =
        year_of_era * 365u + year_of_era / 4u - year_of_era / 100u + day_of_year;
    const uint32_t days = era * 146097u + day_of_era - 719468u;
    *seconds_out = days * 86400u + hour * 3600u + minute * 60u + second;
    return 1;
}

/* Spaces directly before `at` in `raw`, 0..15. */
static uint32_t tx204_depth(const uint8_t *raw, size_t at) {
    uint32_t depth = 0u;
    while (depth < TX204_DEPTHS - 1 && depth < at && raw[at - 1u - depth] == ' ') {
        depth += 1u;
    }
    return depth;
}

gamma_tx_status_t gamma_tx204_encode(const gamma_ro_span_t *raw, gamma_rw_span_t *main_out,
                                     gamma_rw_span_t *side_out, uint8_t *count, uint8_t *mode,
                                     void *scratch, size_t scratch_cap) {
    const size_t half = scratch_cap / 2u;
    if (scratch == NULL || half == 0u) {
        return GAMMA_TX_ERR_SCRATCH;
    }
    tx204_writer text = {main_out->data, main_out->cap, 0u};
    tx204_writer ids = {scratch, half, 0u};
    tx204_writer stamps = {(uint8_t *)scratch + half, half, 0u};
    uint32_t last_id[TX204_DEPTHS];
    for (uint32_t i = 0u; i < TX204_DEPTHS; ++i) {
        last_id[i] = 0u;
    }
    uint32_t last_stamp = TX204_STAMP_EPOCH;
    size_t moved = 0u;
    size_t at = 0u;
    while (at < raw->len) {
        const uint8_t *here = raw->data + at;
        const size_t left = raw->len - at;
        size_t used = 0u;
        int ok = 1;
        if (tx204_starts(here, left, tx204_id_site, 4u)) {
            uint32_t value = 0u;
            used = tx204_id_at(here, left, &value);
            if (used != 0u) {
                uint32_t *last = &last_id[tx204_depth(raw->data, at)];
                ok = tx204_put_token(&ids, tx204_step_token(*last, value));
                *last = value;
            } else if (tx204_starts(here, left, tx204_id_site, sizeof(tx204_id_site))) {
                used = sizeof(tx204_id_site);
                ok = tx204_put_token(&ids, 0u);
            }
            ok = ok && (used == 0u || tx204_put(&text, tx204_id_site, sizeof(tx204_id_site)));
        } else if (tx204_starts(here, left, tx204_stamp_site, 11u)) {
            uint32_t seconds = 0u;
            if (left >= 11u + TX204_STAMP_BYTES + 12u && tx204_stamp_seconds(here + 11, &seconds) &&
                tx204_starts(here + 11 + TX204_STAMP_BYTES, 12u, tx204_stamp_site + 11, 12u)) {
                used = 11u + TX204_STAMP_BYTES + 12u;
                ok = tx204_put_token(&stamps, tx204_step_token(last_stamp, seconds));
                last_stamp = seconds;
            } else if (tx204_starts(here, left, tx204_stamp_site, sizeof(tx204_stamp_site))) {
                used = sizeof(tx204_stamp_site);
                ok = tx204_put_token(&stamps, 0u);
            }
            ok = ok &&
                 (used == 0u || tx204_put(&text, tx204_stamp_site, sizeof(tx204_stamp_site)));
        }
        if (used == 0u) {
            used = 1u;
            ok = tx204_put(&text, here, 1u);
        } else {
            moved += 1u;
        }
        if (!ok) {
            return GAMMA_TX_PASSTHROUGH;
        }
        at += used;
    }
    if (moved == 0u || TX204_FRAME_BYTES + ids.pos + stamps.pos + text.pos >= raw->len) {
        return GAMMA_TX_PASSTHROUGH; /* nothing gained; store the block raw */
    }
    side_out[0].data = ids.data;
    side_out[0].cap = ids.cap;
    side_out[0].len = ids.pos;
    side_out[1].data = stamps.data;
    side_out[1].cap = stamps.cap;
    side_out[1].len = stamps.pos;
    main_out->len = text.pos;
    *count = 2u;
    *mode = 0u;
    return GAMMA_TX_OK;
}
