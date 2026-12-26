"""Checks on the stochastic part of Model A and on claim A5. Standard library only."""
from __future__ import annotations

import json
import math
import random
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEV = HERE.parent / "cases" / "dev"
sys.path.insert(0, str(HERE))

import chain  # noqa: E402
import gillespie  # noqa: E402
import model_a  # noqa: E402
import relax  # noqa: E402
import stats  # noqa: E402
from test_model_a import KINETICS, random_system  # noqa: E402


def load(name: str) -> dict:
    return json.loads((DEV / f"{name}.json").read_text())


def prepared(name: str):
    case = load(name)
    system = model_a.compile_case(case)
    return case, system, [-v for v in model_a.target_logs(case)]


def energy_by_microstate(built: chain.Chain, energy: list[float]) -> list[float]:
    return [energy[sum(a << i for i, a in enumerate(state[0]))] for state in built.states]


class Statistics(unittest.TestCase):
    def test_chi_square_tail(self):
        for statistic, freedom, tail in ((3.841458820694124, 1, 0.05), (18.307038053275146, 10, 0.05), (5.991464547107979, 2, 0.05), (149.4492527, 100, 0.001)):
            self.assertAlmostEqual(stats.chi_square_tail(statistic, freedom), tail, places=7)
        self.assertAlmostEqual(stats.chi_square_tail(4.0, 2), math.exp(-2.0), places=14)

    def test_pooling_keeps_every_count(self):
        statistic, freedom = stats.pooled_chi_square([3, 3, 10, 1], [2.0, 4.0, 10.0, 1.0])
        self.assertEqual((statistic, freedom), (0.0, 1))

    def test_autocorrelation_time_of_a_known_process(self):
        rng, rho, x, series = random.Random(2), 0.8, 0.0, []
        for _ in range(100000):
            x = rho * x + math.sqrt(1 - rho * rho) * rng.gauss(0.0, 1.0)
            series.append(x)
        self.assertAlmostEqual(stats.autocorrelation_time(series), (1 + rho) / (1 - rho), delta=0.7)


class EventTables(unittest.TestCase):
    def test_tables_match_the_explicit_chain(self):
        """The fast tables and the listed transitions are written separately and must give the same rates."""
        system = random_system(random.Random(4), 2, [(0, 1)], 0.05)
        code = {chain.EMPTY: 0, 0: 1, 1: 2, chain.FOREIGN: 3}
        checked = 0
        for state in chain.microstates(system):
            spins, (now,), bound = state
            pair = 2 * spins[0] + spins[1]
            local = gillespie.BRIDGED if now == chain.BRIDGED else code[now[0]] + 4 * code[now[1]]
            fast = {new: rate for rate, new, _, _ in gillespie.edge_moves(system.edges[0], pair, local, KINETICS)}
            slow = {}
            for (to_spins, (to,), to_bound), rate in chain.transitions(system, KINETICS, state):
                if to_spins == spins and to_bound == bound:
                    slow[gillespie.BRIDGED if to == chain.BRIDGED else code[to[0]] + 4 * code[to[1]]] = rate
            self.assertEqual(fast, slow)
            checked += 1
        self.assertEqual(checked, 4 * 17 * 4)

    def test_held_counts_and_rates_stay_consistent(self):
        """After many events the running tallies equal a recount from the state."""
        case, system, _ = prepared("dev-k33")
        sim = gillespie.Simulator(system, case["kinetics"], random.Random(8))
        for _ in range(50):
            sim.advance(1, 3.0)
            held = list(sim.bound)
            for e, key in zip(system.edges, sim.keys):
                pair, local = divmod(key, gillespie.KEYS)
                self.assertEqual(pair, 2 * (sim.state >> e.i & 1) + (sim.state >> e.j & 1))
                held[e.i] += local == gillespie.BRIDGED or local & 3 > 0
                held[e.j] += local == gillespie.BRIDGED or local >> 2 > 0
            self.assertEqual(held, sim.held)
            self.assertEqual([r > 0 for r in sim.rates[-system.n:]], [h == 0 for h in held])


