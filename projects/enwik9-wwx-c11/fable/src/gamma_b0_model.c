/* SPDX-License-Identifier: MIT
 * B_0 predictor: eight adaptive bit predictions mixed in the log-odds domain.
 *
 * A slot is one adaptive probability: P(bit is 1) in Q24 above an observation
 * count in the low eight bits. Hashed tables hold buckets of sixteen slots:
 * slot 0 is the tag of the context that owns the bucket, slots 1..15 are
 * indexed by the bits of the current nibble under a leading 1. A bucket whose
 * tag differs is handed to the new context and reset.
 */
#include "gamma_b0.h"
#include "gamma_tables.h"

#define B0_COUNT_MASK 255u
#define B0_COUNT_BITS 8u
#define B0_COUNT_LIMIT 12u           /* a slot never adapts slower than 1 / 13.5 */
#define B0_PROB_MAX 0x00FFFFFFu
#define B0_SLOT_INITIAL 0x80000000u   /* one half, nothing observed */
#define B0_BUCKET_SLOTS 16u
#define B0_ORDER0_SLOTS 256u
#define B0_ORDER1_SLOTS 65536u
#define B0_MATCH_SLOTS 64u
#define B0_MATCH_CLASS_MAX 31u
#define B0_MATCH_VERIFY_MAX 32u
#define B0_MATCH_MIN_LENGTH 6u
#define B0_MATCH_LENGTH_MAX 65535u
#define B0_WEIGHT_SETS 256u
#define B0_WEIGHT_INITIAL 16384       /* 0.25 in Q16 */
#define B0_WEIGHT_LIMIT (1 << 22)     /* 64.0 in Q16 */
#define B0_MIX_GAIN 16
#define B0_MIX_SHIFT 16u

typedef struct b0_layout {
    size_t order0;
    size_t order1;
    size_t hashed[GAMMA_B0_HASHED];
    size_t match_slots;
    size_t match_heads;
    size_t weights;
    size_t history;
    size_t total;
} b0_layout;

/* floor(value / 2^bits) for either sign, without shifting a negative value. */
static int64_t b0_floor_shift(int64_t value, uint32_t bits) {
    if (value >= 0) {
        return value >> bits;
    }
    const int64_t bias = ((int64_t)1 << bits) - 1;
    return -((-value + bias) >> bits);
}

static uint32_t b0_hash(uint32_t a, uint32_t b) {
    uint32_t h = a * 0x9E3779B1u;
    h ^= h >> 15;
    h += b * 0x85EBCA77u;
    h ^= h >> 13;
    h *= 0xC2B2AE3Du;
    h ^= h >> 16;
    return h;
}

static int b0_layout_add(size_t *total, size_t bytes, size_t *offset_out) {
    const size_t mask = (size_t)GAMMA_B0_STORAGE_ALIGN - 1u;
    if (*total > SIZE_MAX - mask) {
        return 0;
    }
    const size_t aligned = (*total + mask) & ~mask;
    if (bytes > SIZE_MAX - aligned) {
        return 0;
    }
    *offset_out = aligned;
    *total = aligned + bytes;
    return 1;
}

static gamma_b0_status b0_layout_for(const gamma_b0_config *config, b0_layout *layout) {
    if (config == NULL) {
        return GAMMA_B0_ERR_ARGUMENT;
    }
    if (config->hash_bits < GAMMA_B0_HASH_BITS_MIN || config->hash_bits > GAMMA_B0_HASH_BITS_MAX) {
        return GAMMA_B0_ERR_ARGUMENT;
    }
    if (config->history_bits < GAMMA_B0_HISTORY_BITS_MIN ||
        config->history_bits > GAMMA_B0_HISTORY_BITS_MAX) {
        return GAMMA_B0_ERR_ARGUMENT;
    }
    if (sizeof(size_t) < 8u && (config->hash_bits > 24u || config->history_bits > 24u)) {
        return GAMMA_B0_ERR_ARGUMENT;
    }
    const size_t slot = sizeof(uint32_t);
    const size_t hashed_bytes = slot << config->hash_bits;
    const size_t history_bytes = (size_t)1u << config->history_bits;
    const size_t heads_bytes = slot << (config->history_bits - 2u);
    size_t total = 0u;
    int ok = b0_layout_add(&total, slot * B0_ORDER0_SLOTS, &layout->order0);
    ok = ok && b0_layout_add(&total, slot * B0_ORDER1_SLOTS, &layout->order1);
    for (uint32_t table = 0u; table < GAMMA_B0_HASHED; ++table) {
        ok = ok && b0_layout_add(&total, hashed_bytes, &layout->hashed[table]);
    }
    ok = ok && b0_layout_add(&total, slot * B0_MATCH_SLOTS, &layout->match_slots);
    ok = ok && b0_layout_add(&total, heads_bytes, &layout->match_heads);
    ok = ok && b0_layout_add(&total, sizeof(int32_t) * B0_WEIGHT_SETS * GAMMA_B0_INPUTS,
                             &layout->weights);
    ok = ok && b0_layout_add(&total, history_bytes, &layout->history);
    if (!ok) {
        return GAMMA_B0_ERR_ARGUMENT;
    }
    layout->total = total;
    return GAMMA_B0_OK;
}

