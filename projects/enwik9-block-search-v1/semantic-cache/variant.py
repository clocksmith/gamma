"""Generate private cmix-max-flex 1.2 development sources from two pinned files."""
from hashlib import sha256
from pathlib import Path

PINS = {
    "semantic_cache.h": "d7916a70c4b81748e8f197ea77d5872fb48b5cff38aed4a23ecf8215e726ff9e",
    "predictor.cpp": "80395a2005412e1cdc7abbbd99067f59ad551b2289ea389f7132f40773ee245b",
}
NOTICE = "// Modified by Gamma 2027-01-01 for shared sketch storage. GPL-3.0-only.\n"


def read(src):
    result = []
    for name, digest in PINS.items():
        data = (src / name).read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"unexpected source {name}")
        result.append(data.decode())
    return result


def once(text, old, new, count=1):
    if text.count(old) != count:
        raise ValueError(f"unexpected match count for {old!r}")
    return text.replace(old, new)


def section(text, start, stop):
    i = text.index(start)
    return text[i:text.index(stop, i)]


def compact(header, cpp):
    # Keep the 15 serials in one aligned line. Lane 15 is never a candidate.
    header = once(header, section(header, "// one bucket slot:", "struct State {"), """
struct Slot { uint32_t e1; };
struct alignas(16) Sketch { uint64_t lo; uint32_t hi; };
constexpr int kStride = 16;
static_assert(sizeof(Slot)*kStride == 64 && sizeof(Sketch) == 16 && kM == 15);
inline int Distance(const Sketch* ring, uint32_t mask, uint32_t serial,
                    uint64_t lo, uint32_t hi) {
  const Sketch& x = ring[(serial - 1u) & mask];
  return __builtin_popcountll(lo ^ x.lo) + __builtin_popcount(hi ^ x.hi);
}

""")
    header = once(header, "Slot* slot;       // kL x 2^kB x kM",
                  "Slot* slot;       // 64-byte buckets followed by the sketch ring")
    cpp = once(cpp, section(cpp, "// every cache line of one bucket", "// every cache line of one row"), """
static inline void SemPfBucket(const semantic_cache::Slot* b) {
  __builtin_prefetch(b, 0, 2);
}
static inline void SemPfBucketW(const semantic_cache::Slot* b) {
  __builtin_prefetch(b, 1, 1);
}
""")
    cpp = once(cpp, section(cpp[cpp.index("static inline int SemOldest("):],
                            "  const __m256i perm =", "  e1 = _mm256_blend_epi32"), """
  const __m256i e0 = _mm256_loadu_si256(v);
  __m256i e1 = _mm256_loadu_si256(v + 1);
""")
    cpp = once(cpp, "uint32_t ring_n = semantic_cache::kN",
               "uint32_t ring_n, const semantic_cache::Sketch* ring")
    cpp = once(cpp, section(cpp, "__builtin_popcountll(c01 ^ sl[u]", ";"),
               "Distance(ring, ring_n - 1u, sl[u].e1, c01, c2)")
    cpp = once(cpp, " * kM * sizeof(Slot);",
               " * kStride * sizeof(Slot) + (size_t)n_ring * sizeof(Sketch);")
    cpp = once(cpp, " * kM;", " * kStride;", 2)
    cpp = once(cpp, " * kM);", " * kStride);", 4)
    cpp = once(cpp, "  s.ufresh = 1;   // layer-0", """
  auto* ring = reinterpret_cast<Sketch*>(s.slot + ((size_t)n_L << b_bits) * kStride);
  s.ufresh = 1;   // layer-0""")
    cpp = once(cpp, "s.c01, s.c2, n_ring);", "s.c01, s.c2, n_ring, ring);")
    # During eviction, nins - n_ring is still live. Reuse its sketch only
    # after ALL tables have chosen their victims, before the new query.
    cpp = once(cpp, section(cpp, "      sl[um].s2 =", "    s.epos[ri_sh]"), """    }
    ring[ri] = {s.c01, s.c2};
""")
    cpp = once(cpp, section(cpp, "__builtin_popcountll(q01 ^ sl[u]", ";"),
               "Distance(ring, n_mask, e1, q01, q2)")
    return NOTICE + header, NOTICE + cpp


def generate(src, dst, shared):
    header, cpp = read(src)
    if shared:
        header, cpp = compact(header, cpp)
    dst.mkdir()
    (dst / "semantic_cache.h").write_text(header)
    (dst / "predictor.cpp").write_text(cpp)
    # Include the two production loops directly in the test driver. Its caller
    # supplies bucket IDs, serials, live window and query bits, never a verdict.
    prefetch = section(cpp, "static inline void SemPfBucket(", "// every cache line of one row")
    victim = section(cpp, "static inline int SemOldest(", 'extern "C" void det_log4')
    insert = section(cpp, "    for (int t = 0; t < n_L; ++t) {\n      if (t + kInsPf", "    s.epos[ri_sh]")
    query = section(cpp, "  if (enear > oldest) {", "  for (int h = 1; h < kSk + 2;")
    layout = section(cpp, "  const size_t slot_bytes =", ";")
    for name, body in (("lookup", query), ("insert", insert), ("helpers", prefetch + victim),
                       ("size", layout + ";")):
        (dst / (name + ".inc")).write_text(body)


if __name__ == "__main__":
    import sys
    generate(Path(sys.argv[1]), Path(sys.argv[2]), True)
