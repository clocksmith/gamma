// Focused 4-rival power check at N_judge=1,250 for G1 v6 (adding "O+T, no extras").
//
// Evaluates Estimand A (grid_10_40 > +0.020) against ALL FOUR pre-registered rivals simultaneously:
//   {O+T, O, O+T_no_extras, raw_log_probability}
// across BOTH hierarchy (s_ot=z, s_ot0=sqrt(0.92)z+sqrt(0.08)u0, s_o=sqrt(0.85)z+sqrt(0.15)u1,
// s_lp=sqrt(0.70)z+sqrt(0.30)u2) and worst-case tied_rivals (all 4 rivals = sqrt(0.85)z+sqrt(0.15)u_k).
//
// Compile: clang++ -O3 -std=c++17 -Wall -Wextra -pthread g1_power_4rival_check.cpp -o g1_power_4rival_check
// Run:     nice -n 10 ./g1_power_4rival_check g1_power_4rival_check.jsonl

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <numeric>
#include <random>
#include <thread>
#include <vector>

namespace {

static constexpr double INVALID_RATE = 0.03;
static constexpr double PAIRED_RATE = 0.02;
static constexpr int N_JUDGE = 1250;
static constexpr int N_PANELS = 2000;
static constexpr int N_BOOT = 1000;
static constexpr int MAX_THREADS = 4;
static constexpr std::array<double, 6> QGRID = {0.10, 0.15, 0.20, 0.25, 0.30, 0.40};

struct FastRng {
    uint64_t s[4];
    static inline uint64_t sm64(uint64_t & x) {
        uint64_t z = (x += 0x9e3779b97f4a7c15ULL);
        z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
        z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
        return z ^ (z >> 31);
    }
    explicit FastRng(uint64_t seed) { for (int i = 0; i < 4; ++i) s[i] = sm64(seed); }
    static inline uint64_t rotl(uint64_t x, int k) { return (x << k) | (x >> (64 - k)); }
    inline uint64_t next() {
        uint64_t r = rotl(s[1] * 5, 7) * 9, t = s[1] << 17;
        s[2] ^= s[0]; s[3] ^= s[1]; s[1] ^= s[2]; s[0] ^= s[3]; s[2] ^= t; s[3] = rotl(s[3], 45);
        return r;
    }
    inline int uniform_int(uint32_t bound) {
        uint32_t x = static_cast<uint32_t>(next() >> 32);
        uint64_t m = static_cast<uint64_t>(x) * bound;
        uint32_t l = static_cast<uint32_t>(m);
        if (l < bound) {
            uint32_t t = (-bound) % bound;
            while (l < t) { x = static_cast<uint32_t>(next() >> 32); m = static_cast<uint64_t>(x) * bound; l = static_cast<uint32_t>(m); }
        }
        return static_cast<int>(m >> 32);
    }
};

struct Entry { uint16_t idx; uint8_t y; };
struct Arm { std::vector<Entry> ent; };

static double eval_grid_weighted(const Arm & a, const uint16_t * __restrict cnt, int tot) {
    int kq[6];
    for (int m = 0; m < 6; ++m) kq[m] = std::max(1, static_cast<int>(QGRID[m] * static_cast<double>(tot)));
    int qp = 0, seen = 0, caught = 0, cat[6] = {0, 0, 0, 0, 0, 0};
    for (const auto & e : a.ent) {
        int c = cnt[e.idx];
        int prev = seen;
        seen += c;
        if (__builtin_expect(seen >= kq[qp], 0)) {
            while (qp < 6 && seen >= kq[qp]) {
                int take = kq[qp] - prev;
                cat[qp] = caught + (e.y ? take : 0);
                ++qp;
            }
            if (qp == 6) break;
        }
        caught += (c & -static_cast<int>(e.y));
    }
    double s = 0.0;
    for (int m = 0; m < 6; ++m) s += static_cast<double>(cat[m]) / static_cast<double>(kq[m]);
    return s / 6.0;
}

static double eval_lead25_fast(uint64_t seed, int n_big, bool tied, double wrong, double pull, double gain, double own) {
    std::mt19937_64 rng(seed);
    std::normal_distribution<double> nd(0.0, 1.0);
    std::uniform_real_distribution<double> ud(0.0, 1.0);
    double shift = std::log(wrong / (1.0 - wrong)) * 1.25;
    double denom = std::sqrt(1.0 + gain * gain + own * own);
    double sq85 = std::sqrt(0.85), sq15 = std::sqrt(0.15);
    struct It { float s; uint8_t y; uint8_t v; };
    std::vector<It> a(n_big), b(n_big);
    for (int i = 0; i < n_big; ++i) {
        double z = nd(rng), x = nd(rng), e = nd(rng);
        double u = std::clamp(ud(rng), 1e-12, 1.0 - 1e-12);
        double logis = std::log(u / (1.0 - u));
        uint8_t v = (ud(rng) >= INVALID_RATE) ? 1 : 0;
        uint8_t y = v ? static_cast<uint8_t>((pull * z + x + shift + logis > 0.0) ? 1 : 0) : 1;
        double s_ot = tied ? (sq85 * z + sq15 * nd(rng)) : z;
        double s_h = (s_ot + gain * x + own * e) / denom;
        a[i] = {v ? static_cast<float>(s_ot) : 1e30f, y, v};
        b[i] = {v ? static_cast<float>(s_h) : 1e30f, y, v};
    }
    int k25 = static_cast<int>(0.25 * n_big);
    auto cmp = [](const It & l, const It & r) { return l.v != r.v ? l.v < r.v : l.s > r.s; };
    std::nth_element(a.begin(), a.begin() + k25, a.end(), cmp);
    std::nth_element(b.begin(), b.begin() + k25, b.end(), cmp);
    int ca = 0, cb = 0;
    for (int i = 0; i < k25; ++i) { ca += a[i].y; cb += b[i].y; }
    return static_cast<double>(cb - ca) / static_cast<double>(k25);
}

static inline double qsort_val(std::vector<double> & v, double q) {
    std::sort(v.begin(), v.end());
    double pos = q * static_cast<double>(v.size() - 1);
    int lo = static_cast<int>(std::floor(pos)), hi = static_cast<int>(std::ceil(pos));
    return v[lo] * (1.0 - (pos - lo)) + v[hi] * (pos - lo);
}

} // namespace