gamma_b0_status gamma_b0_model_bytes(const gamma_b0_config *config, size_t *bytes_out) {
    b0_layout layout;
    if (bytes_out == NULL) {
        return GAMMA_B0_ERR_ARGUMENT;
    }
    const gamma_b0_status status = b0_layout_for(config, &layout);
    if (status != GAMMA_B0_OK) {
        return status;
    }
    *bytes_out = layout.total;
    return GAMMA_B0_OK;
}

static void b0_fill_slots(uint32_t *slots, size_t count) {
    for (size_t i = 0u; i < count; ++i) {
        slots[i] = B0_SLOT_INITIAL;
    }
}

/* Gives the bucket for `hash` to that context and returns its first slot. */
static uint32_t b0_claim_bucket(gamma_b0_model *model, uint32_t table, uint32_t hash) {
    uint32_t *slots = model->hashed[table];
    const uint32_t base = hash & model->bucket_mask;
    const uint32_t tag = hash | 1u;
    if (slots[base] != tag) {
        slots[base] = tag;
        for (uint32_t i = 1u; i < B0_BUCKET_SLOTS; ++i) {
            slots[base + i] = B0_SLOT_INITIAL;
        }
    }
    return base;
}

/* Contexts for the byte that starts now: hashes and first-nibble buckets. */
static void b0_start_byte(gamma_b0_model *model) {
    const uint32_t last4 = model->last4;
    model->context_hash[0] = b0_hash(last4 & 0xFFFFu, 2u);
    model->context_hash[1] = b0_hash(last4 & 0xFFFFFFu, 3u);
    model->context_hash[2] = b0_hash(last4, 4u);
    model->context_hash[3] = b0_hash(last4, (model->prior4 & 0xFFFFu) + 0x60000u);
    model->context_hash[4] = b0_hash(model->word_hash, 7u);
    for (uint32_t table = 0u; table < GAMMA_B0_HASHED; ++table) {
        model->bucket[table] = b0_claim_bucket(model, table, model->context_hash[table]);
    }
    model->partial = 1u;
    model->bit_count = 0u;
}

gamma_b0_status gamma_b0_model_init(gamma_b0_model *model, const gamma_b0_config *config,
                                    void *storage, size_t storage_bytes) {
    b0_layout layout;
    if (model == NULL || storage == NULL) {
        return GAMMA_B0_ERR_ARGUMENT;
    }
    if (((uintptr_t)storage & ((uintptr_t)GAMMA_B0_STORAGE_ALIGN - 1u)) != 0u) {
        return GAMMA_B0_ERR_ARGUMENT;
    }
    const gamma_b0_status status = b0_layout_for(config, &layout);
    if (status != GAMMA_B0_OK) {
        return status;
    }
    if (storage_bytes < layout.total) {
        return GAMMA_B0_ERR_STORAGE;
    }
    unsigned char *base = storage;
    const size_t hashed_slots = (size_t)1u << config->hash_bits;
    const size_t history_bytes = (size_t)1u << config->history_bits;
    const size_t heads = (size_t)1u << (config->history_bits - 2u);

    model->order0 = (void *)(base + layout.order0);
    model->order1 = (void *)(base + layout.order1);
    model->match_slots = (void *)(base + layout.match_slots);
    model->match_heads = (void *)(base + layout.match_heads);
    model->weights = (void *)(base + layout.weights);
    model->history = base + layout.history;
    b0_fill_slots(model->order0, B0_ORDER0_SLOTS);
    b0_fill_slots(model->order1, B0_ORDER1_SLOTS);
    b0_fill_slots(model->match_slots, B0_MATCH_SLOTS);
    for (uint32_t table = 0u; table < GAMMA_B0_HASHED; ++table) {
        uint32_t *slots = (void *)(base + layout.hashed[table]);
        model->hashed[table] = slots;
        for (size_t i = 0u; i < hashed_slots; ++i) {
            slots[i] = (i % B0_BUCKET_SLOTS) == 0u ? 0u : B0_SLOT_INITIAL;
        }
    }
    for (size_t i = 0u; i < heads; ++i) {
        model->match_heads[i] = 0u;
    }
    for (size_t i = 0u; i < (size_t)B0_WEIGHT_SETS * GAMMA_B0_INPUTS; ++i) {
        model->weights[i] = B0_WEIGHT_INITIAL;
    }
    for (size_t i = 0u; i < history_bytes; ++i) {
        model->history[i] = 0u;
    }
    model->bucket_mask = (uint32_t)(hashed_slots - 1u) & ~(B0_BUCKET_SLOTS - 1u);
    model->history_mask = (uint32_t)(history_bytes - 1u);
    model->heads_mask = (uint32_t)(heads - 1u);
    model->last4 = 0u;
    model->prior4 = 0u;
    model->position = 0u;
    model->word_hash = 0u;
    model->match_next = 0u;
    model->match_length = 0u;
    for (uint32_t i = 0u; i < GAMMA_B0_INPUTS; ++i) {
        model->slot[i] = NULL;
        model->stretch[i] = 0;
        model->term[i] = 0;
    }
    model->weight_set = model->weights;
    model->prediction = GAMMA_PROB_ONE / 2u;
    b0_start_byte(model);
    return GAMMA_B0_OK;
}

