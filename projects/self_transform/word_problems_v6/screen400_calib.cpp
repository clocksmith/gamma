// Stage 1 400-question screen futility-bar calibration for G1 v6.
//
// Calibrates the Stage 1 (N=400, excluded from Stage 2 N_fit & N_judge) futility-only stop bars:
//   1. Oracle headroom above O+T on the Estimand A 10-40% grid across (wrong, pull) regimes.
//   2. False-stop rate (when true 5-fold CV lead at n_train=320 corresponds to a Stage-2
//      target lead of +0.04 shrunk by RMT factor 0.55..0.85, i.e., +0.022..+0.035) vs
//      true-stop rate (when H is pure noise: true CV lead <= 0.000, or weak +0.010).
//
// Uses exact margin.py DGP (INVALID=0.03, PAIRED=0.02), 10,000 panels per config, max 4 threads.
//
// Compile: clang++ -O3 -std=c++17 -pthread screen400_calib.cpp -o screen400_calib
// Run:     nice -n 10 ./screen400_calib screen400_calib.jsonl

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <numeric>
#include <random>
#include <thread>
#include <vector>

namespace {

static constexpr double INVALID_RATE = 0.03;
static constexpr double PAIRED_RATE = 0.02;
static constexpr int N_SCREEN = 400;
static constexpr int N_PANELS = 10000;
static constexpr int MAX_THREADS = 4;
static constexpr std::array<double, 6> QGRID = {0.10, 0.15, 0.20, 0.25, 0.30, 0.40};

struct Metrics {
    double grid;
    double auc;
    double oracle_grid;
};

static Metrics eval_scores(const std::vector<double> & s, const std::vector<uint8_t> & y,
                           const std::vector<uint8_t> & valid, const std::vector<int> & tie) {
    const int n = static_cast<int>(s.size());
    std::vector<int> ord(n);
    std::iota(ord.begin(), ord.end(), 0);
    std::sort(ord.begin(), ord.end(), [&](int i, int j) {
        if (valid[i] != valid[j]) return valid[i] < valid[j];
        if (s[i] != s[j]) return s[i] > s[j];
        return tie[i] < tie[j];
    });
    int kq[6];
    for (int m = 0; m < 6; ++m) kq[m] = std::max(1, static_cast<int>(QGRID[m] * static_cast<double>(n)));

    int q_ptr = 0, caught = 0, caught_at[6] = {0, 0, 0, 0, 0, 0};
    long long pos_before = 0, n1 = 0, n0 = 0, conc2 = 0, g_pos = 0, g_neg = 0;
    for (int t = 0; t < n; ++t) {
        int i = ord[t];
        bool same = (t > 0) && (valid[i] == valid[ord[t - 1]]) && (!valid[i] || s[i] == s[ord[t - 1]]);
        if (!same && (g_pos | g_neg)) {
            conc2 += 2 * pos_before * g_neg + g_pos * g_neg;
            pos_before += g_pos;
            n1 += g_pos;
            n0 += g_neg;
            g_pos = 0;
            g_neg = 0;
        }
        if (y[i]) { ++g_pos; ++caught; } else { ++g_neg; }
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
    double auc = (n1 > 0 && n0 > 0)
        ? static_cast<double>(conc2) / (2.0 * static_cast<double>(n1) * static_cast<double>(n0))
        : 0.5;
    double gsum = 0.0, osum = 0.0;
    for (int m = 0; m < 6; ++m) {
        gsum += static_cast<double>(caught_at[m]) / static_cast<double>(kq[m]);
        osum += static_cast<double>(std::min<long long>(n1, kq[m])) / static_cast<double>(kq[m]);
    }
    return {gsum / 6.0, auc, osum / 6.0};
}

static std::pair<double, double> eval_large_grid(double wrong, double pull, double gain, double own) {
    const int n = 1000000;
    std::mt19937_64 rng(777);
    std::normal_distribution<double> nd(0.0, 1.0);
    std::uniform_real_distribution<double> ud(0.0, 1.0);
    const double shift = std::log(wrong / (1.0 - wrong)) * 1.25;
    const double denom = std::sqrt(1.0 + gain * gain + own * own);

    std::vector<double> s_ot(n), s_h(n);
    std::vector<uint8_t> y(n), v(n);
    std::vector<int> tie(n);
    std::iota(tie.begin(), tie.end(), 0);
    for (int i = 0; i < n; ++i) {
        double z = nd(rng), x = nd(rng), e = nd(rng);
        double u = std::clamp(ud(rng), 1e-12, 1.0 - 1e-12);
        double logis = std::log(u / (1.0 - u));
        uint8_t vi = (ud(rng) >= INVALID_RATE) ? 1 : 0;
        v[i] = vi;
        y[i] = vi ? static_cast<uint8_t>((pull * z + x + shift + logis > 0.0) ? 1 : 0) : 1;
        s_ot[i] = vi ? z : 1e30;
        s_h[i] = vi ? ((z + gain * x + own * e) / denom) : 1e30;
    }
    Metrics mot = eval_scores(s_ot, y, v, tie);
    Metrics mh = eval_scores(s_h, y, v, tie);
    return {mh.grid - mot.grid, mh.auc - mot.auc};
}

} // namespace

int main(int argc, char ** argv) {
    if (argc != 2) {
        std::fprintf(stderr, "usage: %s <out_jsonl>\n", argv[0]);
        return 2;
    }
    FILE * fp = std::fopen(argv[1], "w");
    if (!fp) return 1;

    const int n_threads = std::min(MAX_THREADS, std::max(1, static_cast<int>(std::thread::hardware_concurrency())));
    struct Cfg { double wrong, pull, own; };
    std::vector<Cfg> cfgs = {
        {0.2, 1.2, 0.1}, {0.2, 1.2, 0.4},
        {0.3, 1.2, 0.1}, {0.3, 1.2, 0.4},
        {0.5, 1.2, 0.1}, {0.5, 1.2, 0.4},
        {0.5, 0.6, 0.1}, {0.5, 0.6, 0.4},
    };

    int cid = 1;
    for (const auto & c : cfgs) {
        for (double target_grid : {0.000, 0.010, 0.020, 0.025, 0.030, 0.035}) {
            double gain = 0.0;
            if (target_grid > 0.0) {
                double lo = 0.0, hi = 2.5;
                for (int it = 0; it < 14; ++it) {
                    double mid = 0.5 * (lo + hi);
                    if (eval_large_grid(c.wrong, c.pull, mid, c.own).first < target_grid) lo = mid;
                    else hi = mid;
                }
                gain = 0.5 * (lo + hi);
            }
            auto [true_grid, true_dauc] = eval_large_grid(c.wrong, c.pull, gain, c.own);

            std::vector<double> dgrids(N_PANELS), daucs(N_PANELS), ohead(N_PANELS), pwr(N_PANELS);
            std::vector<std::thread> ths;
            const double shift = std::log(c.wrong / (1.0 - c.wrong)) * 1.25;
            const double denom = std::sqrt(1.0 + gain * gain + c.own * c.own);
            const int kp = static_cast<int>(N_SCREEN * PAIRED_RATE / 2.0);

            for (int t = 0; t < n_threads; ++t) {
                ths.emplace_back([&, t]() {
                    const int b = (N_PANELS * t) / n_threads;
                    const int e = (N_PANELS * (t + 1)) / n_threads;
                    std::vector<double> z(N_SCREEN), x(N_SCREEN), en(N_SCREEN), s_ot(N_SCREEN), s_h(N_SCREEN);
                    std::vector<uint8_t> y(N_SCREEN), v(N_SCREEN);
                    std::vector<int> tie(N_SCREEN);
                    std::normal_distribution<double> nd(0.0, 1.0);
                    std::uniform_real_distribution<double> ud(0.0, 1.0);
                    for (int p = b; p < e; ++p) {
                        std::mt19937_64 rng(900000ULL * static_cast<uint64_t>(cid) + static_cast<uint64_t>(p) + 1ULL);
                        for (int i = 0; i < N_SCREEN; ++i) { z[i] = nd(rng); x[i] = nd(rng); en[i] = nd(rng); }
                        for (int i = 0; i < kp; ++i) { z[i] = z[kp + i]; x[i] = x[kp + i]; en[i] = en[kp + i]; }
                        std::iota(tie.begin(), tie.end(), 0);
                        std::shuffle(tie.begin(), tie.end(), rng);
                        int nw = 0;
                        for (int i = 0; i < N_SCREEN; ++i) {
                            double u = std::clamp(ud(rng), 1e-12, 1.0 - 1e-12);
                            double logis = std::log(u / (1.0 - u));
                            uint8_t vi = (ud(rng) >= INVALID_RATE) ? 1 : 0;
                            v[i] = vi;
                            y[i] = vi ? static_cast<uint8_t>((c.pull * z[i] + x[i] + shift + logis > 0.0) ? 1 : 0) : 1;
                            if (y[i]) ++nw;
                            s_ot[i] = vi ? z[i] : 1e30;
                            s_h[i] = vi ? ((z[i] + gain * x[i] + c.own * en[i]) / denom) : 1e30;
                        }
                        Metrics mot = eval_scores(s_ot, y, v, tie);
                        Metrics mh = eval_scores(s_h, y, v, tie);
                        dgrids[p] = mh.grid - mot.grid;
                        daucs[p] = mh.auc - mot.auc;
                        ohead[p] = mot.oracle_grid - mot.grid;
                        pwr[p] = static_cast<double>(nw) / static_cast<double>(N_SCREEN);
                    }
                });
            }
            for (auto & th : ths) th.join();
            ++cid;

            auto mean = [](const std::vector<double> & a) {
                double s = 0.0; for (double x : a) s += x; return s / static_cast<double>(a.size());
            };
            auto rate = [&](auto pred) {
                int cnt = 0;
                for (int p = 0; p < N_PANELS; ++p) if (pred(p)) ++cnt;
                return static_cast<double>(cnt) / static_cast<double>(N_PANELS);
            };

            std::fprintf(
                fp,
                "{\"record_type\":\"screen400_calib_row\",\"N_screen\":%d,\"panels\":%d,"
                "\"wrong\":%.1f,\"pull\":%.1f,\"own_noise\":%.1f,\"target_cv_grid\":%.3f,"
                "\"true_cv_grid\":%.5f,\"true_cv_dauc\":%.5f,"
                "\"mean_p_wrong\":%.4f,\"mean_oracle_grid_headroom\":%.4f,"
                "\"stop_grid_le_m005\":%.4f,\"stop_grid_le_000\":%.4f,\"stop_grid_le_p005\":%.4f,"
                "\"stop_dauc_le_000\":%.4f,\"stop_both_le_000\":%.4f,\"stop_both_le_m005\":%.4f,"
                "\"stop_dauc_le_000_and_grid_le_p005\":%.4f}\n",
                N_SCREEN, N_PANELS, c.wrong, c.pull, c.own, target_grid,
                true_grid, true_dauc,
                mean(pwr), mean(ohead),
                rate([&](int p) { return dgrids[p] <= -0.005; }),
                rate([&](int p) { return dgrids[p] <= 0.000; }),
                rate([&](int p) { return dgrids[p] <= 0.005; }),
                rate([&](int p) { return daucs[p] <= 0.000; }),
                rate([&](int p) { return dgrids[p] <= 0.000 && daucs[p] <= 0.000; }),
                rate([&](int p) { return dgrids[p] <= -0.005 && daucs[p] <= -0.005; }),
                rate([&](int p) { return dgrids[p] <= 0.005 && daucs[p] <= 0.000; })
            );
            std::fflush(fp);
        }
    }

    std::fclose(fp);
    return 0;
}
