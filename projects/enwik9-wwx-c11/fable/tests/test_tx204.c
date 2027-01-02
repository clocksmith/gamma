/* SPDX-License-Identifier: MIT
 * Transform 204 through the kit's chain: which text it moves, which it must
 * leave alone, and every way a frame can lie to the inverse.
 */
#include "../candidates/tx_204.h"
#include "test_support.h"

enum { ARENA = 1 << 20, SCRATCH = 1 << 16 };

typedef struct tx_fixture {
    uint8_t *a;
    uint8_t *b;
    uint8_t *check;
    uint8_t *scratch;
    gamma_tx_full_desc_t tx;
} tx_fixture;

static void fixture_open(tx_fixture *fixture) {
    const gamma_tx_full_desc_t tx = GAMMA_TX204_ENC;
    fixture->a = test_storage(ARENA);
    fixture->b = test_storage(ARENA);
    fixture->check = test_storage(ARENA);
    fixture->scratch = test_storage(SCRATCH);
    fixture->tx = tx;
    fixture->tx.enc_scratch_bytes = SCRATCH;
}

static void fixture_close(tx_fixture *fixture) {
    free(fixture->a);
    free(fixture->b);
    free(fixture->check);
    free(fixture->scratch);
}

/* Encodes through the chain, decodes, and requires the input back. Returns
 * the frame length and whether the block was stored raw. */
static size_t round_trip(tx_fixture *fixture, const uint8_t *raw, size_t length, size_t *stored_raw) {
    const uint8_t *frame = NULL;
    const uint8_t *back = NULL;
    size_t frame_len = 0u;
    size_t back_len = 0u;
    *stored_raw = 0u;
    memcpy(fixture->a, raw, length);
    assert(gamma_tx_chain_encode_block(&fixture->tx, 1u, fixture->a, fixture->b, fixture->check,
                                       ARENA, length, fixture->scratch, SCRATCH, &frame, &frame_len,
                                       stored_raw) == GAMMA_TX_OK);
    assert(frame == fixture->b);
    assert(gamma_tx_chain_decode_block(&fixture->tx.dec, 1u, fixture->b, fixture->a, ARENA,
                                       frame_len, fixture->scratch, SCRATCH, &back,
                                       &back_len) == GAMMA_TX_OK);
    assert(back_len == length && memcmp(back, raw, length) == 0);
    return frame_len;
}

static size_t count(const uint8_t *hay, size_t length, const char *needle) {
    const size_t size = strlen(needle);
    size_t found = 0u;
    for (size_t at = 0u; at + size <= length; ++at) {
        found += memcmp(hay + at, needle, size) == 0 ? 1u : 0u;
    }
    return found;
}

/* Six ordinary sites, so the block is worth transforming, then `text`. After
 * the transform the frame must hold `moved` more empty sites than the seven
 * the padding makes, and `text` itself only when `kept` is set. */
static void expect_case(tx_fixture *fixture, const char *text, size_t moved, int kept) {
    static const char padding[] =
        "    <id>100</id>\n    <id>101</id>\n    <id>102</id>\n    <id>103</id>\n"
        "    <id>104</id>\n    <id>105</id>\n      <timestamp>2006-03-04T05:06:07Z</timestamp>\n";
    uint8_t raw[1024];
    const size_t length = (size_t)snprintf((char *)raw, sizeof(raw), "%s%s\n", padding, text);
    size_t stored_raw = 0u;
    const size_t frame_len = round_trip(fixture, raw, length, &stored_raw);
    assert(stored_raw == 0u && frame_len < length);
    const size_t sites = count(fixture->b, frame_len, "<id></id>") +
                         count(fixture->b, frame_len, "<timestamp></timestamp>");
    assert(sites == 7u + moved);
    assert((count(fixture->b, frame_len, text) != 0u) == (kept != 0));
}