/* The slot that predicts from the current match, or NULL: no match, or this
 * byte has already departed from the predicted one. */
static uint32_t *b0_match_slot(gamma_b0_model *model) {
    if (model->match_length == 0u) {
        return NULL;
    }
    const uint32_t expected = model->history[model->match_next];
    const uint32_t expected_partial = (expected | 256u) >> (8u - model->bit_count);
    if (expected_partial != model->partial) {
        return NULL;
    }
    const uint32_t expected_bit = (expected >> (7u - model->bit_count)) & 1u;
    const uint32_t length_class =
        model->match_length < B0_MATCH_CLASS_MAX ? model->match_length : B0_MATCH_CLASS_MAX;
    return &model->match_slots[length_class * 2u + expected_bit];
}

uint32_t gamma_b0_predict(gamma_b0_model *model) {
    const uint32_t partial = model->partial;
    uint32_t nibble_index = partial;
    if (model->bit_count >= 4u) {
        const uint32_t seen = model->bit_count - 4u;
        nibble_index = (1u << seen) | (partial & ((1u << seen) - 1u));
    }
    model->slot[GAMMA_B0_INPUT_ORDER0] = &model->order0[partial];
    model->slot[GAMMA_B0_INPUT_ORDER1] = &model->order1[((model->last4 & 255u) << 8) | partial];
    for (uint32_t table = 0u; table < GAMMA_B0_HASHED; ++table) {
        model->slot[GAMMA_B0_INPUT_ORDER2 + table] =
            &model->hashed[table][model->bucket[table] + nibble_index];
    }
    model->slot[GAMMA_B0_INPUT_MATCH] = b0_match_slot(model);
    model->weight_set = &model->weights[partial * GAMMA_B0_INPUTS];

    int64_t dot = 0;
    for (uint32_t i = 0u; i < GAMMA_B0_INPUTS; ++i) {
        int32_t stretch = 0;
        if (model->slot[i] != NULL) {
            uint32_t p1 = *model->slot[i] >> (B0_COUNT_BITS + 24u - GAMMA_PROB_BITS);
            if (p1 == 0u) {
                p1 = 1u;
            }
            stretch = gamma_stretch(p1);
        }
        const int64_t term = (int64_t)model->weight_set[i] * stretch;
        model->stretch[i] = stretch;
        model->term[i] = term;
        dot += term;
    }
    int64_t mixed = b0_floor_shift(dot, 16u);
    if (mixed > GAMMA_STRETCH_LIMIT) {
        mixed = GAMMA_STRETCH_LIMIT;
    }
    if (mixed < -GAMMA_STRETCH_LIMIT) {
        mixed = -GAMMA_STRETCH_LIMIT;
    }
    model->prediction = gamma_squash((int32_t)mixed);
    return model->prediction;
}

