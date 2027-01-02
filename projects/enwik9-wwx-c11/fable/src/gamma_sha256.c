/* SPDX-License-Identifier: MIT
 * SHA-256 as specified in FIPS 180-4, sections 4.1.2, 4.2.2, 5 and 6.2.
 */
#include "gamma_sha256.h"

static const uint32_t sha256_round[64] = {
    0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u, 0x3956c25bu, 0x59f111f1u, 0x923f82a4u,
    0xab1c5ed5u, 0xd807aa98u, 0x12835b01u, 0x243185beu, 0x550c7dc3u, 0x72be5d74u, 0x80deb1feu,
    0x9bdc06a7u, 0xc19bf174u, 0xe49b69c1u, 0xefbe4786u, 0x0fc19dc6u, 0x240ca1ccu, 0x2de92c6fu,
    0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau, 0x983e5152u, 0xa831c66du, 0xb00327c8u, 0xbf597fc7u,
    0xc6e00bf3u, 0xd5a79147u, 0x06ca6351u, 0x14292967u, 0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu,
    0x53380d13u, 0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u, 0xa2bfe8a1u, 0xa81a664bu,
    0xc24b8b70u, 0xc76c51a3u, 0xd192e819u, 0xd6990624u, 0xf40e3585u, 0x106aa070u, 0x19a4c116u,
    0x1e376c08u, 0x2748774cu, 0x34b0bcb5u, 0x391c0cb3u, 0x4ed8aa4au, 0x5b9cca4fu, 0x682e6ff3u,
    0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u, 0x90befffau, 0xa4506cebu, 0xbef9a3f7u,
    0xc67178f2u};

static uint32_t sha256_rotr(uint32_t value, uint32_t bits) {
    return (value >> bits) | (value << (32u - bits));
}

static void sha256_compress(uint32_t state[8], const uint8_t block[64]) {
    uint32_t w[64];
    for (uint32_t i = 0u; i < 16u; ++i) {
        const uint8_t *word = block + 4u * i;
        w[i] = ((uint32_t)word[0] << 24) | ((uint32_t)word[1] << 16) | ((uint32_t)word[2] << 8) |
               (uint32_t)word[3];
    }
    for (uint32_t i = 16u; i < 64u; ++i) {
        const uint32_t s0 = sha256_rotr(w[i - 15u], 7u) ^ sha256_rotr(w[i - 15u], 18u) ^ (w[i - 15u] >> 3);
        const uint32_t s1 = sha256_rotr(w[i - 2u], 17u) ^ sha256_rotr(w[i - 2u], 19u) ^ (w[i - 2u] >> 10);
        w[i] = w[i - 16u] + s0 + w[i - 7u] + s1;
    }
    uint32_t a = state[0];
    uint32_t b = state[1];
    uint32_t c = state[2];
    uint32_t d = state[3];
    uint32_t e = state[4];
    uint32_t f = state[5];
    uint32_t g = state[6];
    uint32_t h = state[7];
    for (uint32_t i = 0u; i < 64u; ++i) {
        const uint32_t big1 = sha256_rotr(e, 6u) ^ sha256_rotr(e, 11u) ^ sha256_rotr(e, 25u);
        const uint32_t choose = (e & f) ^ (~e & g);
        const uint32_t t1 = h + big1 + choose + sha256_round[i] + w[i];
        const uint32_t big0 = sha256_rotr(a, 2u) ^ sha256_rotr(a, 13u) ^ sha256_rotr(a, 22u);
        const uint32_t majority = (a & b) ^ (a & c) ^ (b & c);
        const uint32_t t2 = big0 + majority;
        h = g;
        g = f;
        f = e;
        e = d + t1;
        d = c;
        c = b;
        b = a;
        a = t1 + t2;
    }
    state[0] += a;
    state[1] += b;
    state[2] += c;
    state[3] += d;
    state[4] += e;
    state[5] += f;
    state[6] += g;
    state[7] += h;
}

void gamma_sha256_begin(gamma_sha256 *hash) {
    hash->state[0] = 0x6a09e667u;
    hash->state[1] = 0xbb67ae85u;
    hash->state[2] = 0x3c6ef372u;
    hash->state[3] = 0xa54ff53au;
    hash->state[4] = 0x510e527fu;
    hash->state[5] = 0x9b05688cu;
    hash->state[6] = 0x1f83d9abu;
    hash->state[7] = 0x5be0cd19u;
    hash->length = 0u;
}

void gamma_sha256_update(gamma_sha256 *hash, const uint8_t *data, size_t length) {
    size_t held = (size_t)(hash->length & 63u);
    for (size_t i = 0u; i < length; ++i) {
        hash->block[held] = data[i];
        held += 1u;
        if (held == 64u) {
            sha256_compress(hash->state, hash->block);
            held = 0u;
        }
    }
    hash->length += length;
}

void gamma_sha256_finish(gamma_sha256 *hash, uint8_t digest[GAMMA_SHA256_BYTES]) {
    const uint64_t bit_length = hash->length * 8u;
    size_t held = (size_t)(hash->length & 63u);
    hash->block[held] = 0x80u;
    held += 1u;
    if (held > 56u) {
        while (held < 64u) {
            hash->block[held] = 0u;
            held += 1u;
        }
        sha256_compress(hash->state, hash->block);
        held = 0u;
    }
    while (held < 56u) {
        hash->block[held] = 0u;
        held += 1u;
    }
    for (uint32_t i = 0u; i < 8u; ++i) {
        hash->block[56u + i] = (uint8_t)(bit_length >> (56u - 8u * i));
    }
    sha256_compress(hash->state, hash->block);
    for (uint32_t i = 0u; i < 8u; ++i) {
        digest[4u * i] = (uint8_t)(hash->state[i] >> 24);
        digest[4u * i + 1u] = (uint8_t)(hash->state[i] >> 16);
        digest[4u * i + 2u] = (uint8_t)(hash->state[i] >> 8);
        digest[4u * i + 3u] = (uint8_t)hash->state[i];
    }
}
