/* SPDX-License-Identifier: MIT
 * The archive: round trips with and without the transform, block cuts, and
 * every refusal a damaged or foreign archive must get.
 */
#include "../candidates/tx_204.h"
#include "gamma_codec_enc.h"
#include "test_support.h"

enum { SMALL_BITS = 16, BLOCK = 64 * 1024 };

static gamma_codec_status encode(const uint8_t *raw, size_t length, uint32_t block_cap,
                                 size_t stage_count, grow *archive, gamma_codec_totals *totals) {
    const gamma_tx_full_desc_t stack[1] = {GAMMA_TX204_ENC};
    const gamma_codec_config config = {{SMALL_BITS, SMALL_BITS}, block_cap};
    const gamma_codec_sink sink = {grow_write, archive};
    size_t bytes = 0u;
    assert(gamma_codec_encoder_bytes(&config, stack, stage_count, &bytes) == GAMMA_CODEC_OK);
    void *storage = test_storage(bytes);
    gamma_codec_encoder encoder;
    gamma_codec_status status =
        gamma_codec_encoder_init(&encoder, &config, stack, stage_count, storage, bytes, sink);
    for (size_t at = 0u; status == GAMMA_CODEC_OK && at < length;) {
        const size_t size = gamma_codec_block_size(raw + at, length - at, block_cap);
        status = gamma_codec_encode_block(&encoder, raw + at, size);
        at += size;
    }
    if (status == GAMMA_CODEC_OK) {
        status = gamma_codec_encoder_finish(&encoder, totals);
    } else {
        /* A failed encoder stays shut. */
        assert(gamma_codec_encode_block(&encoder, raw, 1u) == GAMMA_CODEC_ERR_ARGUMENT);
        assert(gamma_codec_encoder_finish(&encoder, totals) == GAMMA_CODEC_ERR_ARGUMENT);
    }
    free(storage);
    return status;
}

static gamma_codec_status decode(const uint8_t *archive, size_t archive_len, size_t known_count,
                                 grow *raw, gamma_codec_totals *totals) {
    const gamma_tx_dec_desc_t known[1] = {GAMMA_TX204_DEC};
    const gamma_codec_sink sink = {grow_write, raw};
    gamma_codec_header header;
    size_t header_len = 0u;
    size_t bytes = 0u;
    gamma_codec_status status = gamma_codec_header_read(archive, archive_len, &header, &header_len);
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    status = gamma_codec_decoder_bytes(&header, known, known_count, &bytes);
    if (status != GAMMA_CODEC_OK) {
        return status;
    }
    void *storage = test_storage(bytes);
    status = gamma_codec_decode(archive, archive_len, known, known_count, storage, bytes, sink,
                                totals);
    free(storage);
    return status;
}

/* Returns the archive length and, in `*wrote_out`, the encoder's totals. */
static size_t round_trip(const char *name, const uint8_t *raw, size_t length, size_t stage_count,
                         gamma_codec_totals *wrote_out) {
    grow archive = grow_open();
    grow again = grow_open();
    grow back = grow_open();
    gamma_codec_totals wrote;
    gamma_codec_totals read;
    assert(encode(raw, length, BLOCK, stage_count, &archive, &wrote) == GAMMA_CODEC_OK);
    assert(wrote.raw_bytes == length && wrote.archive_bytes == archive.len);
    assert(decode(archive.data, archive.len, 1u, &back, &read) == GAMMA_CODEC_OK);
    assert(back.len == length && (length == 0u || memcmp(back.data, raw, length) == 0));
    assert(read.raw_bytes == length && read.blocks == wrote.blocks);
    assert(memcmp(read.raw_sha256, wrote.raw_sha256, GAMMA_SHA256_BYTES) == 0);
    /* The same input and settings give the same archive. */
    assert(encode(raw, length, BLOCK, stage_count, &again, &wrote) == GAMMA_CODEC_OK);
    assert(again.len == archive.len && memcmp(again.data, archive.data, archive.len) == 0);
    printf("  %-30s %8zu -> %8zu bytes, %llu blocks, %llu stored raw\n", name, length, archive.len,
           (unsigned long long)wrote.blocks, (unsigned long long)wrote.fallback_blocks[0]);
    *wrote_out = wrote;
    const size_t archive_len = archive.len;
    free(archive.data);
    free(again.data);
    free(back.data);
    return archive_len;
}

