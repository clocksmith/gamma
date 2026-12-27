#!/usr/bin/env python3
"""Tests of seat 6B's oracle against separate, slower derivations.

    python3 -B checks/test_oracle.py

Every instance here is synthetic and made for this file. None is a holdout or a
development case. Only oracle.py is loaded from this directory.
"""

import importlib.util
import itertools
import json
import math
import pathlib
import random
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("tri6b_oracle", HERE / "oracle.py")
oracle = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(oracle)

SIGNS = ((1, 1), (1, -1), (-1, 1), (-1, -1))    # draw order of (a, b)


def ising_case(n, edges, fields, K2=100.0, crosstalk=0.0, perturbation=None, k_flip=1.0):
    return {"schema": oracle.ISING_SCHEMA, "id": "synthetic", "n": n, "edges": edges,
            "fields": fields, "K2": K2, "crosstalk": crosstalk,
            "kinetics": {"k_off": 1.3, "k_h": 0.7, "k_close": 9.0, "k_flip": k_flip},
            "perturbation": perturbation, "stochastic": None}


def random_case(rng, n, edges, top=0.9, **more):
    return ising_case(n, [[i, j, rng.choice((-1, 1)) * rng.uniform(0.3, top)] for i, j in edges],
                      [rng.choice((-1, 1)) * rng.uniform(0.05, 0.6) for _ in range(n)], **more)


def spin(state, i):
    return 1 if state >> i & 1 else -1


def direct_target(case):
    """p* straight from its definition."""
    weights = []
    for state in range(1 << case["n"]):
        s = [spin(state, i) for i in range(case["n"])]
        weights.append(math.exp(sum(J * s[i] * s[j] for i, j, J in case["edges"])
                                + sum(h * v for h, v in zip(case["fields"], s))))
    total = math.fsum(weights)
    return [w / total for w in weights]


def direct_law(n, edges, K2, c, x, di, dj, dc, y, d):
    """p_A by listing every microstate of the protocol's section 'Microstate and weight'."""
    weights = []
    for state in range(1 << n):
        s, total = [spin(state, i) for i in range(n)], 1.0
        for e, (i, j) in enumerate(edges):
            left = [1.0, c] + [x[e][s[i], b] * di[e][s[i], b] for b in (1, -1)]
            right = [1.0, c] + [x[e][a, s[j]] * dj[e][a, s[j]] for a in (1, -1)]
            here = s[i], s[j]
            total *= math.fsum([p * q for p in left for q in right]
                               + [K2 * x[e][here] * di[e][here] * dj[e][here] * dc[e][here]])
        for i in range(n):
            total *= 1.0 + y[i][s[i]] * d[i][s[i]]
        weights.append(total)
    total = math.fsum(weights)
    return [w / total for w in weights]


def variation(p, q):
    return 0.5 * math.fsum(abs(a - b) for a, b in zip(p, q))


def random_system(rng, inst):
    """Loads and factors with nothing special about them."""
    def rows(low, high):
        return [[rng.uniform(low, high) for _ in range(4)] for _ in inst.edges]
    return (rows(0.01, 1.4), rows(0.4, 2.5), rows(0.4, 2.5), rows(0.4, 2.5),
            [(rng.uniform(0, 2), rng.uniform(0, 2)) for _ in range(inst.n)],
            [(rng.uniform(0.5, 2), rng.uniform(0.5, 2)) for _ in range(inst.n)])


def keyed(rows):
    return [dict(zip(SIGNS, row)) for row in rows]


def keyed_units(rows):
    return [{1: up, -1: down} for up, down in rows]