static void test_what_moves(tx_fixture *fixture) {
    expect_case(fixture, "<id>0</id>", 1u, 0);
    expect_case(fixture, "<id>4294967295</id>", 1u, 0);
    expect_case(fixture, "      <id>7</id>  <id>3</id>", 2u, 0); /* a step down */
    expect_case(fixture, "                    <id>9</id>", 1u, 0); /* past 15 spaces */
    expect_case(fixture, "<timestamp>2004-02-29T23:59:59Z</timestamp>", 1u, 0);
    expect_case(fixture, "<timestamp>1970-01-01T00:00:00Z</timestamp>", 1u, 0);
    expect_case(fixture, "<timestamp>2105-12-31T23:59:59Z</timestamp>", 1u, 0);
    /* An empty site stays empty: token 0. */
    expect_case(fixture, "<id></id>", 1u, 1);
    expect_case(fixture, "<timestamp></timestamp>", 1u, 1);
    /* Text the inverse would not write the same way stays where it is. */
    expect_case(fixture, "<id>007</id>", 0u, 1);
    expect_case(fixture, "<id>4294967296</id>", 0u, 1);
    expect_case(fixture, "<id>12345678901</id>", 0u, 1);
    expect_case(fixture, "<id>12a</id>", 0u, 1);
    expect_case(fixture, "<id>12</ID>", 0u, 1);
    expect_case(fixture, "<timestamp>2005-02-29T00:00:00Z</timestamp>", 0u, 1);
    expect_case(fixture, "<timestamp>2006-13-01T00:00:00Z</timestamp>", 0u, 1);
    expect_case(fixture, "<timestamp>2006-04-31T00:00:00Z</timestamp>", 0u, 1);
    expect_case(fixture, "<timestamp>2006-01-01T24:00:00Z</timestamp>", 0u, 1);
    expect_case(fixture, "<timestamp>2006-01-01T00:00:60Z</timestamp>", 0u, 1);
    expect_case(fixture, "<timestamp>1969-12-31T23:59:59Z</timestamp>", 0u, 1);
    expect_case(fixture, "<timestamp>2106-01-01T00:00:00Z</timestamp>", 0u, 1);
    expect_case(fixture, "<timestamp>2006-01-01 00:00:00Z</timestamp>", 0u, 1);
    expect_case(fixture, "<timestamp>2006-01-01T00:00:00Z</timestamp", 0u, 1);
}

static void test_corpus_and_fallback(tx_fixture *fixture) {
    uint8_t *raw = malloc(ARENA / 2);
    assert(raw != NULL);
    size_t stored_raw = 0u;
    const size_t length = test_corpus(raw, ARENA / 2, 11u);
    const size_t frame_len = round_trip(fixture, raw, length, &stored_raw);
    assert(stored_raw == 0u && frame_len < length);
    printf("  generated pages %zu -> %zu frame bytes\n", length, frame_len);

    /* Nothing to move, or too little to pay for the frame: stored raw. */
    test_fill_random(raw, 4096u, 5u);
    assert(round_trip(fixture, raw, 4096u, &stored_raw) == 4097u && stored_raw == 1u);
    memcpy(raw, "<id>12345</id>", 14u);
    assert(round_trip(fixture, raw, 14u, &stored_raw) == 15u && stored_raw == 1u);
    assert(round_trip(fixture, raw, 1u, &stored_raw) == 2u && stored_raw == 1u);
    free(raw);
}

/* Calls the inverse directly on hand-made spans. */
static gamma_tx_status_t decode(const char *text, const uint8_t *ids, size_t ids_len,
                                const uint8_t *stamps, size_t stamps_len, uint8_t side_count,
                                uint8_t mode, uint8_t *out, size_t expected, size_t *written) {
    const gamma_ro_span_t main_in = {(const uint8_t *)text, strlen(text)};
    const gamma_ro_span_t side[2] = {{ids, ids_len}, {stamps, stamps_len}};
    return gamma_tx204_decode(&main_in, side, side_count, mode, out, expected, NULL, 0u, written);
}