static void test_round_trips(const uint8_t *corpus, size_t corpus_len) {
    uint8_t *noise = malloc(3u * BLOCK);
    assert(noise != NULL);
    test_fill_random(noise, 3u * BLOCK, 17u);
    gamma_codec_totals wrote;
    /* Header, the block cap, the end marker, the coder's last bytes, trailer. */
    assert(round_trip("empty", noise, 0u, 0u, &wrote) ==
           GAMMA_CODEC_HEADER_BYTES + 8u + GAMMA_B0_FLUSH_BYTES + GAMMA_CODEC_TRAILER_BYTES);
    assert(wrote.blocks == 0u);
    (void)round_trip("one byte", noise, 1u, 0u, &wrote);
    assert(wrote.blocks == 1u);
    (void)round_trip("one byte, transform 204", noise, 1u, 1u, &wrote);
    assert(wrote.blocks == 1u && wrote.fallback_blocks[0] == 1u);
    /* Noise has nothing to move, so every block is stored raw. */
    (void)round_trip("random, transform 204", noise, 3u * BLOCK, 1u, &wrote);
    assert(wrote.blocks >= 3u && wrote.fallback_blocks[0] == wrote.blocks);
    const size_t plain = round_trip("generated pages", corpus, corpus_len, 0u, &wrote);
    assert(wrote.blocks > 1u);
    const size_t moved = round_trip("generated pages, transform 204", corpus, corpus_len, 1u,
                                    &wrote);
    /* On text made of the ids and timestamps it targets, the transform is
     * used on every block and the archive is smaller. */
    assert(wrote.fallback_blocks[0] == 0u && moved < plain);
    free(noise);
}

static void test_block_cuts(void) {
    const size_t big = (size_t)GAMMA_BLOCK_BYTES + 4096u;
    uint8_t *data = malloc(big);
    assert(data != NULL);
    memset(data, 'x', big);
    assert(gamma_codec_block_size(data, 100u, 1000u) == 100u);
    assert(gamma_codec_block_size(data, 999u, 1000u) == 999u);
    assert(gamma_codec_block_size(data, 1000u, 1000u) == 1000u); /* nothing to snap to */
    assert(gamma_codec_block_size(NULL, 1000u, 1000u) == 0u);
    data[989] = '\n';
    assert(gamma_codec_block_size(data, 5000u, 1000u) == 990u);
    memcpy(data + 990, "</page>", 7u);
    assert(gamma_codec_block_size(data, 5000u, 1000u) == 997u);  /* the later cut wins */
    data[968] = '\n';                                            /* one byte outside the window */
    data[989] = 'x';
    memset(data + 990, 'x', 7u);
    assert(gamma_codec_block_size(data, 5000u, 1000u) == 1000u);
    data[969] = '\n';                                            /* the first byte inside it */
    assert(gamma_codec_block_size(data, 5000u, 1000u) == 970u);

    /* At the kit's block size the cut is the kit's cut. */
    memset(data, 'x', big);
    assert(gamma_codec_block_size(data, big, GAMMA_BLOCK_BYTES) == gamma_block_size(data, big));
    data[GAMMA_BLOCK_BYTES - 70000u] = '\n';
    memcpy(data + GAMMA_BLOCK_BYTES - 50000u, "</page>", 7u);
    assert(gamma_block_size(data, big) == GAMMA_BLOCK_BYTES - 50000u + 7u);
    assert(gamma_codec_block_size(data, big, GAMMA_BLOCK_BYTES) == gamma_block_size(data, big));
    data[GAMMA_BLOCK_BYTES - GAMMA_SNAP_BYTES] = '\n';
    memset(data + GAMMA_BLOCK_BYTES - 70000u, 'x', 30000u);
    assert(gamma_codec_block_size(data, big, GAMMA_BLOCK_BYTES) == gamma_block_size(data, big));
    assert(gamma_block_size(data, big) == GAMMA_BLOCK_BYTES - GAMMA_SNAP_BYTES + 1u);
    free(data);
}

/* An open encoder with 100-byte blocks refuses a block of `length` bytes,
 * writes nothing for it, and is shut afterwards. */