/* Moves a slot towards the observed bit by 1 / (count + 1.5) of the distance. */
static uint32_t b0_slot_update(uint32_t slot, uint32_t bit) {
    const uint32_t count = slot & B0_COUNT_MASK;
    const uint32_t probability = slot >> B0_COUNT_BITS;
    const uint32_t target = bit != 0u ? B0_PROB_MAX : 0u;
    const uint64_t rate = gamma_rate_q16[count];
    uint32_t next = probability;
    if (target >= probability) {
        next += (uint32_t)(((uint64_t)(target - probability) * rate) >> 16);
    } else {
        next -= (uint32_t)(((uint64_t)(probability - target) * rate) >> 16);
    }
    const uint32_t next_count = count < B0_COUNT_LIMIT ? count + 1u : count;
    return (next << B0_COUNT_BITS) | next_count;
}

/* Looks for an earlier occurrence of the last six bytes and records this one. */
static void b0_find_match(gamma_b0_model *model) {
    const uint32_t mask = model->history_mask;
    const uint32_t here = model->position & mask;
    const uint32_t key = b0_hash(model->last4, (model->prior4 & 0xFFFFu) + 0x50000u) & model->heads_mask;
    if (model->match_length == 0u) {
        const uint32_t candidate = model->match_heads[key]; /* ring index + 1 */
        if (candidate != 0u) {
            const uint32_t next = candidate - 1u;
            uint32_t length = 0u;
            while (length < B0_MATCH_VERIFY_MAX) {
                const uint8_t earlier = model->history[(next - 1u - length) & mask];
                const uint8_t recent = model->history[(here - 1u - length) & mask];
                if (earlier != recent) {
                    break;
                }
                length += 1u;
            }
            if (length >= B0_MATCH_MIN_LENGTH) {
                model->match_next = next;
                model->match_length = length;
            }
        }
    }
    model->match_heads[key] = here + 1u;
}

static void b0_end_byte(gamma_b0_model *model, uint32_t byte) {
    if (model->match_length != 0u) {
        const uint32_t expected = model->history[model->match_next];
        if (expected == byte) {
            if (model->match_length < B0_MATCH_LENGTH_MAX) {
                model->match_length += 1u;
            }
            model->match_next = (model->match_next + 1u) & model->history_mask;
        } else {
            model->match_length = 0u;
        }
    }
    model->history[model->position & model->history_mask] = (uint8_t)byte;
    model->position += 1u;
    model->prior4 = (model->prior4 << 8) | (model->last4 >> 24);
    model->last4 = (model->last4 << 8) | byte;

    uint32_t folded = byte;
    if (byte >= 'A' && byte <= 'Z') {
        folded = byte + 32u;
    }
    const int in_word = (folded >= 'a' && folded <= 'z') || byte >= 128u;
    model->word_hash = in_word ? (model->word_hash + folded + 1u) * 0x2F0B3A55u : 0u;

    b0_find_match(model);
    b0_start_byte(model);
}

void gamma_b0_update(gamma_b0_model *model, uint32_t bit) {
    const uint32_t seen = bit != 0u ? 1u : 0u;
    const int32_t target = seen != 0u ? (int32_t)GAMMA_PROB_ONE : 0;
    const int32_t error = target - (int32_t)model->prediction;
    for (uint32_t i = 0u; i < GAMMA_B0_INPUTS; ++i) {
        if (model->slot[i] == NULL) {
            continue;
        }
        const int64_t gradient = (int64_t)model->stretch[i] * error * B0_MIX_GAIN;
        const int64_t step = b0_floor_shift(gradient + ((int64_t)1 << (B0_MIX_SHIFT - 1u)), B0_MIX_SHIFT);
        int64_t weight = (int64_t)model->weight_set[i] + step;
        if (weight > B0_WEIGHT_LIMIT) {
            weight = B0_WEIGHT_LIMIT;
        }
        if (weight < -B0_WEIGHT_LIMIT) {
            weight = -B0_WEIGHT_LIMIT;
        }
        model->weight_set[i] = (int32_t)weight;
        *model->slot[i] = b0_slot_update(*model->slot[i], seen);
    }
    model->partial = (model->partial << 1) | seen;
    model->bit_count += 1u;
    if (model->bit_count == 4u) {
        for (uint32_t table = 0u; table < GAMMA_B0_HASHED; ++table) {
            const uint32_t hash = b0_hash(model->context_hash[table], model->partial);
            model->bucket[table] = b0_claim_bucket(model, table, hash);
        }
    } else if (model->bit_count == 8u) {
        b0_end_byte(model, model->partial & 255u);
    }
}