class ModelALaw(unittest.TestCase):
    def test_a1_a2_arbitrary_loads_and_factors(self):
        rng = random.Random(11)
        for _ in range(12):
            # Edge endpoints in both orders, so orientation errors show.
            case = random_case(rng, 5, [(0, 1), (3, 1), (4, 0), (2, 3), (4, 2), (1, 4)], crosstalk=0.02)
            inst = oracle.Instance(case)
            x, di, dj, dc, y, d = random_system(rng, inst)
            tables = [oracle.edge_table(*row, inst.K2, inst.c) for row in zip(x, di, dj, dc)]
            units = [oracle.field_table(a, b) for a, b in zip(y, d)]
            law = oracle.normalise(oracle.product_law(inst.n, inst.edges, tables, units))
            truth = direct_law(inst.n, inst.edges, inst.K2, inst.c, keyed(x), keyed(di), keyed(dj),
                               keyed(dc), keyed_units(y), keyed_units(d))
            self.assertLess(max(abs(a - b) for a, b in zip(law, truth)), 1e-14)
            J, h = oracle.effective_objective(inst, tables, units)
            ising = direct_target(dict(case, edges=[[i, j, v] for (i, j), v in zip(inst.edges, J)], fields=h))
            self.assertLess(max(abs(a - b) for a, b in zip(law, ising)), 1e-13)

    def test_a3_compiler_is_exact_with_and_without_crosstalk(self):
        rng = random.Random(12)
        for crosstalk in (0.0, 0.003, 0.02):
            for _ in range(5):
                case = random_case(rng, 7, [(i, (i + 1) % 7) for i in range(7)] + [(5, 1), (0, 3)],
                                   crosstalk=crosstalk)
                out = oracle.solve_ising(dict(case))
                truth = direct_target(case)
                self.assertLess(variation(out["exact_marginal"], truth), 1e-13)
                self.assertLess(variation(out["target_marginal"], truth), 1e-13)
                for got, (_, _, J) in zip(out["effective_J"], case["edges"]):
                    self.assertAlmostEqual(got, J, delta=1e-13)
                for got, h in zip(out["effective_h"], case["fields"]):
                    self.assertAlmostEqual(got, h, delta=1e-13)

    def test_ceiling_is_reached_at_load_one_and_refused_above(self):
        for K2, c in ((100.0, 0.0), (100.0, 1.28), (7.0, 0.4)):
            top = oracle.coupling_ceiling(K2, c)
            self.assertAlmostEqual(math.exp(2 * top), 1 + K2 / (2 + c) ** 2, places=11)
            self.assertAlmostEqual(oracle.compile_bridge_load(top, K2, c), 1.0, delta=1e-12)
            with self.assertRaises(oracle.CaseError):
                oracle.compile_bridge_load(top + 1e-6, K2, c)

    def test_ground_states_gap_and_blank(self):
        # Antiferromagnetic triangle without fields: six ground states, gap 4 J.
        out = oracle.solve_ising(ising_case(3, [[0, 1, -0.5], [1, 2, -0.5], [0, 2, -0.5]], [0, 0, 0]))
        self.assertEqual(out["ground_states"], [1, 2, 3, 4, 5, 6])
        self.assertAlmostEqual(out["gap"], 2.0, places=12)
        share = 6 / (6 + 2 * math.exp(-2.0))
        self.assertAlmostEqual(out["blank_bits_lost"], math.log2(share / (6 / 8)), places=12)
        flat = oracle.Target(oracle.Instance(ising_case(2, [[0, 1, 0.0]], [0, 0])))
        self.assertIsNone(flat.gap)
        self.assertEqual(flat.blank_bits_lost, 0.0)

    def test_index_bit_convention(self):
        out = oracle.solve_ising(ising_case(3, [[0, 1, 0.4]], [0, 0, 1.0]))
        up = math.fsum(p for s, p in enumerate(out["exact_marginal"]) if s >> 2 & 1)
        self.assertAlmostEqual(up, math.exp(1) / (math.exp(1) + math.exp(-1)), places=13)


class Chain(unittest.TestCase):
    def count(self, case, x, y):
        """Closed-form number of microstates for generic positive or zero loads."""
        n, total = case["n"], 0
        foreign = 1 if case["crosstalk"] > 0 else 0
        for state in range(1 << n):
            s, ways = [spin(state, i) for i in range(n)], 1
            for (i, j, _), row in zip(case["edges"], keyed(x)):
                left = 1 + foreign + sum(row[s[i], b] > 0 for b in (1, -1))
                right = 1 + foreign + sum(row[a, s[j]] > 0 for a in (1, -1))
                ways *= left * right + (row[s[i], s[j]] > 0)
            for i, loads in enumerate(keyed_units(y)):
                ways *= 1 + (loads[s[i]] > 0)
            total += ways
        return total

    def test_compiled_chain(self):
        rng = random.Random(21)
        for crosstalk in (0.0, 0.01):
            case = random_case(rng, 3, [(0, 1), (2, 1)], crosstalk=crosstalk)
            inst = oracle.Instance(case)
            x, y = oracle.compile_loads(inst)
            report = oracle.solve_ising(case)["chain"]
            self.assertEqual(report["states"], self.count(case, x, y))
            self.assertEqual((report["unpaired"], report["communicating_classes"]), (0, 1))
            self.assertLess(report["detailed_balance_residual"], 1e-12)
            self.assertLess(report["marginal_max_error"], 1e-14)

    def test_a4_holds_for_perturbed_factors(self):
        rng = random.Random(22)
        case = random_case(rng, 2, [(1, 0)], crosstalk=0.03)
        inst = oracle.Instance(case)
        x, di, dj, dc, y, d = random_system(rng, inst)
        chain = oracle.MicroChain(inst, x, y, di, dj, dc, d)
        truth = direct_law(2, inst.edges, inst.K2, inst.c, keyed(x), keyed(di), keyed(dj), keyed(dc),
                           keyed_units(y), keyed_units(d))
        report = chain.report(truth)
        self.assertEqual(report["states"], self.count(case, x, y))
        self.assertEqual((report["unpaired"], report["communicating_classes"]), (0, 1))
        self.assertLess(report["detailed_balance_residual"], 1e-12)
        self.assertLess(report["marginal_max_error"], 1e-14)
        # Global balance too, which does not assume pairing.
        flow = dict.fromkeys(chain.weight, 0.0)
        for a, w in chain.weight.items():
            for b, rate in chain.moves(a):
                flow[a] -= w * rate
                flow[b] += w * rate
        self.assertLess(max(map(abs, flow.values())), 1e-12 * sum(chain.weight.values()))

    def test_smallest_chain_by_hand(self):
        # J > 0, no fields, no cross-talk. Aligned: 2 * 2 + 1 = 5 microstates. Opposed: 2 * 2 = 4.
        report = oracle.solve_ising(ising_case(2, [[0, 1, 0.6]], [0, 0]))["chain"]
        self.assertEqual(report["states"], 18)
        # Aligned: 4 arm pairs + 2 closure pairs, twice. Opposed: 4 arm pairs, twice.
        # Flips of 0 need its pocket empty: 2 far-side choices, 2 values of s_1, one pair each; same for 1.
        self.assertEqual(report["transitions"], 2 * (2 * 6 + 2 * 4 + 4 + 4))

    def test_classes_are_counted(self):
        self.assertEqual(oracle.communicating_classes({0: {1: 1}, 1: {0: 1}, 2: {0: 1}, 3: {}}), 3)