class Sampling(unittest.TestCase):
    def run_case(self, name: str, samples: int, kinetics: dict | None = None) -> dict:
        case, system, energy = prepared(name)
        exact = model_a.normalise(model_a.log_weights(system))
        ground = model_a.ground_states([-v for v in energy])
        return gillespie.stochastic(system, kinetics or case["kinetics"], {"samples": samples, "seed": 21}, energy, exact, ground, passages=100)

    def test_samples_match_the_exact_law(self):
        for name in ("dev-edge", "dev-triangle-frustrated"):
            out = self.run_case(name, 5000)
            self.assertGreater(out["self_check"]["p_value"], 1e-3, name)
            self.assertLess(max(out["self_check"]["largest_edge_z"], out["self_check"]["largest_spin_z"]), 4.5, name)
            self.assertEqual(sum(out["state_counts"]), 5000)
            self.assertGreaterEqual(out["sample_spacing_time"], 3 * out["tau_time"] * (1 - 1e-12))

    def test_a_wrong_rate_is_caught(self):
        """Arms that let go 20 percent too fast break detailed balance, and the check must see it."""
        case, system, energy = prepared("dev-edge")
        exact = model_a.normalise(model_a.log_weights(system))
        true_moves = gillespie.edge_moves
        try:
            gillespie.edge_moves = lambda e, pair, local, k: [
                (r * 1.2 if di + dj < 0 else r, new, di, dj) for r, new, di, dj in true_moves(e, pair, local, k)]
            out = gillespie.stochastic(system, case["kinetics"], {"samples": 20000, "seed": 21}, energy, exact, [3], passages=1)
        finally:
            gillespie.edge_moves = true_moves
        self.assertTrue(out["self_check"]["p_value"] < 1e-3 or out["self_check"]["largest_edge_z"] > 4.5)

    def test_reading_by_event_count_is_biased(self):
        """Why samples are spaced in time: the states between events are not distributed as p."""
        case, system, energy = prepared("dev-edge")
        built = chain.Chain(system, case["kinetics"])
        z = math.fsum(w * math.fsum(row.values()) for w, row in zip(built.weights, built.rates))
        by_event = [0.0] * 4
        for state, w, row in zip(built.states, built.weights, built.rates):
            by_event[state[0][0] + 2 * state[0][1]] += w * math.fsum(row.values()) / z
        exact = model_a.normalise(model_a.log_weights(system))
        self.assertGreater(model_a.total_variation(by_event, exact), 0.1)

    def test_autocorrelation_time_matches_the_exact_chain(self):
        case, system, energy = prepared("dev-triangle-frustrated")
        built = chain.Chain(system, case["kinetics"])
        exact = relax.SparseChain(built.weights, built.rates)
        rows = gillespie.spin_signs(system) + gillespie.edge_signs(system)
        want = max(relax.integrated_time(exact, [row[sum(a << i for i, a in enumerate(s[0]))] for s in built.states]) for row in rows)
        found = gillespie.pilot(gillespie.Simulator(system, case["kinetics"], random.Random(5)), energy, rows)
        self.assertAlmostEqual(found["slowest"] / want, 1.0, delta=0.25)
        # The energy settles several times faster than the slowest edge, so it alone would space samples too closely.
        self.assertGreater(found["slowest"], 3.0 * found["energy"])

    def test_first_passage_from_a_ground_state_takes_no_events(self):
        case, system, _ = prepared("dev-edge")
        sim = gillespie.Simulator(system, case["kinetics"], random.Random(1))
        sim.reset(3)
        sim.advance(until=frozenset([3]))
        self.assertEqual(sim.events, 0)
        sim.reset(0)
        sim.advance(until=frozenset([3]))
        self.assertGreaterEqual(sim.events, 2)
        self.assertEqual(sim.state, 3)


class SlowFlips(unittest.TestCase):
    def test_gap_of_a_known_chain(self):
        """One spin flipping at rates a and b relaxes at a + b."""
        p = [0.25, 0.75]
        flips = relax.FlipChain(p, [[0.3, 0.1]])
        self.assertAlmostEqual(relax.spectral_gap(flips), 0.4, places=12)
        self.assertAlmostEqual(relax.integrated_time(flips, [0.0, 1.0]), 2.0 / 0.4, places=12)

    def test_independent_spins(self):
        """Without couplings the slowest spin sets the gap."""
        p, rates = [], [[], []]
        for s in range(4):
            p.append((0.5, 0.5)[s & 1] * (0.2, 0.8)[s >> 1])
            rates[0].append(1.0)
            rates[1].append((0.8, 0.2)[s >> 1])
        self.assertAlmostEqual(relax.spectral_gap(relax.FlipChain(p, rates)), 1.0, places=12)

    def test_slow_flip_rates_balance(self):
        """A5's rates are reversible for any loads, with cross-talk."""
        system = random_system(random.Random(12), 4, [(0, 1), (1, 2), (0, 2), (2, 3)], 0.03)
        p = model_a.normalise(model_a.log_weights(system))
        self.assertLess(relax.FlipChain(p, relax.slow_flip_rates(system, 1.0)).balance_error, 1e-13)

    def test_full_chain_tends_to_the_slow_flip_chain(self):
        """A5: the error shrinks in proportion to k_flip."""
        for name in ("dev-edge", "dev-triangle-frustrated"):
            case, system, energy = prepared(name)
            limit = relax.compare(system, 1.0, energy)["slow_flip"]
            errors = []
            for k_flip in (1e-2, 1e-3, 1e-4):
                built = chain.Chain(system, dict(case["kinetics"], k_flip=k_flip))
                full = relax.SparseChain(built.weights, built.rates)
                errors.append(k_flip / relax.spectral_gap(full) / limit["relaxation_time"] - 1.0)
                tau = k_flip * relax.integrated_time(full, energy_by_microstate(built, energy))
            self.assertLess(errors[2], 5e-3, name)
            self.assertAlmostEqual(errors[1] / errors[2], 10.0, delta=0.5, msg=name)
            self.assertAlmostEqual(tau / limit["energy_tau"], 1.0, delta=5e-3)


if __name__ == "__main__":
    unittest.main()
