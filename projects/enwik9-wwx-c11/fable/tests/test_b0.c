/* SPDX-License-Identifier: MIT
 * B_0 round trips, exact stream lengths, refusals and untouched outputs.
 */
#include "gamma_b0.h"
#include "test_support.h"

#define SMALL_HASH_BITS 16u
#define SMALL_HISTORY_BITS 16u

typedef struct b0_fixture {
    gamma_b0_model model;
    void *storage;
    size_t storage_bytes;
} b0_fixture;

static void fixture_open(b0_fixture *fixture) {
    const gamma_b0_config config = {SMALL_HASH_BITS, SMALL_HISTORY_BITS};
    assert(gamma_b0_model_bytes(&config, &fixture->storage_bytes) == GAMMA_B0_OK);
    fixture->storage = test_storage(fixture->storage_bytes);
    assert(gamma_b0_model_init(&fixture->model, &config, fixture->storage,
                               fixture->storage_bytes) == GAMMA_B0_OK);
}

static void fixture_close(b0_fixture *fixture) {
    free(fixture->storage);
    fixture->storage = NULL;
}

/* Encodes `length` bytes in `chunk`-byte calls and returns the stream. */
static uint8_t *encode_all(const uint8_t *raw, size_t length, size_t chunk, size_t *coded_len) {
    b0_fixture fixture;
    fixture_open(&fixture);
    const size_t cap = length * GAMMA_B0_MAX_OUT_PER_BYTE + GAMMA_B0_FLUSH_BYTES;
    uint8_t *coded = malloc(cap);
    assert(coded != NULL);
    gamma_b0_encoder encoder;
    assert(gamma_b0_encoder_begin(&encoder, coded, cap) == GAMMA_B0_OK);
    for (size_t at = 0u; at < length; at += chunk) {
        const size_t part = length - at < chunk ? length - at : chunk;
        assert(gamma_b0_encode_bytes(&fixture.model, &encoder, raw + at, part) == GAMMA_B0_OK);
    }
    assert(gamma_b0_encoder_finish(&encoder) == GAMMA_B0_OK);
    assert(encoder.total_out == encoder.out_len);
    *coded_len = encoder.out_len;
    fixture_close(&fixture);
    return coded;
}

/* The stream is canonical: with any one bit of its last six bytes changed,
 * or a byte added, it no longer decodes to the input and finishes clean. The
 * archive test changes every bit of a whole archive. */
static void check_canonical(const uint8_t *coded, size_t coded_len, const uint8_t *raw,
                            size_t length) {
    uint8_t *copy = malloc(coded_len + 1u);
    uint8_t *decoded = malloc(length == 0u ? 1u : length);
    assert(copy != NULL && decoded != NULL);
    memcpy(copy, coded, coded_len);
    copy[coded_len] = 0u;
    const size_t first = coded_len > 6u ? coded_len - 6u : 0u;
    for (size_t bit = first * 8u; bit <= coded_len * 8u; ++bit) {
        const size_t changed_len = bit == coded_len * 8u ? coded_len + 1u : coded_len;
        if (bit < coded_len * 8u) {
            copy[bit / 8u] ^= (uint8_t)(1u << (bit % 8u));
        }
        b0_fixture fixture;
        fixture_open(&fixture);
        gamma_b0_decoder decoder;
        gamma_b0_status status = gamma_b0_decoder_begin(&decoder, copy, changed_len);
        if (status == GAMMA_B0_OK) {
            status = gamma_b0_decode_bytes(&fixture.model, &decoder, decoded, length);
        }
        if (status == GAMMA_B0_OK) {
            status = gamma_b0_decoder_finish(&decoder);
        }
        assert(status != GAMMA_B0_OK || (length != 0u && memcmp(decoded, raw, length) != 0));
        fixture_close(&fixture);
        if (bit < coded_len * 8u) {
            copy[bit / 8u] ^= (uint8_t)(1u << (bit % 8u));
        }
    }
    free(decoded);
    free(copy);
}