class Relaxation(unittest.TestCase):
    def test_known_glauber_gaps(self):
        J = 0.7
        pair = oracle.solve_ising(ising_case(2, [[0, 1, J]], [0, 0], k_flip=2.0))
        self.assertAlmostEqual(pair["relaxation"]["glauber"]["relaxation_time"],
                               1 / (2.0 * (1 - math.tanh(J))), places=10)
        ring = oracle.solve_ising(ising_case(8, [[i, (i + 1) % 8, J] for i in range(8)], [0] * 8))
        self.assertAlmostEqual(ring["relaxation"]["glauber"]["relaxation_time"]
                               * (1 - math.tanh(2 * J)), 1.0, places=10)
        lone = oracle.solve_ising(ising_case(1, [], [0.4], k_flip=3.0))["relaxation"]
        self.assertAlmostEqual(lone["glauber"]["relaxation_time"], 1 / 3, places=12)
        # One unit: rate out of the favoured state is k/F = k exp(-2h), out of the other k.
        self.assertAlmostEqual(lone["slow_flip"]["relaxation_time"], 1 / (3 * (1 + math.exp(-0.8))), places=12)

    def test_a5_is_the_slow_flip_limit_of_the_full_chain(self):
        limit = oracle.solve_ising(ising_case(2, [[0, 1, 0.5]], [0.2, -0.3]))
        limit = limit["relaxation"]["slow_flip"]["relaxation_time"]
        errors = []
        for k_flip in (1e-4, 1e-5):
            inst = oracle.Instance(ising_case(2, [[0, 1, 0.5]], [0.2, -0.3], k_flip=k_flip))
            chain = oracle.MicroChain(inst, *oracle.compile_loads(inst))
            states = list(chain.weight)
            at = {s: k for k, s in enumerate(states)}
            rows, exits = [], []
            for s in states:
                moves = list(chain.moves(s))
                exits.append(sum(r for _, r in moves))
                rows.append([(at[t], r * math.sqrt(chain.weight[s] / chain.weight[t])) for t, r in moves])

            def apply(v):
                return [exits[k] * v[k] - sum(r * v[t] for t, r in rows[k]) for k in range(len(v))]

            gap = oracle.spectral_gap(len(states), apply, [math.sqrt(chain.weight[s]) for s in states],
                                      2 * max(exits))
            errors.append(abs(k_flip / gap / limit - 1))
        self.assertLess(errors[1], 1e-3)
        self.assertAlmostEqual(errors[0] / errors[1], 10, delta=0.1)   # first order in k_flip


