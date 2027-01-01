// v6 Exact group-resampling bootstrap power, multi-rival, pre-selection + NI guard,
// and calibration simulation for G1 v6 (N_judge in {1250, 1400}).
//
// Directly implements G1 v6 simulation requirements (estimand, bootstrap calibration, pre-selection audit):
// 1. Primary estimand: Estimand A = grid_10_40 (mean lead over fixed review-budget grid
//    q in {0.10, 0.15, 0.20, 0.25, 0.30, 0.40}, margin +0.020).
//    Secondary estimand: Estimand B = paired dAUC + top-25% NI (reported for reference only).
// 2. Evaluates N_judge in {1250, 1400} (matching 2,500-2,800 full-rival answers in 60 min).
// 3. Evaluates THREE correlated 3-rival regimes ({O+T, O, raw_log_probability}):
//    - hierarchy:   s_ot = z, s_o = sqrt(0.85)z + sqrt(0.15)u1, s_lp = sqrt(0.70)z + sqrt(0.30)u2
//    - near_tied:   s_ot = sqrt(0.90)z + sqrt(0.10)u1, s_o = sqrt(0.85)z + sqrt(0.15)u2,
//                   s_lp = sqrt(0.80)z + sqrt(0.20)u3 (stress-tests pre-selection mis-selection)
//    - tied_rivals: s_k  = sqrt(0.85)z + sqrt(0.15)u_k for k in {ot, o, lp} (pairwise corr 0.85)
// 4. Simulates BOTH:
//    (a) Plain v5 intersection-union test against all 3 rivals simultaneously (min_r lo_grid[r] > 0.020).
//    (b) 4-rule pre-selection procedure on an independent N_fit (= N_judge) panel:
//        - Pick r_sel = argmax_r grid_mean_fit(r) (which is algebraically identical to
//          argmin_r [grid_mean_fit(H) - grid_mean_fit(r)] on the same out-of-fold split,
//          self-tested below!).
//        - On N_judge, require lo_grid[r_sel] > +0.020 AND lo_grid[r] > -delta_NI for both r != r_sel,
//          tabulated across delta_NI in {none, 0.020, 0.015, 0.010, 0.005, 0.000}.
//        - Reports power, null/boundary false-pass rate, mis-selection rate, and exact true
//          overstatement (true_grid(H, r_sel) - min_r true_grid(H, r)) overall, given mis-selection,
//          and conditional on passing!
// 5. Production B=4,000 calibration & false-pass audit on all null (goal=0.00) and boundary
//    (goal=0.02) cases at N_judge=1250 across all 3 regimes.
//
// Compile: clang++ -O3 -std=c++17 -pthread g1_power_v6.cpp -o g1_power_v6
// Run:     nice -n 10 ./g1_power_v6 g1_power_v6.jsonl g1_boot_calib_v6.jsonl

#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <numeric>
#include <random>
#include <string>
#include <thread>
#include <vector>

