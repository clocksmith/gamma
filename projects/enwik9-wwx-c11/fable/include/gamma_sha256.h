/* SPDX-License-Identifier: MIT
 * SHA-256 (FIPS 180-4) without libc, for the archive's own integrity check.
 */
#ifndef GAMMA_SHA256_H
#define GAMMA_SHA256_H

#include <stddef.h>
#include <stdint.h>

#define GAMMA_SHA256_BYTES 32u

typedef struct gamma_sha256 {
    uint32_t state[8];
    uint64_t length;      /* bytes absorbed */
    uint8_t block[64];    /* bytes not yet compressed */
} gamma_sha256;

void gamma_sha256_begin(gamma_sha256 *hash);
/* `data` may be NULL only when `length` is 0. */
void gamma_sha256_update(gamma_sha256 *hash, const uint8_t *data, size_t length);
/* Writes the digest. The state is spent; begin again before reuse. */
void gamma_sha256_finish(gamma_sha256 *hash, uint8_t digest[GAMMA_SHA256_BYTES]);

#endif /* GAMMA_SHA256_H */