class Calibration(unittest.TestCase):
    def j_of(self, x, K2, c, first, second):
        g, total = 1 + c, 0.0
        for a, b, k in (first, second):
            total += math.log(1 + K2 * x * a * b * k / ((g + x * a) * (g + x * b)))
        return total / 4

    def test_first_crossing_against_a_scan(self):
        rng = random.Random(31)
        found = missed = 0
        for _ in range(250):
            K2, c = rng.choice((8.0, 30.0, 100.0)), rng.choice((0.0, 0.5))
            triples = [tuple(math.exp(rng.gauss(0, 1.6)) for _ in range(3)) for _ in range(2)]
            J = rng.uniform(0.2, 1.4)
            got = oracle.calibrate_edge(J, K2, c, *triples)
            scan = next((k / 4000 for k in range(1, 4001)
                         if self.j_of(k / 4000, K2, c, *triples) >= J), None)
            if got is None:
                missed += 1
                self.assertIsNone(scan)
                continue
            found += 1
            self.assertTrue(0 < got <= 1)
            self.assertAlmostEqual(self.j_of(got, K2, c, *triples), J, delta=1e-11)
            if scan is not None:
                self.assertTrue(scan - 1 / 4000 - 1e-9 <= got <= scan + 1e-9)
        self.assertGreater(min(found, missed), 5)

    def test_first_crossing_between_the_two_peaks(self):
        # One species peaks early and the other late, and the target sits above J_e at the
        # early peak, so the oracle has to isolate the root of a quartic.
        rng, crossed = random.Random(33), 0
        while crossed < 60:
            K2, c = rng.choice((8.0, 100.0)), rng.choice((0.0, 0.5))
            triples = [tuple(math.exp(rng.gauss(mean, 0.7)) for _ in range(3)) for mean in (3.0, 0.3)]
            early = min((1 + c) / math.sqrt(a * b) for a, b, _ in triples)
            curve = [self.j_of(k / 4000, K2, c, *triples) for k in range(1, 4001)]
            low, high = self.j_of(early, K2, c, *triples), max(curve)
            if early >= 1 or high - low < 1e-3:
                continue
            J = rng.uniform(low + 1e-4, high - 1e-4)
            got = oracle.calibrate_edge(J, K2, c, *triples)
            first = next(k for k, v in enumerate(curve, 1) if v >= J) / 4000
            self.assertGreater(got, early)
            self.assertTrue(first - 1 / 4000 - 1e-9 <= got <= first + 1e-9)
            self.assertAlmostEqual(self.j_of(got, K2, c, *triples), J, delta=1e-11)
            above = oracle.calibrate_edge(high + 1e-3, K2, c, *triples)
            self.assertIsNone(above)
            crossed += 1

    def test_a_later_crossing_is_not_taken(self):
        # Both species peak early, so J_e rises through 0.5 and later falls back through it.
        species = (30.0, 30.0, 0.2)
        x = oracle.calibrate_edge(0.5, 8.0, 0.0, species, species)
        self.assertAlmostEqual(self.j_of(x, 8.0, 0.0, species, species), 0.5, places=12)
        self.assertLess(x, 1 / 30)
        self.assertLess(self.j_of(1.0, 8.0, 0.0, species, species), 0.5)

    def test_unit_factors_return_the_compiled_dose(self):
        for J in (0.1, 0.8, 1.3):
            self.assertAlmostEqual(oracle.calibrate_edge(J, 100.0, 0.2, (1, 1, 1), (1, 1, 1)),
                                   oracle.compile_bridge_load(J, 100.0, 0.2), delta=1e-14)

    def test_perfect_calibration_without_dose_error_is_exact(self):
        rng = random.Random(32)
        spec = {"dose_sigma": 0.0, "energy_sigma_kcal": 0.3, "draws": 12, "seed": 4,
                "calibration_error_kcal": [0, 0.1], "sigma_grid": [0.0, 0.3]}
        case = random_case(rng, 5, [(0, 1), (2, 1), (2, 3), (4, 3), (0, 4)], top=0.7,
                           crosstalk=0.01, perturbation=spec)
        out = oracle.solve_ising(case)["perturbed"]
        self.assertEqual(out["couplings_out_of_reach"], [0] * 12)
        self.assertLess(max(out["calibrated"]["tv"]), 1e-12)
        self.assertEqual(out["calibrated_with_error"]["0"]["tv"], out["calibrated"]["tv"])
        self.assertGreater(min(out["calibrated_with_error"]["0.1"]["tv"]), 1e-4)
        self.assertLess(out["tolerance"]["p95_tv"][0], 1e-13)


