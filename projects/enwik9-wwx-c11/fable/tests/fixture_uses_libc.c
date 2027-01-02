/* SPDX-License-Identifier: MIT
 * Not a test of the codec: a source that needs libc. The freestanding check
 * must refuse to link it, which shows that the check can fail.
 */
#include <stddef.h>
#include <stdint.h>

void *memcpy(void *destination, const void *source, size_t length);

void gamma_fixture_entry(uint8_t *destination, const uint8_t *source, size_t length) {
    (void)memcpy(destination, source, length);
}
