/* SPDX-License-Identifier: MIT
 * Research build only: the ledger records every coded byte, changes no coded
 * byte, accounts for the stream's length, and tags text by where it sits.
 */
#include "../candidates/tx_204.h"
#include "gamma_trace.h"
#include "gamma_trace_ledger.h"
#include "test_support.h"

enum { SMALL_BITS = 16, BLOCK = 64 * 1024, CORPUS = 160 * 1024 };

typedef struct traced {
    grow archive;
    gamma_trace_ledger ledger;
    gamma_codec_totals totals;
    uint8_t *records;
    uint8_t *coded;
} traced;

/* Encodes `raw`; with `capacity` above zero a ledger of that size listens. */
static void run(traced *out, const uint8_t *raw, size_t length, size_t stage_count,
                size_t capacity) {
    const gamma_tx_full_desc_t stack[1] = {GAMMA_TX204_ENC};
    const gamma_codec_config config = {{SMALL_BITS, SMALL_BITS}, BLOCK};
    out->archive = grow_open();
    const gamma_codec_sink sink = {grow_write, &out->archive};
    size_t bytes = 0u;
    assert(gamma_codec_encoder_bytes(&config, stack, stage_count, &bytes) == GAMMA_CODEC_OK);
    void *storage = test_storage(bytes);
    gamma_codec_encoder encoder;
    assert(gamma_codec_encoder_init(&encoder, &config, stack, stage_count, storage, bytes, sink) ==
           GAMMA_CODEC_OK);
    out->records = malloc(capacity * GAMMA_TRACE_RECORD_BYTES + 1u);
    out->coded = malloc(capacity + 1u);
    assert(out->records != NULL && out->coded != NULL);
    out->records[capacity * GAMMA_TRACE_RECORD_BYTES] = 0xA5u;
    out->coded[capacity] = 0xA5u;
    gamma_trace_ledger_begin(&out->ledger, out->records, out->coded, capacity);
    if (capacity != 0u) {
        gamma_trace_ledger_attach(&out->ledger, &encoder);
    }
    for (size_t at = 0u; at < length;) {
        const size_t size = gamma_codec_block_size(raw + at, length - at, BLOCK);
        assert(gamma_codec_encode_block(&encoder, raw + at, size) == GAMMA_CODEC_OK);
        at += size;
    }
    assert(gamma_codec_encoder_finish(&encoder, &out->totals) == GAMMA_CODEC_OK);
    /* Nothing was written past the storage the ledger was given. */
    assert(out->records[capacity * GAMMA_TRACE_RECORD_BYTES] == 0xA5u);
    assert(out->coded[capacity] == 0xA5u);
    free(storage);
}

static void done(traced *out) {
    free(out->archive.data);
    free(out->records);
    free(out->coded);
}

static uint32_t regime_at(const traced *out, size_t at) {
    return out->records[GAMMA_TRACE_RECORD_BYTES * at + 3u] & 15u;
}

static size_t find(const uint8_t *hay, size_t length, const char *needle) {
    const size_t size = strlen(needle);
    for (size_t at = 0u; at + size <= length; ++at) {
        if (memcmp(hay + at, needle, size) == 0) {
            return at;
        }
    }
    assert(!"needle is in the generated pages");
    return 0u;
}