class Perturbation(unittest.TestCase):
    def test_draw_order_and_all_three_dosings(self):
        """Replays the streams as one flat list and rebuilds every law from microstates."""
        rng = random.Random(41)
        spec = {"dose_sigma": 0.05, "energy_sigma_kcal": 0.4, "draws": 4, "seed": 9,
                "calibration_error_kcal": [0.05, 0.2], "sigma_grid": [0.1, 0.4]}
        edges, n = [(1, 0), (1, 2), (3, 2), (0, 3)], 4
        case = random_case(rng, n, edges, top=1.4, crosstalk=0.015, perturbation=spec)
        got = oracle.solve_ising(case)["perturbed"]
        inst = oracle.Instance(case)
        nominal_x, nominal_y = oracle.compile_loads(inst)
        target = direct_target(case)
        ground = target.index(max(target))
        first, second = random.Random(9), random.Random(9 + 1000000)
        doses, energies = 4 * len(edges) + 2 * n, 12 * len(edges) + 2 * n
        for draw in range(spec["draws"]):
            p1 = [first.gauss(0, 1) for _ in range(doses)]
            p2 = [first.gauss(0, 1) for _ in range(energies)]
            err = [second.gauss(0, 1) for _ in range(energies)]

            def factors(sigma, m=0.0):
                f = [math.exp((a * sigma + b * m) / 0.593) for a, b in zip(p2, err)]
                parts = [[{ab: f[12 * e + 3 * k + which] for k, ab in enumerate(SIGNS)}
                          for e in range(len(edges))] for which in range(3)]
                tail = f[12 * len(edges):]
                return (*parts, [{1: tail[2 * i], -1: tail[2 * i + 1]} for i in range(n)])

            def measure(x, y, truth):
                x = [{ab: row[ab] * math.exp(0.05 * p1[4 * e + k]) for k, ab in enumerate(SIGNS)}
                     for e, row in enumerate(x)]
                tail = p1[4 * len(edges):]
                y = [{1: row[1] * math.exp(0.05 * tail[2 * i]), -1: row[-1] * math.exp(0.05 * tail[2 * i + 1])}
                     for i, row in enumerate(y)]
                law = direct_law(n, edges, inst.K2, inst.c, x, *truth[:3], y, truth[3])
                return (variation(law, target), math.log2(target[ground] / law[ground]),
                        law.index(max(law)) == ground)

            def calibrated(believed):
                di, dj, dc, d = believed
                x, wanted, missed = [], list(case["fields"]), 0
                for e, (i, j, J) in enumerate(case["edges"]):
                    pair = ((1, 1), (-1, -1)) if J > 0 else ((1, -1), (-1, 1))
                    load = oracle.calibrate_edge(J, inst.K2, inst.c,
                                                 *[(di[e][s], dj[e][s], dc[e][s]) for s in pair])
                    if load is None:
                        load, missed = 1.0, missed + 1
                    row = {s: load if s in pair else 0.0 for s in SIGNS}
                    x.append(row)
                    alone = direct_law(2, [(0, 1)], inst.K2, inst.c, [row], [di[e]], [dj[e]], [dc[e]],
                                       [{1: 0, -1: 0}] * 2, [{1: 1, -1: 1}] * 2)
                    mm, pm, mp, pp = map(math.log, alone)       # index bits are (i, j)
                    wanted[i] -= (pp + pm - mp - mm) / 4
                    wanted[j] -= (pp + mp - pm - mm) / 4
                y = [{1: max(0.0, math.exp(2 * h) - 1) / f[1], -1: max(0.0, math.exp(-2 * h) - 1) / f[-1]}
                     for h, f in zip(wanted, d)]
                return x, y, missed

            def compare(block, outcome):
                self.assertAlmostEqual(block["tv"][draw], outcome[0], delta=1e-11)
                self.assertAlmostEqual(block["bits_lost"][draw], outcome[1], delta=1e-11)
                self.assertEqual(block["mode_in_ground_states"][draw], outcome[2])

            true = factors(0.4)
            compare(got["uncalibrated"], measure(keyed(nominal_x), keyed_units(nominal_y), true))
            x, y, missed = calibrated(true)
            compare(got["calibrated"], measure(x, y, true))
            self.assertEqual(got["couplings_out_of_reach"][draw], missed)
            for m in (0.05, 0.2):
                x, y, missed = calibrated(factors(0.4, m))
                block = got["calibrated_with_error"][str(m)]
                compare(block, measure(x, y, true))
                self.assertEqual(block["couplings_out_of_reach"][draw], missed)

    def test_sweep_at_the_case_sigma_matches_the_draws(self):
        spec = {"dose_sigma": 0.02, "energy_sigma_kcal": 0.2, "draws": 41, "seed": 3,
                "calibration_error_kcal": [], "sigma_grid": [0.4, 0.2]}
        out = oracle.solve_ising(ising_case(3, [[0, 1, 0.6], [1, 2, -0.7]], [0.3, 0.2, -0.4],
                                            perturbation=spec))["perturbed"]
        tv = sorted(out["uncalibrated"]["tv"])
        self.assertEqual(out["tolerance"]["median_tv"][1], tv[20])     # ceil(20.5) = 21st
        self.assertEqual(out["tolerance"]["p95_tv"][1], tv[38])        # ceil(38.95) = 39th
        self.assertEqual(out["tolerance"]["sigma"], [0.4, 0.2])

    def test_percentiles_and_tolerance_rule(self):
        for size in range(1, 400):
            values = list(range(1, size + 1))
            for percent in (50, 95):
                self.assertEqual(oracle.percentile(values, percent),
                                 math.ceil(Fraction(percent, 100) * size))
        self.assertEqual(oracle.tolerance_value([0.1, 0.2, 0.3, 0.4], [True, True, False, True]), 0.2)
        self.assertEqual(oracle.tolerance_value([0.1, 0.2], [False, True]), 0.0)
        self.assertEqual(oracle.tolerance_value([0.2, 0.1], [False, True]), 0.1)


def funnel_case(classes, sites, passes=(1, 1), depletion=None, **closure):
    case = {"schema": oracle.FUNNEL_SCHEMA, "id": "synthetic", "sites": sites,
            "classes": [{"name": name, "matched": m, "mismatched": w, "open": o, "prior": p}
                        for name, m, w, o, p in classes],
            "passes": {"digestions": passes[0], "rechallenges": passes[1]}, "molecules": 1, "seed": 1}
    if depletion:
        case.update(operator="depletion", depletion=depletion)
    else:
        case.update(operator="closure", closure=dict(
            {"seal_exposure": 1.0, "discrimination": 50.0, "open_discrimination": None,
             "circle_recovery": 0.9, "linear_leak": 1e-4}, **closure))
    return case


def survivals(case):
    return [row["survival_exact"] for row in oracle.solve_funnel(case)["classes"]]


