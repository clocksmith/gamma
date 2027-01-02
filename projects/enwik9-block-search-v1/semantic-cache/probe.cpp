// Synthetic component test for the pinned source. No corpus, model or archive.
#include "semantic_cache.h"
#include "helpers.inc"
#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <memory>
#include <sys/resource.h>
using namespace semantic_cache;
using Clock = std::chrono::steady_clock;

static uint64_t seed = 0x72696e67;
static uint32_t draw() {
    seed ^= seed << 13;
    seed ^= seed >> 7;
    seed ^= seed << 17;
    return uint32_t(seed >> 16);
}
static uint64_t draws() { uint64_t a = draw(); return (a << 32) | draw(); }

static void emit(const void* p, size_t n) {
    if (fwrite(p, 1, n, stdout) != n) std::abort();
}

struct Index {
    State s;
    const int n_L, b_bits, probes;
    const uint32_t n_ring;
    const size_t bytes;

    size_t allocation() const {
#include "size.inc"
        return slot_bytes;
    }

    Index(bool second, bool full)
        : n_L(second ? kL2 : kL), b_bits(full ? (second ? kB2 : kB) : (second ? 5 : 6)),
          probes(second ? kProbe2 : kProbe),
          n_ring(full ? (second ? kN2 : kN) : (second ? 512 : 1024)), bytes(allocation()) {
        // Extra readable line for the parent AVX2 load spanning the last bucket.
        s.slot = static_cast<Slot*>(aligned_alloc(64, bytes + 64));
        if (!s.slot) std::abort();
        memset(s.slot, 0, bytes + 64);
    }
    ~Index() { free(s.slot); }
#if SHARED
    static constexpr size_t stride = kStride;
    Sketch* sketches() { return reinterpret_cast<Sketch*>(s.slot + ((size_t)n_L << b_bits)*stride); }
#else
    static constexpr size_t stride = kM;
#endif

    // Fill all buckets with live entries for a high-occupancy cost probe.
    // The same serial always has the same sketch, including across tables.
    void fill() {
        s.nins = n_ring;
        for (uint32_t i = 0; i < n_ring; ++i) {
            uint64_t lo = draws();
            uint32_t hi = draw();
#if SHARED
            sketches()[i] = {lo, hi};
#endif
            if (i % 16 == 15) continue;
            for (int t = 0; t < n_L; ++t) {
                const size_t b = (size_t(t) << b_bits) + ((i / 16 + t * 137) & ((1u << b_bits) - 1));
                auto& slot = s.slot[b * stride + i % 16];
                slot.e1 = i + 1;
#if !SHARED
                slot.s01 = lo;
                slot.s2 = hi;
#endif
            }
        }
    }

    void insert(bool hot, bool repeat, bool trace) {
        if (!repeat) {
            s.c01 = draws();
            s.c2 = draw();
        } else s.c2 ^= 1;
        constexpr int kInsPf = 6;
        for (int t = 0; t < n_L; ++t) {
            s.chb[t] = hot ? 0 : draw() & ((1u << b_bits) - 1);
            if (t < kInsPf) SemPfBucketW(s.slot + (((size_t)t << b_bits) + s.chb[t]) * stride);
        }
#if SHARED
        auto* ring = sketches();
        const uint32_t ri = s.nins & (n_ring - 1);
#endif
#include "insert.inc"
        ++s.nins;
        if (trace) {
            for (int t = 0; t < n_L; ++t) {
                const Slot* sl = s.slot + (((size_t)t << b_bits) + s.chb[t]) * stride;
                uint32_t ids[kM];
                for (int u = 0; u < kM; ++u) ids[u] = sl[u].e1;
                emit(ids, sizeof ids);
            }
        }
    }

    int query(bool hot, bool trace, unsigned lag) {
        const uint64_t oldest = s.nins > n_ring ? s.nins - n_ring : 0;
        const uint64_t enear = s.nins > lag ? s.nins - lag : 0;
        const uint64_t q01 = draws();
        const uint32_t q2 = draw();
        const int kNB = n_L * probes, pf_local = 6;
        int bix[kL * kProbe];
        for (int j = 0; j < kNB; ++j) {
            uint32_t bucket = hot && j % probes == 0 ? 0 : draw() & ((1u << b_bits) - 1);
            bix[j] = ((j / probes) << b_bits) + bucket;
            if (j < pf_local) SemPfBucket(s.slot + (size_t)bix[j] * stride);
        }
        int nc = 0, cnt[kSk + 2] = {};
#if SHARED
        auto* ring = sketches();
        const uint32_t n_mask = n_ring - 1;
#endif
#include "lookup.inc"
        if (trace) {
            emit(&nc, sizeof nc);
            emit(s.cand_e, nc * sizeof(s.cand_e[0]));
            emit(s.cand_hm, nc * sizeof(s.cand_hm[0]));
            emit(cnt, sizeof cnt);
        } else {
            // Keep candidate emission and the distance histogram live in timing runs.
            asm volatile("" : : "r"(cnt), "r"(s.cand_hm), "r"(s.cand_e) : "memory");
        }
        return nc;
    }
};

int main(int argc, char** argv) {
    if (argc != 2) return 2;
    bool full = strcmp(argv[1], "full") == 0;
    if (!full && strcmp(argv[1], "wrap")) return 2;
    auto a = std::make_unique<Index>(false, full);
    auto b = std::make_unique<Index>(true, full);
    if (full) { a->fill(); b->fill(); }
    const int steps = full ? 32768 : 8192;
    // Compare every operation on the small rings and the first 1024 on full tables.
    long long candidates = 0;
    const int traceSteps = full ? 1024 : steps;
    auto start = Clock::now();
    for (int i = 0; i < steps; ++i) {
        if (i == traceSteps) start = Clock::now();
        bool trace = i < traceSteps;
        bool hot = !full && i % 256 < 64;
        for (auto* ix : {a.get(), b.get()}) {
            ix->insert(hot, hot && i % 256 >= 16, trace);
            candidates += ix->query(hot, trace, full ? kGap : i % 29);
        }
    }
    double elapsed = std::chrono::duration<double>(Clock::now() - start).count();
    if (fflush(stdout)) return 3;
    rusage usage{};
    if (getrusage(RUSAGE_SELF, &usage)) return 4;
    fprintf(stderr, "{\"layout_bytes\":%zu,\"peak_rss_kib\":%ld,\"pairs\":%d,"
            "\"traced_pairs\":%d,\"candidates\":%lld,\"timed_pairs\":%d,\"seconds\":%.6f}\n",
            a->bytes + b->bytes, usage.ru_maxrss, steps, traceSteps, candidates,
            steps - traceSteps, full ? elapsed : 0.0);
    return 0;
}