static void round_trip(const char *name, const uint8_t *raw, size_t length) {
    size_t coded_len = 0u;
    uint8_t *coded = encode_all(raw, length, length == 0u ? 1u : length, &coded_len);

    b0_fixture fixture;
    fixture_open(&fixture);
    uint8_t *decoded = malloc(length == 0u ? 1u : length);
    assert(decoded != NULL);
    gamma_b0_decoder decoder;
    assert(gamma_b0_decoder_begin(&decoder, coded, coded_len) == GAMMA_B0_OK);
    assert(gamma_b0_decode_bytes(&fixture.model, &decoder, decoded, length) == GAMMA_B0_OK);
    assert(length == 0u || memcmp(decoded, raw, length) == 0);
    /* The decoder reads exactly what the encoder wrote: no more, no less. */
    assert(gamma_b0_decoder_consumed(&decoder) == coded_len);
    assert(gamma_b0_decoder_finish(&decoder) == GAMMA_B0_OK);
    fixture_close(&fixture);
    if (length <= 70000u) {
        check_canonical(coded, coded_len, raw, length);
    }

    /* The same input codes to the same bytes, whole or in 777-byte calls. */
    size_t again_len = 0u;
    uint8_t *again = encode_all(raw, length, 777u, &again_len);
    assert(again_len == coded_len && memcmp(again, coded, coded_len) == 0);

    if (length >= 64u) {
        /* A stream cut short is refused, not decoded into something else. */
        fixture_open(&fixture);
        const size_t cut = coded_len > 5u ? coded_len - 5u : 0u;
        gamma_b0_status status = gamma_b0_decoder_begin(&decoder, coded, cut);
        if (status == GAMMA_B0_OK) {
            status = gamma_b0_decode_bytes(&fixture.model, &decoder, decoded, length);
        }
        assert(status == GAMMA_B0_ERR_INPUT_END);
        fixture_close(&fixture);
    }
    printf("  %-22s %8zu -> %8zu bytes\n", name, length, coded_len);
    (void)fflush(stdout);
    free(again);
    free(decoded);
    free(coded);
}

static void test_round_trips(void) {
    const size_t cap = 256u * 1024u;
    uint8_t *raw = calloc(cap, 1u);
    assert(raw != NULL);

    round_trip("empty", raw, 0u);
    raw[0] = 0x41u;
    round_trip("one byte", raw, 1u);
    memset(raw, 0, 4096u);
    round_trip("4096 zero bytes", raw, 4096u);
    memset(raw, 0xFF, 4096u);
    round_trip("4096 0xFF bytes", raw, 4096u);
    test_fill_random(raw, 65536u, 20270101u);
    round_trip("65536 random bytes", raw, 65536u);
    const size_t corpus = test_corpus(raw, cap, 7u);
    assert(corpus > cap / 2u);
    round_trip("generated pages", raw, corpus);
    free(raw);
}