class Funnel(unittest.TestCase):
    def random_closure(self, rng):
        c = rng.uniform(0.1, 1)
        return {"seal_exposure": 10 ** rng.uniform(-3, 1), "discrimination": 10 ** rng.uniform(0, 5),
                "circle_recovery": c, "linear_leak": rng.choice((0.0, c * 10 ** rng.uniform(-6, 0))),
                "closed_anyway": rng.choice((0.0, 10 ** rng.uniform(-6, -0.1)))}

    def test_closure_against_site_by_site_enumeration(self):
        rng = random.Random(51)
        for _ in range(40):
            spec = dict(self.random_closure(rng), open_discrimination=rng.choice((None, 7.0)))
            m, w, o = (rng.randint(0, 3) for _ in range(3))
            digestions, challenges = rng.randint(1, 3), rng.randint(1, 3)
            if m + w + o == 0:
                m = 1
            seals = []
            for count, scale in ((m, 1.0), (w, spec["discrimination"]), (o, spec["open_discrimination"])):
                # expm1: a plain 1 - exp(-x) loses about 1e-16 / x of relative precision.
                seals += [0.0 if scale is None else -math.expm1(-spec["seal_exposure"] / scale)] * count
            closed = 0.0
            for pattern in itertools.product((0, 1), repeat=len(seals)):
                chance = math.prod(q if hit else 1 - q for q, hit in zip(seals, pattern))
                closed += chance * (1.0 if all(pattern) else spec["closed_anyway"])
            once = (closed * spec["circle_recovery"] ** digestions
                    + (1 - closed) * spec["linear_leak"] ** digestions)
            got = survivals(funnel_case([("target", m, w, o, 0.5)], m + w + o,
                                        (digestions, challenges), **spec))[0]
            self.assertAlmostEqual(got, once ** challenges, delta=1e-10 * once ** challenges + 1e-300)

    def test_small_seal_probability_keeps_relative_precision(self):
        got = survivals(funnel_case([("target", 0, 1, 0, 0.5)], 1, seal_exposure=1e-6, discrimination=1e6,
                                    circle_recovery=1.0, linear_leak=0.0))[0]
        self.assertAlmostEqual(got / 1e-12, 1.0, delta=1e-11)

    def test_odds_enrichment(self):
        classes = [("target", 4, 0, 0, 0.1), ("one", 3, 1, 0, 0.6), ("two", 2, 2, 0, 0.3)]
        case = funnel_case(classes, 4, depletion={"per_site_survival": 0.25, "base_recovery": 0.8},
                           passes=(1, 2))
        self.assertAlmostEqual(oracle.solve_funnel(case)["odds_enrichment"],
                               0.8 ** 2 / ((0.6 * (0.8 / 4) ** 2 + 0.3 * (0.8 / 16) ** 2) / 0.9), places=10)
        dead = funnel_case([("target", 1, 0, 0, 0.5), ("open", 0, 0, 1, 0.5)], 1, linear_leak=0.0)
        self.assertIsNone(oracle.solve_funnel(dead)["odds_enrichment"])

    def test_f1_bound(self):
        rng, tightest = random.Random(52), 0.0
        for _ in range(3000):
            spec, sites = self.random_closure(rng), rng.randint(1, 12)
            digestions, challenges = rng.randint(1, 3), rng.randint(1, 3)
            t, d = survivals(funnel_case([("target", sites, 0, 0, 0.5), ("one", sites - 1, 1, 0, 0.5)],
                                         sites, (digestions, challenges), **spec))
            bound = spec["discrimination"] ** challenges
            self.assertLessEqual(t, d * bound * (1 + 1e-12))
            tightest = max(tightest, t / d / bound)
            if spec["closed_anyway"] > 0:
                floor = (spec["circle_recovery"] ** digestions * spec["closed_anyway"]) ** challenges
                self.assertLessEqual(t / d, t / floor * (1 + 1e-12))
        self.assertGreater(tightest, 0.9)       # the bound is nearly reached, so it is not vacuous

    def test_f2_open_sites(self):
        rng = random.Random(53)
        for _ in range(300):
            spec = self.random_closure(rng)
            spec["linear_leak"] = max(spec["linear_leak"], 1e-9)
            t, opened, sealed = survivals(funnel_case(
                [("target", 4, 0, 1, 0.4), ("open", 2, 1, 2, 0.3), ("closed", 3, 2, 0, 0.3)], 5, **spec))
            self.assertEqual(t, opened)
            self.assertLessEqual(t, sealed)
        t, d = survivals(funnel_case([("target", 4, 0, 1, 0.5), ("two-open", 3, 0, 2, 0.5)], 5,
                                     open_discrimination=10.0, linear_leak=0.0))
        self.assertGreater(t / d, 5)            # finite open discrimination: the claim fails

    def test_f3_repeated_digestion_saturates(self):
        rng = random.Random(54)
        for _ in range(200):
            spec = dict(self.random_closure(rng), closed_anyway=0.0)
            spec["linear_leak"] = spec["circle_recovery"] * rng.uniform(1e-6, 0.5)
            ratios = []
            for digestions in (1, 2, 3, 40):
                t, d = survivals(funnel_case([("target", 5, 0, 0, 0.5), ("one", 4, 1, 0, 0.5)], 5,
                                             (digestions, 1), **spec))
                ratios.append(t / d)
            q, r = (-math.expm1(-spec["seal_exposure"] / D) for D in (1.0, spec["discrimination"]))
            for a, b in zip(ratios, ratios[1:]):
                self.assertLessEqual(a, b * (1 + 1e-12))
            self.assertLessEqual(ratios[-1], q / r * (1 + 1e-9))

    def test_f4_depletion(self):
        for exposed in range(5):
            got = survivals(funnel_case([("target", 6 - exposed, exposed, 0, 0.5)], 6,
                                        depletion={"per_site_survival": 0.2, "base_recovery": 0.7}))[0]
            self.assertAlmostEqual(got, 0.7 * 5.0 ** -exposed, places=14)

    def test_undefined_cases_are_refused(self):
        good = [("target", 1, 0, 0, 0.5)]
        for case in (funnel_case(good, 2),
                     funnel_case([("other", 1, 0, 0, 0.5)], 1),
                     funnel_case(good, 1, linear_leak=0.95),
                     funnel_case(good, 1, discrimination=0.5),
                     funnel_case(good, 1, (2, 1), depletion={"per_site_survival": 0.5, "base_recovery": 1.0})):
            with self.assertRaises(oracle.CaseError):
                oracle.solve_funnel(case)