namespace {

static constexpr double INVALID_RATE = 0.03;
static constexpr double PAIRED_RATE = 0.02;
static constexpr int N_PANELS = 2000;
static constexpr int N_BOOT_GRID = 1000;
static constexpr int N_BOOT_CALIB = 4000;
static constexpr std::array<double, 6> QGRID = {0.10, 0.15, 0.20, 0.25, 0.30, 0.40};
static constexpr std::array<double, 5> NI_DELTAS = {0.020, 0.015, 0.010, 0.005, 0.000};
static constexpr int MAX_THREADS = 4;

struct FastRng {
    uint64_t s[4];
    static inline uint64_t splitmix64(uint64_t & x) {
        uint64_t z = (x += 0x9e3779b97f4a7c15ULL);
        z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
        z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
        return z ^ (z >> 31);
    }
    explicit FastRng(uint64_t seed) {
        for (int i = 0; i < 4; ++i) s[i] = splitmix64(seed);
    }
    static inline uint64_t rotl(const uint64_t x, int k) {
        return (x << k) | (x >> (64 - k));
    }
    inline uint64_t next() {
        const uint64_t result = rotl(s[1] * 5, 7) * 9;
        const uint64_t t = s[1] << 17;
        s[2] ^= s[0];
        s[3] ^= s[1];
        s[1] ^= s[2];
        s[0] ^= s[3];
        s[2] ^= t;
        s[3] = rotl(s[3], 45);
        return result;
    }
    inline int uniform_int(uint32_t bound) {
        uint32_t x = static_cast<uint32_t>(next() >> 32);
        uint64_t m = static_cast<uint64_t>(x) * static_cast<uint64_t>(bound);
        uint32_t l = static_cast<uint32_t>(m);
        if (l < bound) {
            uint32_t t = (-bound) % bound;
            while (l < t) {
                x = static_cast<uint32_t>(next() >> 32);
                m = static_cast<uint64_t>(x) * static_cast<uint64_t>(bound);
                l = static_cast<uint32_t>(m);
            }
        }
        return static_cast<int>(m >> 32);
    }
};

enum class RivalRegime { Hierarchy = 0, NearTied = 1, TiedRivals = 2 };

static const char * regime_name(RivalRegime r) {
    if (r == RivalRegime::Hierarchy) return "hierarchy";
    if (r == RivalRegime::NearTied) return "near_tied";
    return "tied_rivals";
}

struct Panel {
    int n = 0;
    int n_pairs = 0;
    std::vector<uint8_t> y;
    std::vector<uint8_t> valid;
    // arms: 0 = O+T+H, 1 = O+T, 2 = O, 3 = raw_log_probability
    std::array<std::vector<double>, 4> s;
    std::vector<int> tie;
};

static Panel draw_panel(std::mt19937_64 & rng, int n, RivalRegime regime,
                        double wrong, double pull, double gain, double own) {
    std::normal_distribution<double> nd(0.0, 1.0);
    std::uniform_real_distribution<double> ud(0.0, 1.0);
    std::vector<double> z(n), x(n), e(n), u1(n), u2(n), u3(n);
    for (int i = 0; i < n; ++i) {
        z[i] = nd(rng);
        x[i] = nd(rng);
        e[i] = nd(rng);
        u1[i] = nd(rng);
        u2[i] = nd(rng);
        u3[i] = nd(rng);
    }
    const int kp = static_cast<int>(n * PAIRED_RATE / 2.0);
    for (int i = 0; i < kp; ++i) {
        z[i] = z[kp + i];
        x[i] = x[kp + i];
        e[i] = e[kp + i];
        u1[i] = u1[kp + i];
        u2[i] = u2[kp + i];
        u3[i] = u3[kp + i];
    }
    const double shift = std::log(wrong / (1.0 - wrong)) * 1.25;
    const double denom = std::sqrt(1.0 + gain * gain + own * own);

    static const double sq90 = std::sqrt(0.90), sq10 = std::sqrt(0.10);
    static const double sq85 = std::sqrt(0.85), sq15 = std::sqrt(0.15);
    static const double sq80 = std::sqrt(0.80), sq20 = std::sqrt(0.20);
    static const double sq70 = std::sqrt(0.70), sq30 = std::sqrt(0.30);

    Panel p;
    p.n = n;
    p.n_pairs = kp;
    p.y.resize(n);
    p.valid.resize(n);
    for (int a = 0; a < 4; ++a) p.s[a].resize(n);
    p.tie.resize(n);
    std::iota(p.tie.begin(), p.tie.end(), 0);
    std::shuffle(p.tie.begin(), p.tie.end(), rng);

    for (int i = 0; i < n; ++i) {
        double u = std::clamp(ud(rng), 1e-12, 1.0 - 1e-12);
        double logis = std::log(u / (1.0 - u));
        uint8_t v = (ud(rng) >= INVALID_RATE) ? 1 : 0;
        p.valid[i] = v;
        p.y[i] = v ? static_cast<uint8_t>((pull * z[i] + x[i] + shift + logis > 0.0) ? 1 : 0) : 1;
        if (!v) {
            for (int a = 0; a < 4; ++a) p.s[a][i] = 1e30;
        } else {
            double s_ot = 0.0, s_o = 0.0, s_lp = 0.0;
            if (regime == RivalRegime::Hierarchy) {
                s_ot = z[i];
                s_o = sq85 * z[i] + sq15 * u1[i];
                s_lp = sq70 * z[i] + sq30 * u2[i];
            } else if (regime == RivalRegime::NearTied) {
                s_ot = sq90 * z[i] + sq10 * u1[i];
                s_o = sq85 * z[i] + sq15 * u2[i];
                s_lp = sq80 * z[i] + sq20 * u3[i];
            } else {
                s_ot = sq85 * z[i] + sq15 * u1[i];
                s_o = sq85 * z[i] + sq15 * u2[i];
                s_lp = sq85 * z[i] + sq15 * u3[i];
            }
            double s_h = (s_ot + gain * x[i] + own * e[i]) / denom;
            p.s[0][i] = s_h;
            p.s[1][i] = s_ot;
            p.s[2][i] = s_o;
            p.s[3][i] = s_lp;
        }
    }
    return p;
}

struct ArmEntry {
    uint16_t idx;
    uint8_t y;
    uint8_t tied_prev;
};

struct SortedArm {
    int n = 0;
    std::vector<ArmEntry> entries;
};

static SortedArm build_sorted_arm(const Panel & p, int arm) {
    const int n = p.n;
    std::vector<int> ord(n);
    std::iota(ord.begin(), ord.end(), 0);
    const auto & sc = p.s[arm];
    auto cmp = [&](int i, int j) {
        if (p.valid[i] != p.valid[j]) return p.valid[i] < p.valid[j];
        if (sc[i] != sc[j]) return sc[i] > sc[j];
        return p.tie[i] < p.tie[j];
    };
    std::sort(ord.begin(), ord.end(), cmp);

    SortedArm sa;
    sa.n = n;
    sa.entries.resize(n);
    for (int t = 0; t < n; ++t) {
        int i = ord[t];
        uint8_t tp = 0;
        if (t > 0) {
            int prev = ord[t - 1];
            bool same = (p.valid[i] == p.valid[prev]) &&
                        (!p.valid[i] || sc[i] == sc[prev]);
            tp = same ? 1 : 0;
        }
        sa.entries[t] = {static_cast<uint16_t>(i), p.y[i], tp};
    }
    return sa;
}

struct ArmMetrics {
    double auc;
    double rate25;
    double grid_mean;
};

static inline ArmMetrics eval_arm_weighted(const SortedArm & sa, const uint16_t * __restrict cnt, int tot) {
    int kq[6];
    for (int m = 0; m < 6; ++m) {
        kq[m] = std::max(1, static_cast<int>(QGRID[m] * static_cast<double>(tot)));
    }
    int q_ptr = 0;
    int seen = 0;
    int caught_so_far = 0;
    int caught_at[6] = {0, 0, 0, 0, 0, 0};

    long long pos_before = 0, n1 = 0, n0 = 0, conc2 = 0;
    long long g_pos = 0, g_neg = 0;

    const int n = sa.n;
    const ArmEntry * __restrict ent = sa.entries.data();

    for (int t = 0; t < n; ++t) {
        const ArmEntry e = ent[t];
        if (__builtin_expect(!e.tied_prev, 1)) {
            conc2 += 2 * pos_before * g_neg + g_pos * g_neg;
            pos_before += g_pos;
            n1 += g_pos;
            n0 += g_neg;
            g_pos = 0;
            g_neg = 0;
        }
        const int c = cnt[e.idx];
        const int cy = c & -static_cast<int>(e.y);
        g_pos += cy;
        g_neg += c - cy;

        const int prev_seen = seen;
        seen += c;
        if (__builtin_expect(q_ptr < 6 && seen >= kq[q_ptr], 0)) {
            while (q_ptr < 6 && seen >= kq[q_ptr]) {
                const int take = kq[q_ptr] - prev_seen;
                caught_at[q_ptr] = caught_so_far + (e.y ? take : 0);
                ++q_ptr;
            }
        }
        caught_so_far += cy;
    }
    conc2 += 2 * pos_before * g_neg + g_pos * g_neg;
    n1 += g_pos;
    n0 += g_neg;

    double auc = (n1 > 0 && n0 > 0)
        ? static_cast<double>(conc2) / (2.0 * static_cast<double>(n1) * static_cast<double>(n0))
        : 0.5;
    double gsum = 0.0;
    for (int m = 0; m < 6; ++m) {
        gsum += static_cast<double>(caught_at[m]) / static_cast<double>(kq[m]);
    }
    double r25 = static_cast<double>(caught_at[3]) / static_cast<double>(kq[3]);
    return {auc, r25, gsum / 6.0};
}

static inline double quantile_sorted(const std::vector<double> & v, double q) {
    double pos = std::clamp(q, 0.0, 1.0) * static_cast<double>(v.size() - 1);
    int lo = static_cast<int>(std::floor(pos));
    int hi = static_cast<int>(std::ceil(pos));
    double frac = pos - lo;
    return v[lo] * (1.0 - frac) + v[hi] * frac;
}

static int select_strongest_rival_on_fit(const Panel & p_fit) {
    const int n = p_fit.n;
    std::vector<uint16_t> ones(n, 1);
    std::array<double, 4> gm{};
    for (int a = 0; a < 4; ++a) {
        SortedArm sa = build_sorted_arm(p_fit, a);
        gm[a] = eval_arm_weighted(sa, ones.data(), n).grid_mean;
    }
    // Verify exact algebraic identity: argmax_r grid_mean(r) == argmin_r (grid_mean(H) - grid_mean(r))
    int best_own = 0;
    int min_lead = 0;
    for (int r = 1; r < 3; ++r) {
        if (gm[r + 1] > gm[best_own + 1]) best_own = r;
        if ((gm[0] - gm[r + 1]) < (gm[0] - gm[min_lead + 1])) min_lead = r;
    }
    // Floating-point exact match except possible 1-ULP tie; assert within 1e-15
    assert(std::abs(gm[best_own + 1] - gm[min_lead + 1]) < 1e-15);
    return best_own; // 0 = O+T, 1 = O, 2 = raw_log_probability
}

struct PanelResult {
    int r_sel; // pre-selected rival on independent N_fit panel (0=O+T, 1=O, 2=raw_logp)
    double lead25_ot, grid_ot, dauc_ot;
    std::array<double, 3> lo25, hi25;
    std::array<double, 3> lo_grid, hi_grid;
    std::array<double, 3> lo_dauc, hi_dauc;
    double lo25_all3, lo_grid_all3, lo_dauc_all3;
    double lo_grid_other_min; // min of lo_grid[r] over the 2 non-selected rivals r != r_sel
};

static PanelResult eval_panel(const Panel & p_fit, const Panel & p_judge, int n_boot, uint64_t boot_seed) {
    const int r_sel = select_strongest_rival_on_fit(p_fit);

    const int n = p_judge.n;
    std::array<SortedArm, 4> arms;
    for (int a = 0; a < 4; ++a) arms[a] = build_sorted_arm(p_judge, a);

    std::vector<uint16_t> ones(n, 1);
    std::array<ArmMetrics, 4> pt;
    for (int a = 0; a < 4; ++a) pt[a] = eval_arm_weighted(arms[a], ones.data(), n);

    const int kp = p_judge.n_pairs;
    const uint32_t n_groups = static_cast<uint32_t>(n - kp);
    FastRng brng(boot_seed);

    std::array<std::vector<double>, 3> b25, bgrid, bdauc;
    for (int r = 0; r < 3; ++r) {
        b25[r].resize(n_boot);
        bgrid[r].resize(n_boot);
        bdauc[r].resize(n_boot);
    }

    std::vector<uint16_t> cnt(n);
    for (int b = 0; b < n_boot; ++b) {
        std::memset(cnt.data(), 0, static_cast<size_t>(n) * sizeof(uint16_t));
        int tot = 0;
        for (uint32_t s = 0; s < n_groups; ++s) {
            int g = brng.uniform_int(n_groups);
            if (g < kp) {
                cnt[g] += 1;
                cnt[kp + g] += 1;
                tot += 2;
            } else {
                cnt[kp + g] += 1;
                tot += 1;
            }
        }
        ArmMetrics mh = eval_arm_weighted(arms[0], cnt.data(), tot);
        for (int r = 0; r < 3; ++r) {
            ArmMetrics mr = eval_arm_weighted(arms[r + 1], cnt.data(), tot);
            b25[r][b] = mh.rate25 - mr.rate25;
            bgrid[r][b] = mh.grid_mean - mr.grid_mean;
            bdauc[r][b] = mh.auc - mr.auc;
        }
    }

    PanelResult out{};
    out.r_sel = r_sel;
    out.lead25_ot = pt[0].rate25 - pt[1].rate25;
    out.grid_ot = pt[0].grid_mean - pt[1].grid_mean;
    out.dauc_ot = pt[0].auc - pt[1].auc;
    for (int r = 0; r < 3; ++r) {
        std::sort(b25[r].begin(), b25[r].end());
        std::sort(bgrid[r].begin(), bgrid[r].end());
        std::sort(bdauc[r].begin(), bdauc[r].end());
        out.lo25[r] = quantile_sorted(b25[r], 0.05);
        out.hi25[r] = quantile_sorted(b25[r], 0.95);
        out.lo_grid[r] = quantile_sorted(bgrid[r], 0.05);
        out.hi_grid[r] = quantile_sorted(bgrid[r], 0.95);
        out.lo_dauc[r] = quantile_sorted(bdauc[r], 0.05);
        out.hi_dauc[r] = quantile_sorted(bdauc[r], 0.95);
    }
    out.lo25_all3 = std::min({out.lo25[0], out.lo25[1], out.lo25[2]});
    out.lo_grid_all3 = std::min({out.lo_grid[0], out.lo_grid[1], out.lo_grid[2]});
    out.lo_dauc_all3 = std::min({out.lo_dauc[0], out.lo_dauc[1], out.lo_dauc[2]});
    double other_min = 1e9;
    for (int r = 0; r < 3; ++r) {
        if (r != r_sel) other_min = std::min(other_min, out.lo_grid[r]);
    }
    out.lo_grid_other_min = other_min;
    return out;
}

struct TrueMulti {
    double lead25_ot;
    std::array<double, 3> grid_vs_r; // true grid_10_40(H, r) for r in {O+T, O, raw_logp}
    double dauc_ot;
};

static TrueMulti eval_large_once(uint64_t seed, int n_big, RivalRegime regime,
                                 double wrong, double pull, double gain, double own) {
    std::mt19937_64 rng(seed);
    std::normal_distribution<double> nd(0.0, 1.0);
    std::uniform_real_distribution<double> ud(0.0, 1.0);
    const double shift = std::log(wrong / (1.0 - wrong)) * 1.25;
    const double denom = std::sqrt(1.0 + gain * gain + own * own);

    static const double sq90 = std::sqrt(0.90), sq10 = std::sqrt(0.10);
    static const double sq85 = std::sqrt(0.85), sq15 = std::sqrt(0.15);
    static const double sq80 = std::sqrt(0.80), sq20 = std::sqrt(0.20);
    static const double sq70 = std::sqrt(0.70), sq30 = std::sqrt(0.30);

    struct Item { double s; uint8_t y; uint8_t v; };
    std::array<std::vector<Item>, 4> vecs;
    for (int a = 0; a < 4; ++a) vecs[a].resize(n_big);

    for (int i = 0; i < n_big; ++i) {
        double z = nd(rng), x = nd(rng), e = nd(rng);
        double u1 = nd(rng), u2 = nd(rng), u3 = nd(rng);
        double u = std::clamp(ud(rng), 1e-12, 1.0 - 1e-12);
        double logis = std::log(u / (1.0 - u));
        uint8_t v = (ud(rng) >= INVALID_RATE) ? 1 : 0;
        uint8_t y = v ? static_cast<uint8_t>((pull * z + x + shift + logis > 0.0) ? 1 : 0) : 1;
        double s_ot, s_o, s_lp;
        if (regime == RivalRegime::Hierarchy) {
            s_ot = z;
            s_o = sq85 * z + sq15 * u1;
            s_lp = sq70 * z + sq30 * u2;
        } else if (regime == RivalRegime::NearTied) {
            s_ot = sq90 * z + sq10 * u1;
            s_o = sq85 * z + sq15 * u2;
            s_lp = sq80 * z + sq20 * u3;
        } else {
            s_ot = sq85 * z + sq15 * u1;
            s_o = sq85 * z + sq15 * u2;
            s_lp = sq85 * z + sq15 * u3;
        }
        double s_h = (s_ot + gain * x + own * e) / denom;
        vecs[0][i] = {v ? s_h : 1e30, y, v};
        vecs[1][i] = {v ? s_ot : 1e30, y, v};
        vecs[2][i] = {v ? s_o : 1e30, y, v};
        vecs[3][i] = {v ? s_lp : 1e30, y, v};
    }

    auto metrics = [&](std::vector<Item> & vec) -> ArmMetrics {
        std::sort(vec.begin(), vec.end(), [](const Item & l, const Item & r) {
            if (l.v != r.v) return l.v < r.v;
            return l.s > r.s;
        });
        int kq[6];
        for (int m = 0; m < 6; ++m) kq[m] = static_cast<int>(QGRID[m] * static_cast<double>(n_big));
        int q_ptr = 0, caught = 0, caught_at[6] = {0, 0, 0, 0, 0, 0};
        long long pos_before = 0, n1 = 0, n0 = 0, conc2 = 0, g_pos = 0, g_neg = 0;
        for (int t = 0; t < n_big; ++t) {
            bool same = (t > 0) && (vec[t].v == vec[t - 1].v) && (!vec[t].v || vec[t].s == vec[t - 1].s);
            if (!same && (g_pos | g_neg)) {
                conc2 += 2 * pos_before * g_neg + g_pos * g_neg;
                pos_before += g_pos;
                n1 += g_pos;
                n0 += g_neg;
                g_pos = 0;
                g_neg = 0;
            }
            if (vec[t].y) { ++g_pos; ++caught; } else { ++g_neg; }
            if (q_ptr < 6 && (t + 1) == kq[q_ptr]) {
                caught_at[q_ptr] = caught;
                ++q_ptr;
            }
        }
        if (g_pos | g_neg) {
            conc2 += 2 * pos_before * g_neg + g_pos * g_neg;
            n1 += g_pos;
            n0 += g_neg;
        }
        double auc = static_cast<double>(conc2) / (2.0 * static_cast<double>(n1) * static_cast<double>(n0));
        double gsum = 0.0;
        for (int m = 0; m < 6; ++m) gsum += static_cast<double>(caught_at[m]) / static_cast<double>(kq[m]);
        double r25 = static_cast<double>(caught_at[3]) / static_cast<double>(kq[3]);
        return {auc, r25, gsum / 6.0};
    };

    std::array<ArmMetrics, 4> ms;
    for (int a = 0; a < 4; ++a) ms[a] = metrics(vecs[a]);
    TrueMulti out{};
    out.lead25_ot = ms[0].rate25 - ms[1].rate25;
    out.dauc_ot = ms[0].auc - ms[1].auc;
    for (int r = 0; r < 3; ++r) out.grid_vs_r[r] = ms[0].grid_mean - ms[r + 1].grid_mean;
    return out;
}

// Fast O(N) 2-arm lead25 evaluator for bisection using std::nth_element (~15x faster than full 4-arm sort)
static double eval_lead25_fast(uint64_t seed, int n_big, RivalRegime regime,
                               double wrong, double pull, double gain, double own) {
    std::mt19937_64 rng(seed);
    std::normal_distribution<double> nd(0.0, 1.0);
    std::uniform_real_distribution<double> ud(0.0, 1.0);
    const double shift = std::log(wrong / (1.0 - wrong)) * 1.25;
    const double denom = std::sqrt(1.0 + gain * gain + own * own);
    static const double sq90 = std::sqrt(0.90), sq10 = std::sqrt(0.10);
    static const double sq85 = std::sqrt(0.85), sq15 = std::sqrt(0.15);

    struct Item { float s; uint8_t y; uint8_t v; };
    std::vector<Item> a(n_big), b(n_big);
    for (int i = 0; i < n_big; ++i) {
        double z = nd(rng), x = nd(rng), e = nd(rng);
        double u = std::clamp(ud(rng), 1e-12, 1.0 - 1e-12);
        double logis = std::log(u / (1.0 - u));
        uint8_t v = (ud(rng) >= INVALID_RATE) ? 1 : 0;
        uint8_t y = v ? static_cast<uint8_t>((pull * z + x + shift + logis > 0.0) ? 1 : 0) : 1;
        double s_ot = z;
        if (regime == RivalRegime::NearTied) s_ot = sq90 * z + sq10 * nd(rng);
        else if (regime == RivalRegime::TiedRivals) s_ot = sq85 * z + sq15 * nd(rng);
        double s_h = (s_ot + gain * x + own * e) / denom;
        a[i] = {v ? static_cast<float>(s_ot) : 1e30f, y, v};
        b[i] = {v ? static_cast<float>(s_h) : 1e30f, y, v};
    }
    const int k25 = static_cast<int>(0.25 * static_cast<double>(n_big));
    auto cmp = [](const Item & l, const Item & r) {
        if (l.v != r.v) return l.v < r.v;
        return l.s > r.s;
    };
    std::nth_element(a.begin(), a.begin() + k25, a.end(), cmp);
    std::nth_element(b.begin(), b.begin() + k25, b.end(), cmp);
    int ca = 0, cb = 0;
    for (int i = 0; i < k25; ++i) {
        ca += a[i].y;
        cb += b[i].y;
    }
    return static_cast<double>(cb - ca) / static_cast<double>(k25);
}

static TrueMulti eval_true_4m(RivalRegime regime, double wrong, double pull, double gain, double own, int n_threads) {
    // 4 independent draws of 1,000,000 items = 4,000,000 total items (1 wave on 4 threads; truth SE < 1e-4)
    static constexpr int N_DRAWS = 4;
    std::array<TrueMulti, N_DRAWS> outs{};
    std::vector<std::thread> ths;
    int nt = std::min(n_threads, N_DRAWS);
    for (int t = 0; t < nt; ++t) {
        ths.emplace_back([&, t]() {
            for (int d = t; d < N_DRAWS; d += nt) {
                outs[d] = eval_large_once(1001ULL + static_cast<uint64_t>(d) * 7919ULL,
                                          1000000, regime, wrong, pull, gain, own);
            }
        });
    }
    for (auto & th : ths) th.join();
    TrueMulti avg{};
    for (int d = 0; d < N_DRAWS; ++d) {
        avg.lead25_ot += outs[d].lead25_ot;
        avg.dauc_ot += outs[d].dauc_ot;
        for (int r = 0; r < 3; ++r) avg.grid_vs_r[r] += outs[d].grid_vs_r[r];
    }
    avg.lead25_ot /= N_DRAWS;
    avg.dauc_ot /= N_DRAWS;
    for (int r = 0; r < 3; ++r) avg.grid_vs_r[r] /= N_DRAWS;
    return avg;
}

struct CaseStats {
    RivalRegime regime;
    int n_boot;
    int n;
    double wrong, pull, own, goal_lead25, gain;
    TrueMulti truth;
    // Basic summary & miscoverage vs O+T
    double mg, sdg, grid_lo_miss, grid_hi_miss;
    double ma, sda, dauc_lo_miss, dauc_hi_miss;
    // Plain Estimand A (margin +0.020, +0.015) & Estimand B secondary
    double grid_pass_020_ot, grid_pass_020_all3, grid_null_020_ot;
    double grid_pass_015_ot, grid_pass_015_all3, grid_null_015_ot;
    double estB_015_nim005_ot, estB_015_nim005_all3;
    // Pre-selection (4-rule audit)
    std::array<double, 3> sel_freq; // fraction picking O+T, O, raw_logp
    double missel_rate;             // P(r_sel != true_strongest), where true_strongest=0 for hierarchy/near_tied, 0 for tied (no true mis-selection)
    double not_sot_rate;            // P(r_sel != 0)
    double overst_all_mean;         // E[true_grid(H, r_sel) - min_r true_grid(H, r)]
    double overst_when_missel_mean; // E[overst | r_sel != 0]
    double presel_pass_no_ni;
    std::array<double, 5> presel_pass_ni;     // for NI_DELTAS = {0.020, 0.015, 0.010, 0.005, 0.000}
    std::array<double, 5> presel_overst_pass; // E[overst | pass under NI_DELTAS[k]]
};

static CaseStats run_case(int cid, RivalRegime regime, int n_boot, int n,
                          double wrong, double pull, double own, double goal_lead25,
                          double gain, const TrueMulti & truth, int n_threads) {
    std::vector<PanelResult> res(N_PANELS);
    std::vector<std::thread> workers;
    for (int t = 0; t < n_threads; ++t) {
        workers.emplace_back([&, t]() {
            const int b = (N_PANELS * t) / n_threads;
            const int e = (N_PANELS * (t + 1)) / n_threads;
            for (int i = b; i < e; ++i) {
                const uint64_t seed_j = 1000000ULL * static_cast<uint64_t>(cid) + static_cast<uint64_t>(i) + 1ULL;
                const uint64_t seed_f = seed_j ^ 0x517cc1b727220a95ULL;
                std::mt19937_64 prng_f(seed_f);
                std::mt19937_64 prng_j(seed_j);
                Panel p_fit = draw_panel(prng_f, n, regime, wrong, pull, gain, own);
                Panel p_judge = draw_panel(prng_j, n, regime, wrong, pull, gain, own);
                res[i] = eval_panel(p_fit, p_judge, n_boot, seed_j ^ 0x9e3779b97f4a7c15ULL);
            }
        });
    }
    for (auto & th : workers) th.join();

    CaseStats cs{};
    cs.regime = regime; cs.n_boot = n_boot; cs.n = n;
    cs.wrong = wrong; cs.pull = pull; cs.own = own; cs.goal_lead25 = goal_lead25;
    cs.gain = gain; cs.truth = truth;

    double mg = 0, ma = 0;
    for (const auto & r : res) { mg += r.grid_ot; ma += r.dauc_ot; }
    mg /= N_PANELS; ma /= N_PANELS;
    double vg = 0, va = 0;
    for (const auto & r : res) {
        vg += (r.grid_ot - mg) * (r.grid_ot - mg);
        va += (r.dauc_ot - ma) * (r.dauc_ot - ma);
    }
    cs.mg = mg; cs.sdg = std::sqrt(vg / (N_PANELS - 1));
    cs.ma = ma; cs.sda = std::sqrt(va / (N_PANELS - 1));

    auto rate = [&](auto pred) {
        int c = 0;
        for (const auto & r : res) if (pred(r)) ++c;
        return static_cast<double>(c) / static_cast<double>(N_PANELS);
    };

    cs.grid_lo_miss = rate([&](const PanelResult & r) { return r.lo_grid[0] > truth.grid_vs_r[0]; });
    cs.grid_hi_miss = rate([&](const PanelResult & r) { return r.hi_grid[0] < truth.grid_vs_r[0]; });
    cs.dauc_lo_miss = rate([&](const PanelResult & r) { return r.lo_dauc[0] > truth.dauc_ot; });
    cs.dauc_hi_miss = rate([&](const PanelResult & r) { return r.hi_dauc[0] < truth.dauc_ot; });

    cs.grid_pass_020_ot = rate([](const PanelResult & r) { return r.lo_grid[0] > 0.020; });
    cs.grid_pass_020_all3 = rate([](const PanelResult & r) { return r.lo_grid_all3 > 0.020; });
    cs.grid_null_020_ot = rate([](const PanelResult & r) { return r.hi_grid[0] < 0.020; });

    cs.grid_pass_015_ot = rate([](const PanelResult & r) { return r.lo_grid[0] > 0.015; });
    cs.grid_pass_015_all3 = rate([](const PanelResult & r) { return r.lo_grid_all3 > 0.015; });
    cs.grid_null_015_ot = rate([](const PanelResult & r) { return r.hi_grid[0] < 0.015; });

    cs.estB_015_nim005_ot = rate([](const PanelResult & r) { return r.lo_dauc[0] > 0.015 && r.lo25[0] > -0.005; });
    cs.estB_015_nim005_all3 = rate([](const PanelResult & r) { return r.lo_dauc_all3 > 0.015 && r.lo25_all3 > -0.005; });

    const double min_true_grid = std::min({truth.grid_vs_r[0], truth.grid_vs_r[1], truth.grid_vs_r[2]});
    int sel_c[3] = {0, 0, 0};
    int not_sot_c = 0;
    double ov_sum = 0.0, ov_miss_sum = 0.0;
    for (const auto & r : res) {
        sel_c[r.r_sel] += 1;
        double ov = (regime == RivalRegime::TiedRivals) ? 0.0 : (truth.grid_vs_r[r.r_sel] - min_true_grid);
        ov_sum += ov;
        if (r.r_sel != 0) {
            not_sot_c += 1;
            ov_miss_sum += ov;
        }
    }
    for (int k = 0; k < 3; ++k) cs.sel_freq[k] = static_cast<double>(sel_c[k]) / N_PANELS;
    cs.not_sot_rate = static_cast<double>(not_sot_c) / N_PANELS;
    cs.missel_rate = (regime == RivalRegime::TiedRivals) ? 0.0 : cs.not_sot_rate;
    cs.overst_all_mean = ov_sum / N_PANELS;
    cs.overst_when_missel_mean = (not_sot_c > 0 && regime != RivalRegime::TiedRivals) ? (ov_miss_sum / not_sot_c) : 0.0;

    cs.presel_pass_no_ni = rate([](const PanelResult & r) { return r.lo_grid[r.r_sel] > 0.020; });
    for (size_t k = 0; k < NI_DELTAS.size(); ++k) {
        const double d_ni = NI_DELTAS[k];
        int p_cnt = 0;
        double ov_p_sum = 0.0;
        for (const auto & r : res) {
            if (r.lo_grid[r.r_sel] > 0.020 && r.lo_grid_other_min > -d_ni) {
                ++p_cnt;
                double ov = (regime == RivalRegime::TiedRivals) ? 0.0 : (truth.grid_vs_r[r.r_sel] - min_true_grid);
                ov_p_sum += ov;
            }
        }
        cs.presel_pass_ni[k] = static_cast<double>(p_cnt) / N_PANELS;
        cs.presel_overst_pass[k] = (p_cnt > 0) ? (ov_p_sum / p_cnt) : 0.0;
    }
    return cs;
}

static void write_case_json(FILE * fp, const CaseStats & c) {
    std::fprintf(
        fp,
        "{\"record_type\":\"g1_power_case_v6\",\"estimand_scope\":\"fitted_scorer_on_n_judge\","
        "\"rival_regime\":\"%s\",\"panels\":%d,\"boot\":%d,\"N_fit\":%d,\"N_judge\":%d,"
        "\"wrong\":%.1f,\"pull\":%.1f,\"own_noise\":%.1f,\"goal_lead25\":%.2f,\"gain\":%.4f,"
        "\"true_lead25_ot\":%.5f,\"true_grid_ot\":%.5f,\"true_grid_o\":%.5f,\"true_grid_lp\":%.5f,\"true_dauc_ot\":%.5f,"
        "\"grid_mean\":%.5f,\"grid_sd\":%.5f,\"grid_lo_miss\":%.4f,\"grid_hi_miss\":%.4f,"
        "\"dauc_mean\":%.5f,\"dauc_sd\":%.5f,\"dauc_lo_miss\":%.4f,\"dauc_hi_miss\":%.4f,"
        "\"grid_pass_020_ot\":%.4f,\"grid_pass_020_all3\":%.4f,\"grid_null_020_ot\":%.4f,"
        "\"grid_pass_015_ot\":%.4f,\"grid_pass_015_all3\":%.4f,\"grid_null_015_ot\":%.4f,"
        "\"estB_015_nim005_ot\":%.4f,\"estB_015_nim005_all3\":%.4f,"
        "\"presel_freq_ot\":%.4f,\"presel_freq_o\":%.4f,\"presel_freq_lp\":%.4f,"
        "\"presel_missel_rate\":%.4f,\"presel_not_sot_rate\":%.4f,"
        "\"presel_overst_all_mean\":%.5f,\"presel_overst_when_missel_mean\":%.5f,"
        "\"presel_pass_no_ni\":%.4f,"
        "\"presel_pass_ni_020\":%.4f,\"presel_pass_ni_015\":%.4f,\"presel_pass_ni_010\":%.4f,"
        "\"presel_pass_ni_005\":%.4f,\"presel_pass_ni_000\":%.4f,"
        "\"presel_overst_pass_ni_020\":%.5f,\"presel_overst_pass_ni_015\":%.5f,\"presel_overst_pass_ni_010\":%.5f,"
        "\"presel_overst_pass_ni_005\":%.5f,\"presel_overst_pass_ni_000\":%.5f}\n",
        regime_name(c.regime), N_PANELS, c.n_boot, c.n, c.n,
        c.wrong, c.pull, c.own, c.goal_lead25, c.gain,
        c.truth.lead25_ot, c.truth.grid_vs_r[0], c.truth.grid_vs_r[1], c.truth.grid_vs_r[2], c.truth.dauc_ot,
        c.mg, c.sdg, c.grid_lo_miss, c.grid_hi_miss,
        c.ma, c.sda, c.dauc_lo_miss, c.dauc_hi_miss,
        c.grid_pass_020_ot, c.grid_pass_020_all3, c.grid_null_020_ot,
        c.grid_pass_015_ot, c.grid_pass_015_all3, c.grid_null_015_ot,
        c.estB_015_nim005_ot, c.estB_015_nim005_all3,
        c.sel_freq[0], c.sel_freq[1], c.sel_freq[2],
        c.missel_rate, c.not_sot_rate,
        c.overst_all_mean, c.overst_when_missel_mean,
        c.presel_pass_no_ni,
        c.presel_pass_ni[0], c.presel_pass_ni[1], c.presel_pass_ni[2], c.presel_pass_ni[3], c.presel_pass_ni[4],
        c.presel_overst_pass[0], c.presel_overst_pass[1], c.presel_overst_pass[2], c.presel_overst_pass[3], c.presel_overst_pass[4]
    );
    std::fflush(fp);
}

} // namespace