static void test_refusals(void) {
    size_t bytes = 12345u;
    gamma_b0_config config = {11u, 16u};
    assert(gamma_b0_model_bytes(&config, &bytes) == GAMMA_B0_ERR_ARGUMENT);
    config.hash_bits = 16u;
    config.history_bits = 29u;
    assert(gamma_b0_model_bytes(&config, &bytes) == GAMMA_B0_ERR_ARGUMENT);
    assert(bytes == 12345u); /* a refused call publishes nothing */
    config.history_bits = 16u;
    assert(gamma_b0_model_bytes(NULL, &bytes) == GAMMA_B0_ERR_ARGUMENT);
    assert(gamma_b0_model_bytes(&config, NULL) == GAMMA_B0_ERR_ARGUMENT);
    assert(gamma_b0_model_bytes(&config, &bytes) == GAMMA_B0_OK && bytes != 12345u);

    unsigned char *storage = test_storage(bytes + 64u);
    gamma_b0_model model;
    memset(&model, 0x5A, sizeof(model));
    gamma_b0_model untouched;
    memcpy(&untouched, &model, sizeof(model));
    assert(gamma_b0_model_init(&model, &config, storage + 1, bytes) == GAMMA_B0_ERR_ARGUMENT);
    assert(gamma_b0_model_init(&model, &config, storage, bytes - 1u) == GAMMA_B0_ERR_STORAGE);
    assert(gamma_b0_model_init(&model, &config, NULL, bytes) == GAMMA_B0_ERR_ARGUMENT);
    assert(gamma_b0_model_init(NULL, &config, storage, bytes) == GAMMA_B0_ERR_ARGUMENT);
    assert(memcmp(&model, &untouched, sizeof(model)) == 0);
    assert(gamma_b0_model_init(&model, &config, storage, bytes) == GAMMA_B0_OK);

    /* Without room for the worst case nothing is coded and nothing moves. */
    uint8_t out[GAMMA_B0_MAX_OUT_PER_BYTE * 4u];
    const uint8_t raw[5] = {1u, 2u, 3u, 4u, 5u};
    gamma_b0_encoder encoder;
    assert(gamma_b0_encoder_begin(&encoder, out, sizeof(out)) == GAMMA_B0_OK);
    const gamma_b0_encoder before = encoder;
    assert(gamma_b0_encode_bytes(&model, &encoder, raw, 5u) == GAMMA_B0_ERR_OUTPUT_FULL);
    assert(memcmp(&encoder, &before, sizeof(encoder)) == 0);
    assert(gamma_b0_encode_bytes(&model, &encoder, raw, 4u) == GAMMA_B0_OK);
    assert(gamma_b0_encode_bytes(&model, NULL, raw, 1u) == GAMMA_B0_ERR_ARGUMENT);
    assert(gamma_b0_encode_bytes(&model, &encoder, NULL, 1u) == GAMMA_B0_ERR_ARGUMENT);

    gamma_b0_decoder decoder;
    assert(gamma_b0_decoder_begin(&decoder, out, 3u) == GAMMA_B0_ERR_INPUT_END);
    assert(gamma_b0_decoder_begin(NULL, out, 4u) == GAMMA_B0_ERR_ARGUMENT);
    free(storage);
}

/* Lengths coded at probability one half sit between model-coded bytes. */
static void test_plain_words(void) {
    const uint32_t words[4] = {0u, 1u, 0xFFFFFFFFu, 0x12345678u};
    const uint8_t text[] = "between the words";
    uint8_t out[4096];
    b0_fixture fixture;
    fixture_open(&fixture);
    gamma_b0_encoder encoder;
    assert(gamma_b0_encoder_begin(&encoder, out, sizeof(out)) == GAMMA_B0_OK);
    for (size_t i = 0u; i < 4u; ++i) {
        assert(gamma_b0_encode_u32(&encoder, words[i]) == GAMMA_B0_OK);
        assert(gamma_b0_encode_bytes(&fixture.model, &encoder, text, sizeof(text)) == GAMMA_B0_OK);
    }
    assert(gamma_b0_encoder_finish(&encoder) == GAMMA_B0_OK);
    fixture_close(&fixture);

    fixture_open(&fixture);
    gamma_b0_decoder decoder;
    assert(gamma_b0_decoder_begin(&decoder, out, encoder.out_len) == GAMMA_B0_OK);
    for (size_t i = 0u; i < 4u; ++i) {
        uint32_t word = 0xA5A5A5A5u;
        uint8_t back[sizeof(text)];
        assert(gamma_b0_decode_u32(&decoder, &word) == GAMMA_B0_OK && word == words[i]);
        assert(gamma_b0_decode_bytes(&fixture.model, &decoder, back, sizeof(back)) == GAMMA_B0_OK);
        assert(memcmp(back, text, sizeof(text)) == 0);
    }
    assert(gamma_b0_decoder_consumed(&decoder) == encoder.out_len);
    uint32_t past = 0xA5A5A5A5u;
    assert(gamma_b0_decode_u32(&decoder, &past) == GAMMA_B0_ERR_INPUT_END);
    assert(past == 0xA5A5A5A5u);
    fixture_close(&fixture);
}

int main(void) {
    puts("B_0 round trips on generated input:");
    test_round_trips();
    test_refusals();
    test_plain_words();
    puts("B_0: round trips, exact stream lengths, refusals and untouched outputs PASS");
    return 0;
}
