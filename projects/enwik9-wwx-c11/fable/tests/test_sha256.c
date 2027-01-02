/* SPDX-License-Identifier: MIT
 * SHA-256 against the FIPS 180-4 example digests, whole and in pieces.
 */
#include "gamma_sha256.h"
#include "test_support.h"

static void expect(const uint8_t *data, size_t length, size_t piece, const char *hex) {
    gamma_sha256 hash;
    uint8_t digest[GAMMA_SHA256_BYTES];
    char text[2u * GAMMA_SHA256_BYTES + 1u];
    gamma_sha256_begin(&hash);
    for (size_t at = 0u; at < length; at += piece) {
        gamma_sha256_update(&hash, data + at, length - at < piece ? length - at : piece);
    }
    gamma_sha256_finish(&hash, digest);
    for (size_t i = 0u; i < GAMMA_SHA256_BYTES; ++i) {
        (void)snprintf(text + 2u * i, 3u, "%02x", digest[i]);
    }
    assert(strcmp(text, hex) == 0);
}

int main(void) {
    static const char two_blocks[] = "abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq";
    const size_t million = 1000000u;
    uint8_t *many = malloc(million);
    assert(many != NULL);
    memset(many, 'a', million);
    for (size_t piece = 1u; piece <= 129u; piece += 64u) {
        expect((const uint8_t *)"", 0u, piece,
               "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
        expect((const uint8_t *)"abc", 3u, piece,
               "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
        expect((const uint8_t *)two_blocks, sizeof(two_blocks) - 1u, piece,
               "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1");
        expect(many, million, piece + 62u,
               "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0");
    }
    free(many);
    puts("sha256: four FIPS 180-4 digests at three piece sizes PASS");
    return 0;
}