int main(int argc, char ** argv) {
    if (argc != 3) {
        std::fprintf(stderr, "usage: %s <power_jsonl> <boot_calib_jsonl>\n", argv[0]);
        return 2;
    }

    FILE * f_pow = std::fopen(argv[1], "w");
    FILE * f_cal = std::fopen(argv[2], "w");
    if (!f_pow || !f_cal) {
        std::fprintf(stderr, "failed to open output files\n");
        return 1;
    }

    const int n_threads = std::min(MAX_THREADS, std::max(1, static_cast<int>(std::thread::hardware_concurrency())));
    struct Cfg { double wrong, pull, own; };
    std::vector<Cfg> cfgs = {
        {0.3, 1.2, 0.1}, {0.3, 1.2, 0.4},
        {0.5, 1.2, 0.1}, {0.5, 1.2, 0.4},
        {0.5, 0.6, 0.1}, {0.5, 0.6, 0.4},
    };

    int cid = 1;
    for (RivalRegime reg : {RivalRegime::Hierarchy, RivalRegime::NearTied, RivalRegime::TiedRivals}) {
        for (const auto & c : cfgs) {
            for (double goal_lead : {0.00, 0.02, 0.04, 0.06}) {
                // Bisect gain on 500,000 rows using fast O(N) nth_element so true_lead25_ot == goal_lead
                // (even at goal=0.00, own_noise > 0 requires a small positive gain to exactly tie O+T).
                double lo = 0.0, hi = 2.0;
                for (int it = 0; it < 13; ++it) {
                    double mid = 0.5 * (lo + hi);
                    if (eval_lead25_fast(11, 500000, reg, c.wrong, c.pull, mid, c.own) < goal_lead) lo = mid;
                    else hi = mid;
                }
                const double gain = 0.5 * (lo + hi);
                const TrueMulti truth = eval_true_4m(reg, c.wrong, c.pull, gain, c.own, n_threads);

                // Run N_judge=1250 for all 4 goals, and N_judge=1400 for {0.00, 0.02, 0.04} (direct apples-to-apples)
                std::vector<int> ns = (goal_lead == 0.06) ? std::vector<int>{1250} : std::vector<int>{1250, 1400};
                for (int n : ns) {
                    CaseStats cs = run_case(cid++, reg, N_BOOT_GRID, n, c.wrong, c.pull, c.own,
                                            goal_lead, gain, truth, n_threads);
                    write_case_json(f_pow, cs);

                    // Production B=4,000 calibration + false-pass audit at N_judge=1250 for null (0.00) and boundary (0.02)
                    if (n == 1250 && (goal_lead == 0.00 || goal_lead == 0.02)) {
                        CaseStats cal = run_case(cid + 20000, reg, N_BOOT_CALIB, n, c.wrong, c.pull, c.own,
                                                 goal_lead, gain, truth, n_threads);
                        write_case_json(f_cal, cal);
                    }
                }
            }
        }
    }

    std::fclose(f_pow);
    std::fclose(f_cal);
    return 0;
}