static void expect_block_refused(const uint8_t *raw, size_t length) {
    const gamma_codec_config config = {{SMALL_BITS, SMALL_BITS}, 100u};
    grow archive = grow_open();
    const gamma_codec_sink sink = {grow_write, &archive};
    gamma_codec_totals totals;
    gamma_codec_encoder encoder;
    size_t bytes = 0u;
    assert(gamma_codec_encoder_bytes(&config, NULL, 0u, &bytes) == GAMMA_CODEC_OK);
    void *storage = test_storage(bytes);
    assert(gamma_codec_encoder_init(&encoder, &config, NULL, 0u, storage, bytes, sink) ==
           GAMMA_CODEC_OK);
    assert(gamma_codec_encode_block(&encoder, raw, 100u) == GAMMA_CODEC_OK);
    const size_t before = archive.len;
    assert(gamma_codec_encode_block(&encoder, raw, length) == GAMMA_CODEC_ERR_ARGUMENT);
    assert(archive.len == before);
    assert(gamma_codec_encode_block(&encoder, raw, 100u) == GAMMA_CODEC_ERR_ARGUMENT);
    assert(gamma_codec_encoder_finish(&encoder, &totals) == GAMMA_CODEC_ERR_ARGUMENT);
    free(storage);
    free(archive.data);
}

static void test_refusals(const uint8_t *corpus) {
    const size_t length = 1200u;
    grow archive = grow_open();
    gamma_codec_totals totals;
    memset(&totals, 0x5A, sizeof(totals));
    gamma_codec_totals untouched = totals;
    assert(encode(corpus, length, BLOCK, 1u, &archive, &totals) == GAMMA_CODEC_OK);
    totals = untouched;

    /* Cut anywhere, the archive is refused and publishes no totals. */
    for (size_t cut = 0u; cut < archive.len; ++cut) {
        grow back = grow_open();
        assert(decode(archive.data, cut, 1u, &back, &totals) != GAMMA_CODEC_OK);
        free(back.data);
    }
    assert(memcmp(&totals, &untouched, sizeof(totals)) == 0);

    /* One flipped bit anywhere is refused: header, stream or trailer. */
    uint8_t *damaged = malloc(archive.len);
    assert(damaged != NULL);
    memcpy(damaged, archive.data, archive.len);
    for (size_t at = 0u; at < archive.len; ++at) {
        grow back = grow_open();
        for (uint32_t bit = 0u; bit < 8u; ++bit) {
            damaged[at] ^= (uint8_t)(1u << bit);
            assert(decode(damaged, archive.len, 1u, &back, &totals) != GAMMA_CODEC_OK);
            damaged[at] ^= (uint8_t)(1u << bit);
            back.len = 0u;
        }
        free(back.data);
    }
    assert(memcmp(&totals, &untouched, sizeof(totals)) == 0);
    printf("  %zu cuts and %zu bit flips, all refused\n", archive.len, archive.len * 8u);
    free(damaged);

    /* A reader without the transform says so; it does not guess. */
    grow back = grow_open();
    assert(decode(archive.data, archive.len, 0u, &back, &totals) == GAMMA_CODEC_ERR_UNKNOWN_TX);
    assert(back.calls == 0u);
    /* A sink that stops taking bytes stops the decode. */
    back.refuse_at = 100u;
    assert(decode(archive.data, archive.len, 1u, &back, &totals) == GAMMA_CODEC_ERR_SINK);
    free(back.data);
    assert(memcmp(&totals, &untouched, sizeof(totals)) == 0);

    /* Storage that is too small or misaligned is refused before any output. */
    const gamma_tx_dec_desc_t known[1] = {GAMMA_TX204_DEC};
    gamma_codec_header header;
    size_t header_len = 0u;
    size_t bytes = 0u;
    assert(gamma_codec_header_read(archive.data, archive.len, &header, &header_len) ==
           GAMMA_CODEC_OK);
    assert(header_len == GAMMA_CODEC_HEADER_BYTES + 2u && header.tx_id[0] == GAMMA_TX204_ID);
    assert(gamma_codec_decoder_bytes(&header, known, 1u, &bytes) == GAMMA_CODEC_OK);
    uint8_t *storage = test_storage(bytes + 64u);
    grow none = grow_open();
    const gamma_codec_sink sink = {grow_write, &none};
    assert(gamma_codec_decode(archive.data, archive.len, known, 1u, storage, bytes - 1u, sink,
                              &totals) == GAMMA_CODEC_ERR_WORKSPACE);
    assert(gamma_codec_decode(archive.data, archive.len, known, 1u, storage + 8, bytes, sink,
                              &totals) == GAMMA_CODEC_ERR_WORKSPACE);
    assert(gamma_codec_decode(archive.data, archive.len, known, 1u, NULL, bytes, sink, &totals) ==
           GAMMA_CODEC_ERR_WORKSPACE);
    assert(none.calls == 0u);
    free(storage);

    /* The encoder refuses a sink that fails, an empty block and a long one. */
    grow full = grow_open();
    full.refuse_at = 40u;
    assert(encode(corpus, length, BLOCK, 1u, &full, &totals) == GAMMA_CODEC_ERR_SINK);
    full.refuse_at = 10u;
    full.len = 0u;
    assert(encode(corpus, length, BLOCK, 1u, &full, &totals) == GAMMA_CODEC_ERR_SINK);
    free(full.data);
    assert(memcmp(&totals, &untouched, sizeof(totals)) == 0);
    const gamma_codec_config no_block = {{SMALL_BITS, SMALL_BITS}, 0u};
    size_t kept = 777u;
    assert(gamma_codec_encoder_bytes(&no_block, NULL, 0u, &kept) == GAMMA_CODEC_ERR_ARGUMENT);
    assert(kept == 777u);
    expect_block_refused(corpus, 0u);
    expect_block_refused(corpus, 101u);
    free(archive.data);
}