int main(void) {
    uint8_t *raw = malloc(CORPUS);
    assert(raw != NULL);
    const size_t length = test_corpus(raw, CORPUS, 7u);
    traced quiet;
    traced loud;
    run(&quiet, raw, length, 0u, 0u);
    run(&loud, raw, length, 0u, length);

    /* Listening changes no coded byte, and every coded byte is recorded. */
    assert(quiet.ledger.offered == 0u);
    assert(loud.archive.len == quiet.archive.len);
    assert(memcmp(loud.archive.data, quiet.archive.data, quiet.archive.len) == 0);
    assert(loud.ledger.count == length && loud.ledger.offered == length);
    assert(memcmp(loud.coded, raw, length) == 0);

    /* The records add up to the ledger's totals, and to the stream: what the
     * model was charged, plus four bytes each for the block cap, every frame
     * length and the end marker, plus the coder's last four, is the stream's
     * length to within 1 part in 500. */
    uint64_t sum = 0u;
    uint64_t high = 0u;
    for (size_t i = 0u; i < length; ++i) {
        const uint32_t loss = (uint32_t)loud.records[4u * i] | ((uint32_t)loud.records[4u * i + 1u] << 8);
        assert(loss <= 8u * 3072u && (loud.records[4u * i + 3u] >> 4) < GAMMA_B0_INPUTS);
        sum += loss;
        high += loss >= GAMMA_LOSS_HIGH_Q8_8 ? 1u : 0u;
    }
    assert(sum == loud.ledger.sum_loss_q8_8 && high == loud.ledger.high_loss_bytes);
    const uint64_t stream = loud.archive.len - GAMMA_CODEC_HEADER_BYTES - GAMMA_CODEC_TRAILER_BYTES;
    const uint64_t framing = 4u * (loud.totals.blocks + 2u) + GAMMA_B0_FLUSH_BYTES;
    const uint64_t charged = sum / 2048u + framing;
    const uint64_t gap = charged > stream ? charged - stream : stream - charged;
    printf("  charged %llu bytes, stream %llu bytes, %llu of %zu bytes cost 3 bits or more\n",
           (unsigned long long)charged, (unsigned long long)stream, (unsigned long long)high, length);
    assert(gap <= stream / 500u + 8u);

    /* Tags follow the text: markup, values between tags, prose, links and
     * templates. */
    const size_t id = find(raw, length, "    <id>");
    assert(regime_at(&loud, id) == GAMMA_TRACE_REGIME_VALUE);      /* indentation */
    assert(regime_at(&loud, id + 4u) == GAMMA_TRACE_REGIME_MARKUP); /* '<' */
    assert(regime_at(&loud, id + 7u) == GAMMA_TRACE_REGIME_MARKUP); /* '>' */
    assert(regime_at(&loud, id + 8u) == GAMMA_TRACE_REGIME_VALUE);  /* first digit */
    const size_t text = find(raw, length, "preserve\">'''");
    assert(regime_at(&loud, text + 10u) == GAMMA_TRACE_REGIME_PUNCT);
    assert(regime_at(&loud, text + 13u) == GAMMA_TRACE_REGIME_LETTER);
    const size_t link = find(raw + text, length - text, "[[") + text;
    assert(regime_at(&loud, link + 2u) == GAMMA_TRACE_REGIME_LINK);
    const size_t call = find(raw + text, length - text, "{{") + text;
    assert(regime_at(&loud, call + 2u) == GAMMA_TRACE_REGIME_TEMPLATE);
    const size_t close = find(raw + text, length - text, "</text>\n") + text;
    assert(regime_at(&loud, close + 2u) == GAMMA_TRACE_REGIME_MARKUP);
    assert(regime_at(&loud, close + 7u) == GAMMA_TRACE_REGIME_VALUE);

    /* A ledger that is too small says so and stays inside its storage. */
    traced tight;
    run(&tight, raw, length, 0u, 100u);
    assert(tight.ledger.count == 100u && tight.ledger.offered == length);
    assert(tight.ledger.sum_loss_q8_8 == sum);
    assert(memcmp(tight.records, loud.records, 100u * GAMMA_TRACE_RECORD_BYTES) == 0);

    /* With the transform the model codes frames, not the input. */
    traced moved;
    run(&moved, raw, length, 1u, length);
    assert(moved.totals.fallback_blocks[0] == 0u);
    assert(moved.ledger.count == moved.ledger.offered && moved.ledger.count < length);
    assert(moved.coded[0] == 4u); /* control byte: two side streams, mode 0 */

    done(&moved);
    done(&tight);
    done(&loud);
    done(&quiet);
    free(raw);
    puts("trace: same coded bytes, full records, conserved cost and regime tags PASS");
    return 0;
}