int main(int argc, char ** argv) {
    if (argc != 2) return 2;
    FILE * fp = std::fopen(argv[1], "w");
    if (!fp) return 1;

    const int nt = std::min(MAX_THREADS, std::max(1, static_cast<int>(std::thread::hardware_concurrency())));
    struct Cfg { double wrong, pull, own; };
    std::vector<Cfg> cfgs = {
        {0.3, 1.2, 0.1}, {0.3, 1.2, 0.4},
        {0.5, 1.2, 0.1}, {0.5, 1.2, 0.4},
        {0.5, 0.6, 0.1}, {0.5, 0.6, 0.4},
    };
    const double sq92 = std::sqrt(0.92), sq08 = std::sqrt(0.08);
    const double sq85 = std::sqrt(0.85), sq15 = std::sqrt(0.15);
    const double sq70 = std::sqrt(0.70), sq30 = std::sqrt(0.30);

    int cid = 1;
    for (bool tied : {false, true}) {
        for (const auto & c : cfgs) {
            for (double goal : {0.02, 0.04}) {
                double lo = 0.0, hi = 2.0;
                for (int it = 0; it < 13; ++it) {
                    double mid = 0.5 * (lo + hi);
                    if (eval_lead25_fast(11, 500000, tied, c.wrong, c.pull, mid, c.own) < goal) lo = mid;
                    else hi = mid;
                }
                const double gain = 0.5 * (lo + hi);
                const double shift = std::log(c.wrong / (1.0 - c.wrong)) * 1.25;
                const double denom = std::sqrt(1.0 + gain * gain + c.own * c.own);
                const int kp = static_cast<int>(N_JUDGE * PAIRED_RATE / 2.0);
                const uint32_t ng = static_cast<uint32_t>(N_JUDGE - kp);

                std::vector<int> p_ot(N_PANELS), p_all3(N_PANELS), p_all4(N_PANELS);
                std::vector<std::thread> ths;
                for (int t = 0; t < nt; ++t) {
                    ths.emplace_back([&, t]() {
                        int b0 = (N_PANELS * t) / nt, e0 = (N_PANELS * (t + 1)) / nt;
                        std::vector<uint16_t> cnt(N_JUDGE);
                        std::array<std::vector<double>, 4> bd;
                        for (int r = 0; r < 4; ++r) bd[r].resize(N_BOOT);
                        for (int pid = b0; pid < e0; ++pid) {
                            uint64_t seed = 3000000ULL * static_cast<uint64_t>(cid) + static_cast<uint64_t>(pid) + 1ULL;
                            std::mt19937_64 rng(seed);
                            std::normal_distribution<double> nd(0.0, 1.0);
                            std::uniform_real_distribution<double> ud(0.0, 1.0);
                            std::vector<double> z(N_JUDGE), x(N_JUDGE), en(N_JUDGE), u0(N_JUDGE), u1(N_JUDGE), u2(N_JUDGE), u3(N_JUDGE);
                            for (int i = 0; i < N_JUDGE; ++i) {
                                z[i]=nd(rng); x[i]=nd(rng); en[i]=nd(rng); u0[i]=nd(rng); u1[i]=nd(rng); u2[i]=nd(rng); u3[i]=nd(rng);
                            }
                            for (int i = 0; i < kp; ++i) {
                                z[i]=z[kp+i]; x[i]=x[kp+i]; en[i]=en[kp+i]; u0[i]=u0[kp+i]; u1[i]=u1[kp+i]; u2[i]=u2[kp+i]; u3[i]=u3[kp+i];
                            }
                            std::vector<uint8_t> y(N_JUDGE), v(N_JUDGE);
                            std::vector<int> tie(N_JUDGE);
                            std::iota(tie.begin(), tie.end(), 0);
                            std::shuffle(tie.begin(), tie.end(), rng);
                            std::array<std::vector<double>, 5> sc;
                            for (int a = 0; a < 5; ++a) sc[a].resize(N_JUDGE);
                            for (int i = 0; i < N_JUDGE; ++i) {
                                double u = std::clamp(ud(rng), 1e-12, 1.0 - 1e-12);
                                double logis = std::log(u / (1.0 - u));
                                uint8_t vi = (ud(rng) >= INVALID_RATE) ? 1 : 0;
                                v[i] = vi;
                                y[i] = vi ? static_cast<uint8_t>((c.pull * z[i] + x[i] + shift + logis > 0.0) ? 1 : 0) : 1;
                                if (!vi) {
                                    for (int a = 0; a < 5; ++a) sc[a][i] = 1e30;
                                } else if (!tied) {
                                    double s_ot = z[i];
                                    double s_o = sq85 * z[i] + sq15 * u1[i];
                                    double s_lp = sq70 * z[i] + sq30 * u2[i];
                                    double s_ot0 = sq92 * z[i] + sq08 * u0[i]; // O+T, no extras (between O+T and O)
                                    sc[0][i] = (s_ot + gain * x[i] + c.own * en[i]) / denom;
                                    sc[1][i] = s_ot;
                                    sc[2][i] = s_o;
                                    sc[3][i] = s_lp;
                                    sc[4][i] = s_ot0;
                                } else {
                                    double s_ot = sq85 * z[i] + sq15 * u0[i];
                                    sc[0][i] = (s_ot + gain * x[i] + c.own * en[i]) / denom;
                                    sc[1][i] = s_ot;
                                    sc[2][i] = sq85 * z[i] + sq15 * u1[i];
                                    sc[3][i] = sq85 * z[i] + sq15 * u2[i];
                                    sc[4][i] = sq85 * z[i] + sq15 * u3[i];
                                }
                            }
                            std::array<Arm, 5> arms;
                            std::vector<int> ord(N_JUDGE);
                            for (int a = 0; a < 5; ++a) {
                                std::iota(ord.begin(), ord.end(), 0);
                                std::sort(ord.begin(), ord.end(), [&](int i, int j) {
                                    if (v[i] != v[j]) return v[i] < v[j];
                                    if (sc[a][i] != sc[a][j]) return sc[a][i] > sc[a][j];
                                    return tie[i] < tie[j];
                                });
                                arms[a].ent.resize(N_JUDGE);
                                for (int k = 0; k < N_JUDGE; ++k) arms[a].ent[k] = {static_cast<uint16_t>(ord[k]), y[ord[k]]};
                            }
                            FastRng brng(seed ^ 0x9e3779b97f4a7c15ULL);
                            for (int b = 0; b < N_BOOT; ++b) {
                                std::memset(cnt.data(), 0, N_JUDGE * sizeof(uint16_t));
                                int tot = 0;
                                for (uint32_t g = 0; g < ng; ++g) {
                                    int idx = brng.uniform_int(ng);
                                    if (idx < kp) { cnt[idx] += 1; cnt[kp + idx] += 1; tot += 2; }
                                    else { cnt[kp + idx] += 1; tot += 1; }
                                }
                                double gh = eval_grid_weighted(arms[0], cnt.data(), tot);
                                for (int r = 0; r < 4; ++r) bd[r][b] = gh - eval_grid_weighted(arms[r + 1], cnt.data(), tot);
                            }
                            double lo_r[4];
                            for (int r = 0; r < 4; ++r) lo_r[r] = qsort_val(bd[r], 0.05);
                            p_ot[pid] = (lo_r[0] > 0.020) ? 1 : 0;
                            p_all3[pid] = (std::min({lo_r[0], lo_r[1], lo_r[2]}) > 0.020) ? 1 : 0;
                            p_all4[pid] = (std::min({lo_r[0], lo_r[1], lo_r[2], lo_r[3]}) > 0.020) ? 1 : 0;
                        }
                    });
                }
                for (auto & th : ths) th.join();
                ++cid;
                auto avg = [](const std::vector<int> & vec) {
                    int s = 0; for (int x : vec) s += x; return static_cast<double>(s) / static_cast<double>(vec.size());
                };
                std::fprintf(
                    fp,
                    "{\"record_type\":\"g1_power_4rival_check\",\"rival_regime\":\"%s\",\"N_judge\":%d,"
                    "\"panels\":%d,\"boot\":%d,\"wrong\":%.1f,\"pull\":%.1f,\"own_noise\":%.1f,\"goal_lead25\":%.2f,"
                    "\"grid_pass_020_ot\":%.4f,\"grid_pass_020_all3\":%.4f,\"grid_pass_020_all4\":%.4f}\n",
                    tied ? "tied_rivals" : "hierarchy", N_JUDGE, N_PANELS, N_BOOT,
                    c.wrong, c.pull, c.own, goal, avg(p_ot), avg(p_all3), avg(p_all4)
                );
                std::fflush(fp);
            }
        }
    }
    std::fclose(fp);
    return 0;
}