static void test_headers(void) {
    gamma_codec_header header = {{SMALL_BITS, SMALL_BITS}, BLOCK, 2u, {204u, 7u, 0u, 0u, 0u, 0u, 0u, 0u}};
    gamma_codec_header read;
    uint8_t bytes[GAMMA_CODEC_HEADER_MAX];
    size_t length = 0u;
    assert(gamma_codec_header_write(&header, bytes) == GAMMA_CODEC_HEADER_BYTES + 4u);
    assert(gamma_codec_header_read(bytes, sizeof(bytes), &read, &length) == GAMMA_CODEC_OK);
    assert(length == GAMMA_CODEC_HEADER_BYTES + 4u && read.stage_count == 2u);
    assert(read.tx_id[0] == 204u && read.tx_id[1] == 7u && read.block_cap == BLOCK);
    assert(gamma_codec_header_read(bytes, length - 1u, &read, &length) == GAMMA_CODEC_ERR_TRUNCATED);
    /* Every byte of the fixed header is checked: magic, version, model
     * version, sizes and the bytes that must be zero. */
    for (size_t at = 0u; at < GAMMA_CODEC_HEADER_BYTES; ++at) {
        uint8_t copy[GAMMA_CODEC_HEADER_MAX];
        memcpy(copy, bytes, sizeof(copy));
        copy[at] ^= 0x40u;
        const gamma_codec_status status = gamma_codec_header_read(copy, sizeof(copy), &read, &length);
        const int is_size = at == 10u || at == 11u || (at >= 16u && at < 20u);
        assert(status == GAMMA_CODEC_ERR_HEADER || (is_size && status == GAMMA_CODEC_OK));
    }
    header.tx_id[1] = 204u; /* the same transform twice */
    assert(gamma_codec_header_write(&header, bytes) == 0u);
    header.tx_id[1] = 0u;
    assert(gamma_codec_header_write(&header, bytes) == 0u);
    header.stage_count = GAMMA_CODEC_MAX_STAGES + 1u;
    assert(gamma_codec_header_write(&header, bytes) == 0u);
    header.stage_count = 0u;
    header.block_cap = 0u;
    assert(gamma_codec_header_write(&header, bytes) == 0u);
    header.block_cap = GAMMA_CODEC_BLOCK_CAP_MAX + 1u;
    assert(gamma_codec_header_write(&header, bytes) == 0u);
    header.block_cap = BLOCK;
    header.model.hash_bits = GAMMA_B0_HASH_BITS_MAX + 1u;
    assert(gamma_codec_header_write(&header, bytes) == 0u);
}

int main(void) {
    const size_t cap = 300u * 1024u;
    uint8_t *corpus = malloc(cap);
    assert(corpus != NULL);
    const size_t corpus_len = test_corpus(corpus, cap, 7u);
    puts("archive round trips on generated input:");
    test_round_trips(corpus, corpus_len);
    test_block_cuts();
    test_refusals(corpus);
    test_headers();
    free(corpus);
    puts("archive: round trips, block cuts, refusals and header checks PASS");
    return 0;
}
