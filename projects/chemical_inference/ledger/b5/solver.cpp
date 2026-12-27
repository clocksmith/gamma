#include <algorithm>
#include <array>
#include <charconv>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <string>
#include <tuple>
#include <utility>
#include <vector>

namespace {

using Score = std::int64_t;
constexpr int temperature_steps = 32;
constexpr int sweeps_per_step = 16;
constexpr int polish_passes = 16;

struct Edge {
    int i;
    int j;
    Score coupling;
};

struct Problem {
    std::vector<Score> fields;
    std::vector<Edge> edges;
    std::vector<std::vector<std::pair<int, Score>>> neighbors;
    std::array<double, temperature_steps> twice_beta;

    bool read(std::istream& input) {
        int n, m;
        if (!(input >> n >> m) || n <= 0 || m < 0) {
            return false;
        }
        fields.resize(n);
        for (auto& field : fields) {
            std::int32_t value;
            if (!(input >> value)) {
                return false;
            }
            field = value;
        }

        std::vector<Edge> listed_edges;
        listed_edges.reserve(m);
        for (int k = 0; k < m; ++k) {
            int i, j;
            std::int32_t value;
            if (!(input >> i >> j >> value) || i < 0 || i >= n || j < 0 || j >= n) {
                return false;
            }
            // A self coupling adds the same constant to every state.
            if (i != j) {
                listed_edges.push_back({std::min(i, j), std::max(i, j), value});
            }
        }
        std::sort(listed_edges.begin(), listed_edges.end(), [](const Edge& a, const Edge& b) {
            return std::tie(a.i, a.j) < std::tie(b.i, b.j);
        });
        for (const Edge& edge : listed_edges) {
            if (!edges.empty() && edges.back().i == edge.i && edges.back().j == edge.j) {
                edges.back().coupling += edge.coupling;
            } else {
                edges.push_back(edge);
            }
        }

        neighbors.resize(n);
        double absolute_coupling = 0.0;
        for (const auto& [i, j, coupling] : edges) {
            neighbors[i].emplace_back(j, coupling);
            neighbors[j].emplace_back(i, coupling);
            absolute_coupling += static_cast<double>(std::abs(coupling));
        }
        double scale = 1.0;
        if (absolute_coupling > 0.0) {
            scale = absolute_coupling / edges.size();
        }
        for (int step = 0; step < temperature_steps; ++step) {
            const double fraction = static_cast<double>(step) / (temperature_steps - 1);
            const double temperature = 3.5 * scale * std::pow(0.02, fraction);
            twice_beta[step] = 2.0 / temperature;
        }
        return true;
    }
};

struct Random {
    std::uint64_t state;

    std::uint64_t next() {
        // SplitMix64. Unsigned arithmetic wraps modulo 2^64.
        std::uint64_t value = (state += 0x9e3779b97f4a7c15ULL);
        value = (value ^ (value >> 30)) * 0xbf58476d1ce4e5b9ULL;
        value = (value ^ (value >> 27)) * 0x94d049bb133111ebULL;
        return value ^ (value >> 31);
    }

    int vertex(int n) {
        return static_cast<int>(((next() >> 32) * n) >> 32);
    }

    double unit() {
        return static_cast<double>(next() >> 11) * 0x1p-53;
    }
};

struct State {
    const Problem& problem;
    std::vector<int> spins;
    std::vector<Score> local;
    Score score = 0;

    State(const Problem& input, Random& rng)
        : problem(input), spins(input.fields.size()), local(input.fields) {
        for (std::size_t i = 0; i < spins.size(); ++i) {
            spins[i] = (rng.next() >> 63) ? 1 : -1;
            score += input.fields[i] * spins[i];
        }
        for (const auto& [i, j, coupling] : input.edges) {
            local[i] += coupling * spins[j];
            local[j] += coupling * spins[i];
            score += coupling * spins[i] * spins[j];
        }
    }

    Score half_gain(int i) const {
        return -spins[i] * local[i];
    }

    void flip(int i) {
        score += 2 * half_gain(i);
        spins[i] = -spins[i];
        for (const auto& [j, coupling] : problem.neighbors[i]) {
            local[j] += 2 * coupling * spins[i];
        }
    }
};

std::vector<int> solve(const Problem& problem, std::uint64_t seed) {
    Random rng{seed};
    State state(problem, rng);
    const int n = static_cast<int>(state.spins.size());
    Score best_score = state.score;
    std::vector<int> best_spins = state.spins;

    for (double twice_beta : problem.twice_beta) {
        for (int sweep = 0; sweep < sweeps_per_step; ++sweep) {
            for (int attempt = 0; attempt < n; ++attempt) {
                const int i = rng.vertex(n);
                const Score gain = state.half_gain(i);
                if (gain >= 0 || rng.unit() < std::exp(twice_beta * gain)) {
                    state.flip(i);
                    if (state.score > best_score) {
                        best_score = state.score;
                        best_spins = state.spins;
                    }
                }
            }
        }
    }

    // Reconstruct local fields for the best observed state before polishing.
    state.spins = best_spins;
    state.score = best_score;
    state.local = problem.fields;
    for (const auto& [i, j, coupling] : problem.edges) {
        state.local[i] += coupling * state.spins[j];
        state.local[j] += coupling * state.spins[i];
    }
    for (int pass = 0; pass < polish_passes; ++pass) {
        for (int i = 0; i < n; ++i) {
            if (state.half_gain(i) > 0) {
                state.flip(i);
            }
        }
        for (const auto& [i, j, coupling] : problem.edges) {
            // The two individual gains count the unchanged pair interaction twice.
            const Score correction = 2 * coupling * state.spins[i] * state.spins[j];
            if (state.half_gain(i) + state.half_gain(j) + correction > 0) {
                state.flip(i);
                state.flip(j);
            }
        }
    }
    return state.spins;
}

}  // namespace

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    Problem problem;
    if (!problem.read(std::cin)) {
        std::cerr << "invalid graph input\n";
        return 1;
    }

    std::string token;
    while (std::cin >> token) {
        std::uint64_t seed;
        const char* begin = token.data() + (token.front() == '+');
        const char* end = token.data() + token.size();
        const auto [parsed, error] = std::from_chars(begin, end, seed);
        if (error != std::errc{} || parsed != end) {
            std::cerr << "invalid unsigned seed\n";
            return 1;
        }
        const auto spins = solve(problem, seed);
        for (std::size_t i = 0; i < spins.size(); ++i) {
            if (i) {
                std::cout << ' ';
            }
            std::cout << (spins[i] == 1 ? "+1" : "-1");
        }
        std::cout << '\n' << std::flush;
    }
    return std::cin.eof() && std::cout ? 0 : 1;
}
