/* SPDX-License-Identifier: MIT
 * Shared by the tests: aligned storage, a fixed random sequence and a generated
 * corpus shaped like a MediaWiki export. No test reads a corpus from disk.
 */
#ifndef GAMMA_TEST_SUPPORT_H
#define GAMMA_TEST_SUPPORT_H

#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* 64-byte-aligned heap storage of at least `bytes`; the test frees it. */
static inline void *test_storage(size_t bytes) {
    const size_t rounded = (bytes + 63u) & ~(size_t)63u;
    void *storage = aligned_alloc(64u, rounded == 0u ? 64u : rounded);
    assert(storage != NULL);
    return storage;
}

static inline uint32_t test_random(uint32_t *state) {
    *state = *state * 1664525u + 1013904223u;
    return *state >> 8;
}

static inline void test_fill_random(uint8_t *out, size_t length, uint32_t seed) {
    uint32_t state = seed;
    for (size_t i = 0u; i < length; ++i) {
        out[i] = (uint8_t)(test_random(&state) >> 16); /* the top byte: full period */
    }
}

/* A sink that collects bytes on the heap, or refuses them past a limit. */
typedef struct grow {
    uint8_t *data;
    size_t len;
    size_t cap;
    size_t refuse_at; /* the sink fails once len would pass this */
    size_t calls;
} grow;

static inline int grow_write(void *userdata, const uint8_t *data, size_t length) {
    grow *out = userdata;
    out->calls += 1u;
    if (out->len + length > out->refuse_at) {
        return 1;
    }
    if (out->len + length > out->cap) {
        out->cap = (out->len + length) * 2u;
        out->data = realloc(out->data, out->cap);
        assert(out->data != NULL);
    }
    memcpy(out->data + out->len, data, length);
    out->len += length;
    return 0;
}

static inline grow grow_open(void) {
    const grow out = {NULL, 0u, 0u, SIZE_MAX, 0u};
    return out;
}

static inline size_t test_put(uint8_t *out, size_t cap, size_t length, const char *text) {
    const size_t add = strlen(text);
    if (add > cap - length) {
        return length;
    }
    memcpy(out + length, text, add);
    return length + add;
}

/* Fills `out` with up to `cap` bytes of generated pages and returns the length.
 * Page, revision and contributor ids sit at three indentation depths, as in
 * the real export, and rise by small steps. */
static inline size_t test_corpus(uint8_t *out, size_t cap, uint32_t seed) {
    static const char *const words[] = {
        "the", "of", "and", "in", "to", "a", "is", "was", "for", "as", "on", "with",
        "by", "that", "it", "from", "at", "his", "an", "are", "were", "which", "this",
        "be", "or", "had", "first", "one", "their", "its", "new", "after", "but", "who",
        "not", "they", "have", "her", "she", "two", "been", "other", "when", "there",
        "all", "during", "into", "school", "time", "may", "years", "more", "most",
        "only", "over", "city", "some", "world", "would", "where", "later", "up",
        "such", "used", "many", "can", "state", "about", "national", "out", "known",
        "university", "united", "then", "made", "no", "war", "between", "american",
        "history", "century", "population", "area", "south", "north", "river",
        "government", "county", "district", "village", "music", "film", "album",
        "team", "season", "league", "company", "born", "family", "system", "species"};
    const uint32_t word_count = (uint32_t)(sizeof(words) / sizeof(words[0]));
    uint32_t state = seed;
    uint32_t page_id = 10u + test_random(&state) % 50u;
    uint32_t revision_id = 15000000u + test_random(&state) % 1000u;
    size_t length = 0u;
    char line[160];
    for (;;) {
        const size_t page_start = length;
        const char *title_a = words[test_random(&state) % word_count];
        const char *title_b = words[test_random(&state) % word_count];
        page_id += 1u + test_random(&state) % 4u;
        revision_id += 1u + test_random(&state) % 900u;
        const unsigned day = 1u + test_random(&state) % 28u;
        const unsigned hour = test_random(&state) % 24u;
        const unsigned minute = test_random(&state) % 60u;
        const unsigned user = 1000u + test_random(&state) % 90000u;
        (void)snprintf(line, sizeof(line), "  <page>\n    <title>%s %s</title>\n    <id>%u</id>\n",
                       title_a, title_b, (unsigned)page_id);
        length = test_put(out, cap, length, line);
        (void)snprintf(line, sizeof(line),
                       "    <revision>\n      <id>%u</id>\n      <timestamp>2006-03-%02uT%02u:%02u:07Z</timestamp>\n",
                       (unsigned)revision_id, day, hour, minute);
        length = test_put(out, cap, length, line);
        (void)snprintf(line, sizeof(line),
                       "      <contributor>\n        <username>%s</username>\n        <id>%u</id>\n      </contributor>\n",
                       words[test_random(&state) % word_count], user);
        length = test_put(out, cap, length, line);
        length = test_put(out, cap, length, "      <text xml:space=\"preserve\">'''");
        length = test_put(out, cap, length, title_a);
        length = test_put(out, cap, length, "''' ");
        const uint32_t sentences = 3u + test_random(&state) % 12u;
        for (uint32_t s = 0u; s < sentences; ++s) {
            const uint32_t count = 4u + test_random(&state) % 14u;
            for (uint32_t w = 0u; w < count; ++w) {
                const char *word = words[test_random(&state) % word_count];
                const uint32_t kind = test_random(&state) % 16u;
                if (kind == 0u) {
                    length = test_put(out, cap, length, "[[");
                    length = test_put(out, cap, length, word);
                    length = test_put(out, cap, length, "]]");
                } else if (kind == 1u) {
                    length = test_put(out, cap, length, "{{");
                    length = test_put(out, cap, length, word);
                    length = test_put(out, cap, length, "|1}}");
                } else {
                    length = test_put(out, cap, length, word);
                }
                length = test_put(out, cap, length, w + 1u == count ? ". " : " ");
            }
            if (test_random(&state) % 5u == 0u) {
                length = test_put(out, cap, length, "\n\n== ");
                length = test_put(out, cap, length, words[test_random(&state) % word_count]);
                length = test_put(out, cap, length, " ==\n");
            }
        }
        length = test_put(out, cap, length, "</text>\n    </revision>\n  </page>\n");
        if (cap - length < 2048u) {
            /* Drop a page that did not fit whole, so the corpus ends on a page. */
            const size_t end = sizeof("  </page>\n") - 1u;
            if (length < end || memcmp(out + length - end, "  </page>\n", end) != 0) {
                length = page_start;
            }
            return length;
        }
    }
}

#endif /* GAMMA_TEST_SUPPORT_H */