class Readout(unittest.TestCase):
    CLOSURE = {"seal_exposure": 1.2, "discrimination": 100.0, "open_discrimination": None,
               "circle_recovery": 0.9, "linear_leak": 0.01}

    def make(self, ising, operator, settings, passes=(1, 1), **more):
        return dict({"schema": oracle.READOUT_SCHEMA, "id": "synthetic", "ising": ising, "operator": operator,
                     operator: settings, "passes": {"digestions": passes[0], "rechallenges": passes[1]},
                     "replicas": 1e6, "reads": [1, 100, 10000], "miss_probability": 0.01}, **more)

    def test_against_pattern_enumeration(self):
        rng = random.Random(61)
        operators = [("closure", self.CLOSURE, (1, 1)), ("closure", self.CLOSURE, (3, 1)),
                     ("closure", dict(self.CLOSURE, open_discrimination=4.0, closed_anyway=0.05), (2, 3)),
                     ("depletion", {"per_site_survival": 0.3, "base_recovery": 0.8}, (1, 1)),
                     ("depletion", {"per_site_survival": 0.3, "base_recovery": 0.8}, (1, 3))]
        for kind, settings, passes in operators:
            ising = random_case(rng, 4, [(0, 1), (2, 1), (2, 3), (3, 0), (0, 2)], crosstalk=0.01)
            got = oracle.solve_readout(self.make(ising, kind, settings, passes))
            inst = oracle.Instance(ising)
            loads = keyed(oracle.compile_loads(inst)[0])
            target = direct_target(ising)
            ground = target.index(max(target))
            m = len(inst.edges)

            def survival(matched):
                k = sum(matched)
                if kind == "depletion":
                    once = settings["base_recovery"] * settings["per_site_survival"] ** (m - k)
                else:
                    q = 1 - math.exp(-settings["seal_exposure"])
                    D = settings["open_discrimination"]
                    r = 0.0 if D is None else 1 - math.exp(-settings["seal_exposure"] / D)
                    anyway = settings.get("closed_anyway", 0.0)
                    closed = anyway + (1 - anyway) * q ** k * r ** (m - k)
                    once = (closed * settings["circle_recovery"] ** passes[0]
                            + (1 - closed) * settings["linear_leak"] ** passes[0])
                return once ** passes[1]

            for variant in ("snapshot", "ideal_quench"):
                kept = []
                for state in range(16):
                    chances = []
                    for (i, j, J), row in zip(ising["edges"], loads):
                        a, b = spin(state, i), spin(state, j)
                        bridge = inst.K2 * row[a, b]
                        left = 1 + inst.c + row[a, 1] + row[a, -1]
                        right = 1 + inst.c + row[1, b] + row[-1, b]
                        chances.append(bridge / (left * right + bridge) if variant == "snapshot"
                                       else float(J * a * b > 0))
                    kept.append(math.fsum(
                        math.prod(p if hit else 1 - p for p, hit in zip(chances, pattern)) * survival(pattern)
                        for pattern in itertools.product((0, 1), repeat=m)))
                block = got[variant]
                total = math.fsum(p * s for p, s in zip(target, kept))
                share = target[ground] * kept[ground] / total
                self.assertAlmostEqual(block["p_ground"] / target[ground], 1, delta=1e-11)
                self.assertAlmostEqual(block["ground_survival"] / kept[ground], 1, delta=1e-11)
                self.assertAlmostEqual(block["ground_share_after"] / share, 1, delta=1e-11)
                survivors = 1e6 * target[ground] * kept[ground]
                self.assertAlmostEqual(block["expected_ground_survivors"] / survivors, 1, delta=1e-11)
                for row in block["reads"]:
                    self.assertAlmostEqual(row["expected_ground_reads"] / (row["reads"] * share), 1, delta=1e-11)
                    self.assertEqual(row["found"], min(survivors, row["reads"] * share) >= math.log(100))

    def test_bridge_chance_is_the_chains_bridge_occupancy(self):
        ising = random_case(random.Random(62), 2, [(0, 1)], crosstalk=0.02)
        inst = oracle.Instance(ising)
        x, y = oracle.compile_loads(inst)
        chain = oracle.MicroChain(inst, x, y)
        bridged, total = [0.0] * 4, [0.0] * 4
        for state, w in chain.weight.items():
            total[state & 3] += w
            if state >> 4 == oracle.BRIDGED:
                bridged[state & 3] += w
        # Survival that keeps only matched molecules turns occupancy into survival.
        got = oracle.solve_readout(self.make(ising, "depletion", {"per_site_survival": 0.0, "base_recovery": 1.0}))
        target = direct_target(ising)
        ground = target.index(max(target))
        self.assertAlmostEqual(got["snapshot"]["ground_survival"], bridged[ground] / total[ground], places=13)

    def test_frustrated_ideal_quench_with_open_sites_selects_nothing(self):
        ising = ising_case(3, [[0, 1, -0.6], [1, 2, -0.5], [0, 2, -0.7]], [0.2, 0.1, -0.1])
        block = oracle.solve_readout(self.make(ising, "closure", self.CLOSURE))["ideal_quench"]
        self.assertAlmostEqual(block["ground_share_after"], block["p_ground"], places=14)

    def test_no_survivors(self):
        ising = ising_case(3, [[0, 1, -0.6], [1, 2, -0.5], [0, 2, -0.7]], [0.2, 0.1, -0.1])
        block = oracle.solve_readout(self.make(ising, "closure", dict(self.CLOSURE, linear_leak=0.0)))
        self.assertIsNone(block["ideal_quench"]["ground_share_after"])
        self.assertFalse(any(row["found"] for row in block["ideal_quench"]["reads"]))