static void test_lying_frames(void) {
    static const uint8_t two[] = {2u};               /* one step down */
    static const uint8_t up[] = {0xFFu, 0xFFu, 0xFFu, 0xFFu, 0x1Fu}; /* 2^32 - 1 up */
    static const uint8_t padded[] = {0x83u, 0x00u};  /* 3 with a spare byte */
    static const uint8_t six[] = {0x80u, 0x80u, 0x80u, 0x80u, 0x80u, 0x01u};
    static const uint8_t three[] = {3u};             /* one step up */
    static const uint8_t pair[] = {3u, 3u};
    uint8_t out[64];
    size_t written = 777u;
    memset(out, 0, sizeof(out));

    assert(decode("a<id></id>b", three, 1u, NULL, 0u, 2u, 0u, out, 12u, &written) == GAMMA_TX_OK);
    assert(written == 12u && memcmp(out, "a<id>1</id>b", 12u) == 0);
    written = 777u;
    assert(decode("<id></id>", up, 5u, NULL, 0u, 2u, 0u, out, 19u, &written) == GAMMA_TX_OK);
    assert(written == 19u && memcmp(out, "<id>4294967295</id>", 19u) == 0);
    written = 777u;

    /* Wrong mode or stream count. */
    assert(decode("x", NULL, 0u, NULL, 0u, 2u, 1u, out, 1u, &written) == GAMMA_TX_ERR_CORRUPT);
    assert(decode("x", NULL, 0u, NULL, 0u, 1u, 0u, out, 1u, &written) == GAMMA_TX_ERR_CORRUPT);
    /* A site with no token, and a token with no site. */
    assert(decode("<id></id>", NULL, 0u, NULL, 0u, 2u, 0u, out, 10u, &written) ==
           GAMMA_TX_ERR_CORRUPT);
    assert(decode("x", three, 1u, NULL, 0u, 2u, 0u, out, 1u, &written) == GAMMA_TX_ERR_CORRUPT);
    assert(decode("x", NULL, 0u, three, 1u, 2u, 0u, out, 1u, &written) == GAMMA_TX_ERR_CORRUPT);
    /* The token in the other stream is not this site's token. */
    assert(decode("<id></id>", NULL, 0u, three, 1u, 2u, 0u, out, 10u, &written) ==
           GAMMA_TX_ERR_CORRUPT);
    /* Padded, overlong and cut tokens. */
    assert(decode("<id></id>", padded, 2u, NULL, 0u, 2u, 0u, out, 10u, &written) ==
           GAMMA_TX_ERR_CORRUPT);
    assert(decode("<id></id>", six, 6u, NULL, 0u, 2u, 0u, out, 10u, &written) ==
           GAMMA_TX_ERR_CORRUPT);
    assert(decode("<id></id>", up, 4u, NULL, 0u, 2u, 0u, out, 10u, &written) ==
           GAMMA_TX_ERR_CORRUPT);
    /* Steps that leave 0..2^32-1. */
    assert(decode("<id></id>", two, 1u, NULL, 0u, 2u, 0u, out, 10u, &written) ==
           GAMMA_TX_ERR_CORRUPT);
    assert(decode("<id></id><id></id>", (const uint8_t[]){3u, 0xFFu, 0xFFu, 0xFFu, 0xFFu, 0x1Fu},
                  6u, NULL, 0u, 2u, 0u, out, 30u, &written) == GAMMA_TX_ERR_CORRUPT);
    /* The raw length in the frame is wrong in either direction. */
    assert(decode("a<id></id>b", three, 1u, NULL, 0u, 2u, 0u, out, 11u, &written) ==
           GAMMA_TX_ERR_CORRUPT);
    memset(out, 0, sizeof(out));
    assert(decode("a<id></id>b", three, 1u, NULL, 0u, 2u, 0u, out, 13u, &written) ==
           GAMMA_TX_ERR_TRUNCATED);
    assert(out[11] == 'b' && out[12] == 0u); /* nothing written past the real text */
    /* Two sites share a depth only when the spaces before them match. */
    assert(decode("<id></id> <id></id>", pair, 2u, NULL, 0u, 2u, 0u, out, 21u, &written) ==
           GAMMA_TX_OK);
    assert(memcmp(out, "<id>1</id> <id>1</id>", 21u) == 0);
    assert(decode("<id></id><id></id>", pair, 2u, NULL, 0u, 2u, 0u, out, 20u, &written) ==
           GAMMA_TX_OK);
    assert(memcmp(out, "<id>1</id><id>2</id>", 20u) == 0);
    written = 777u;
    assert(decode("<id></id>", two, 1u, NULL, 0u, 2u, 0u, out, 10u, &written) ==
           GAMMA_TX_ERR_CORRUPT);
    assert(written == 777u);     /* a refused frame publishes no length */
}

/* Damaged frames never crash the inverse and never report a wrong length. */
static void test_damage(tx_fixture *fixture) {
    uint8_t *raw = malloc(8192u);
    uint8_t *frame = malloc(8192u);
    assert(raw != NULL && frame != NULL);
    size_t stored_raw = 0u;
    const size_t length = test_corpus(raw, 8192u, 3u);
    const size_t frame_len = round_trip(fixture, raw, length, &stored_raw);
    assert(stored_raw == 0u);
    memcpy(frame, fixture->b, frame_len);
    uint32_t state = 99u;
    size_t refused = 0u;
    for (uint32_t round = 0u; round < 4000u; ++round) {
        const uint8_t *back = NULL;
        size_t back_len = 0u;
        memcpy(fixture->b, frame, frame_len);
        const size_t at = test_random(&state) % frame_len;
        fixture->b[at] ^= (uint8_t)(1u << (test_random(&state) % 8u));
        const size_t cut = round % 4u == 0u ? test_random(&state) % frame_len : frame_len;
        const gamma_tx_status_t status = gamma_tx_chain_decode_block(
            &fixture->tx.dec, 1u, fixture->b, fixture->a, ARENA, cut, fixture->scratch, SCRATCH,
            &back, &back_len);
        if (status != GAMMA_TX_OK) {
            refused += 1u;
        } else {
            assert(back_len <= ARENA);
        }
    }
    assert(refused > 0u);
    printf("  4000 damaged frames: %zu refused, none crashed\n", refused);
    free(frame);
    free(raw);
}

int main(void) {
    tx_fixture fixture;
    fixture_open(&fixture);
    puts("transform 204:");
    test_what_moves(&fixture);
    test_corpus_and_fallback(&fixture);
    test_lying_frames();
    test_damage(&fixture);
    fixture_close(&fixture);
    puts("transform 204: moves, refusals, raw fallback and damaged frames PASS");
    return 0;
}