class CommandLine(unittest.TestCase):
    def run_oracle(self, command, case):
        with tempfile.TemporaryDirectory() as folder:
            source, sink = pathlib.Path(folder, "case.json"), pathlib.Path(folder, "out.json")
            source.write_text(json.dumps(case), encoding="utf-8")
            done = subprocess.run([sys.executable, "-B", str(HERE / "oracle.py"), command, str(source), str(sink)],
                                  capture_output=True, text=True, timeout=60)
            return done, json.loads(sink.read_text(encoding="utf-8")) if sink.exists() else None

    def test_result_keys(self):
        spec = {"dose_sigma": 0.02, "energy_sigma_kcal": 0.25, "draws": 3, "seed": 1,
                "calibration_error_kcal": [0.05, 0.1], "sigma_grid": [0.01, 0.02]}
        ising = ising_case(2, [[0, 1, 0.8]], [0.3, -0.2], perturbation=spec)
        done, out = self.run_oracle("ising", ising)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(set(out), {
            "id", "exact_marginal", "target_marginal", "tv", "bits_lost", "ground_states", "gap",
            "blank_bits_lost", "mode_in_ground_states", "effective_J", "effective_h", "coupling_ceiling",
            "chain", "relaxation", "perturbed"})
        self.assertEqual(set(out["chain"]), {"states", "transitions", "unpaired", "detailed_balance_residual",
                                             "communicating_classes", "marginal_max_error"})
        self.assertEqual(set(out["perturbed"]), {"uncalibrated", "calibrated", "calibrated_with_error",
                                                 "couplings_out_of_reach", "tolerance"})
        self.assertEqual(set(out["perturbed"]["calibrated_with_error"]), {"0.05", "0.1"})
        self.assertEqual(set(out["perturbed"]["tolerance"]), {
            "sigma", "median_tv", "p95_tv", "median_bits_lost", "p95_bits_lost", "mode_share",
            "sampling_tolerance", "search_tolerance"})
        done, out = self.run_oracle("funnel", funnel_case([("target", 1, 0, 0, 0.5), ("d", 0, 1, 0, 0.5)], 1))
        self.assertEqual((done.returncode, set(out)), (0, {"id", "classes", "odds_enrichment"}))
        done, out = self.run_oracle("readout", Readout().make(dict(ising, perturbation=None), "closure",
                                                               Readout.CLOSURE))
        self.assertEqual((done.returncode, set(out)), (0, {"id", "snapshot", "ideal_quench"}))

    def test_refusal_writes_nothing(self):
        done, out = self.run_oracle("ising", ising_case(2, [[0, 1, 2.0]], [0, 0]))
        self.assertEqual((done.returncode, out), (2, None))
        self.assertIn("ceiling", done.stderr)


if __name__ == "__main__":
    unittest.main()
