"""Checks on the exact part of Model A. Standard library only."""
from __future__ import annotations

import json
import math
import random
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEV = HERE.parent / "cases" / "dev"
sys.path.insert(0, str(HERE))

import chain  # noqa: E402
import model_a  # noqa: E402
import perturb  # noqa: E402
import run  # noqa: E402

KINETICS = {"k_off": 1.0, "k_h": 0.7, "k_close": 10.0, "k_flip": 0.3}


def load(name: str) -> dict:
    return json.loads((DEV / f"{name}.json").read_text())


def spins_of(state: int, n: int) -> list[int]:
    return [1 if state >> i & 1 else -1 for i in range(n)]


def brute_target(case: dict) -> list[float]:
    """p* straight from its definition, one state at a time."""
    weights = []
    for state in range(1 << case["n"]):
        s = spins_of(state, case["n"])
        weights.append(math.exp(sum(c * s[i] * s[j] for i, j, c in case["edges"]) + sum(h * v for h, v in zip(case["fields"], s))))
    z = math.fsum(weights)
    return [w / z for w in weights]


def random_system(rng: random.Random, n: int, pairs: list[tuple[int, int]], cross: float) -> model_a.System:
    """Every load different and non-zero, so no symmetry hides an error."""
    edges = []
    for i, j in pairs:
        rows = [[rng.uniform(0.05, 1.5) for _ in range(4)] for _ in range(2)]
        edges.append(model_a.Edge(i, j, rows[0], rows[1], [rng.uniform(0.5, 40.0) for _ in range(4)], cross))
    return model_a.System(n, edges, [[rng.uniform(0.0, 2.0), rng.uniform(0.0, 2.0)] for _ in range(n)], 100.0)


class Marginals(unittest.TestCase):
    def assertClose(self, p, q, tolerance):
        self.assertLessEqual(max(abs(a - b) for a, b in zip(p, q, strict=True)), tolerance)

    def test_compiled_doses_give_the_target(self):
        """A3 on every development Ising case."""
        for path in sorted(DEV.glob("*.json")):
            case = json.loads(path.read_text())
            case = case.get("ising", case)
            if "edges" not in case or case["n"] > 10:
                continue
            with self.subTest(case["id"]):
                target = brute_target(case)
                p = model_a.normalise(model_a.log_weights(model_a.compile_case(case)))
                self.assertClose(p, target, 1e-12)
                self.assertClose(model_a.normalise(model_a.target_logs(case)), target, 1e-12)

    def test_log_table_matches_direct_product(self):
        rng = random.Random(5)
        system = random_system(rng, 5, [(0, 1), (3, 1), (2, 4), (0, 4), (4, 1), (0, 1)], 0.02)
        logs = model_a.log_weights(system)
        for state in range(32):
            a = [state >> i & 1 for i in range(5)]
            direct = sum(math.log(e.z(a[e.i], a[e.j])) for e in system.edges) + sum(math.log(1 + y[v]) for y, v in zip(system.fields, a))
            self.assertAlmostEqual(logs[state], direct, places=12)

    def test_effective_objective_for_any_loads(self):
        """A2: p_A is the Ising law with the couplings and fields read off the loads."""
        rng = random.Random(6)
        pairs = [(0, 1), (1, 2), (0, 2), (2, 3)]
        system = random_system(rng, 4, pairs, 0.03)
        couplings, h = model_a.effective_objective(system)
        rebuilt = brute_target({"n": 4, "edges": [[i, j, c] for (i, j), c in zip(pairs, couplings)], "fields": h})
        self.assertClose(rebuilt, model_a.normalise(model_a.log_weights(system)), 1e-13)

    def test_ceiling(self):
        k2 = 100.0
        top = model_a.ceiling(k2)
        self.assertAlmostEqual(model_a.edge_dose(top * (1 - 1e-12), k2), 1.0, places=4)
        with self.assertRaises(ValueError):
            model_a.edge_dose(top * 1.0001, k2)

        def strength(x):
            return 0.5 * math.log1p(k2 * x / (1 + x) ** 2)
        self.assertLess(strength(1.3), strength(1.0))
        self.assertLess(strength(0.7), strength(1.0))

    def test_ceiling_with_foreign_load(self):
        """Doses stop at 1, so foreign load lowers the ceiling, more on larger graphs."""
        k2 = 100.0
        cross = model_a.foreign_load(1e-3, 32)
        self.assertAlmostEqual(cross, 0.128)
        top = model_a.ceiling(k2, cross)
        self.assertLess(top, model_a.ceiling(k2, model_a.foreign_load(1e-3, 9)))
        self.assertAlmostEqual(model_a.edge_dose(top * (1 - 1e-13), k2, cross), 1.0, places=9)
        with self.assertRaises(ValueError):
            model_a.edge_dose(top * 1.0001, k2, cross)
        x = model_a.edge_dose(0.9, k2, cross)
        self.assertAlmostEqual(0.5 * math.log1p(k2 * x / (1 + cross + x) ** 2), 0.9, places=13)


    def test_zero_coupling_and_zero_field(self):
        case = {"n": 2, "edges": [[0, 1, 0.0]], "fields": [0.0, 0.4], "K2": 100.0, "crosstalk": 0.01}
        self.assertClose(model_a.normalise(model_a.log_weights(model_a.compile_case(case))), brute_target(case), 1e-15)


class Measures(unittest.TestCase):
    def test_ties_survive_rounding(self):
        # 0.1 + 0.2 and 0.3 differ in floating point but are one level.
        self.assertEqual(model_a.ground_states([0.1 + 0.2, 0.3, 0.2]), [0, 1])

    def test_bits_lost_sign(self):
        self.assertAlmostEqual(model_a.bits_lost([0.25, 0.75], [0.5, 0.5], [0]), 1.0)
        self.assertLess(model_a.bits_lost([0.75, 0.25], [0.5, 0.5], [0]), 0.0)

    def test_percentiles_are_nearest_rank(self):
        self.assertEqual(perturb.quantile([3.0, 1.0, 2.0], 50), 2.0)
        self.assertEqual(perturb.quantile([4.0, 1.0, 2.0, 3.0], 50), 2.0)
        self.assertEqual([perturb.quantile([float(k) for k in range(1, n + 1)], 95) for n in (100, 500, 2000, 1, 21)], [95.0, 475.0, 1900.0, 1.0, 20.0])

    def test_gap_and_blank(self):
        self.assertAlmostEqual(model_a.gap([1.0, 1.0 + 1e-12, 0.25]), 0.75)
        self.assertIsNone(model_a.gap([1.0, 1.0]))
        self.assertAlmostEqual(model_a.blank_bits_lost([0.5, 0.25, 0.125, 0.125], [0]), 1.0)

    def test_mode_ties(self):
        self.assertTrue(model_a.mode_in([0.4, 0.4 * (1 - 1e-12), 0.2], [1]))
        self.assertFalse(model_a.mode_in([0.4, 0.39, 0.21], [1]))

    def test_tolerance_stops_at_the_first_failure(self):
        self.assertEqual(perturb.largest_passing([0.05, 0.1, 0.15], [True, False, True]), 0.05)
        self.assertEqual(perturb.largest_passing([0.05, 0.1], [False, True]), 0.0)


class MicrostateChain(unittest.TestCase):
    def test_development_chains(self):
        """A1 and A4 on the development cases with at most three edges."""
        for name in ("dev-edge", "dev-triangle-frustrated"):
            case = load(name)
            system = model_a.compile_case(case)
            report = chain.Chain(system, case["kinetics"]).report(model_a.normalise(model_a.log_weights(system)))
            self.assertEqual((report["unpaired"], report["escaped"], report["communicating_classes"]), (0, 0, 1), name)
            self.assertLess(report["detailed_balance_residual"], 1e-12)
            self.assertLess(report["marginal_max_error"], 1e-12)

    def test_all_loads_and_foreign_arms(self):
        """Every species present, unequal sides, cross-talk: the hardest small case."""
        system = random_system(random.Random(7), 3, [(0, 1), (1, 2)], 0.04)
        built = chain.Chain(system, KINETICS)
        report = built.report(model_a.normalise(model_a.log_weights(system)))
        self.assertEqual(report["states"], 8 * 17 * 17 * 8)
        self.assertEqual((report["unpaired"], report["escaped"], report["communicating_classes"]), (0, 0, 1))
        self.assertLess(report["detailed_balance_residual"], 1e-12)
        self.assertLess(report["marginal_max_error"], 1e-12)

    def test_stationary_law_from_rates_alone(self):
        """Solves for the stationary law without using the weights."""
        case = load("dev-edge")
        system = model_a.compile_case(case)
        built = chain.Chain(system, KINETICS)
        z = math.fsum(built.weights)
        self.assertLess(max(abs(p - w / z) for p, w in zip(built.stationary(), built.weights)), 1e-14)

    def test_the_check_can_fail(self):
        case = load("dev-edge")
        system = model_a.compile_case(case)
        marginal = model_a.normalise(model_a.log_weights(system))
        wrong_rate = chain.Chain(system, KINETICS)
        u = next(k for k, state in enumerate(wrong_rate.states) if state[1][0] == chain.BRIDGED)
        v = next(iter(wrong_rate.rates[u]))
        wrong_rate.rates[u][v] *= 1.01
        self.assertGreater(wrong_rate.report(marginal)["detailed_balance_residual"], 1e-3)
        one_way = chain.Chain(system, KINETICS)
        del one_way.rates[u][v]
        self.assertEqual(one_way.report(marginal)["unpaired"], 1)
        frozen = chain.Chain(system, dict(KINETICS, k_flip=0.0))
        frozen.rates = [{v: r for v, r in row.items() if r > 0.0} for row in frozen.rates]
        self.assertEqual(frozen.report(marginal)["communicating_classes"], 4)

    def test_a_held_pocket_blocks_the_flip(self):
        case = load("dev-edge")
        system = model_a.compile_case(case)
        for state in chain.microstates(system):
            spins, edges, bound = state
            flips = {k for (other, _, _), _ in chain.transitions(system, KINETICS, state) for k in (0, 1) if other[k] != spins[k]}
            for unit in (0, 1):
                free = edges[0] != chain.BRIDGED and edges[0][unit] == chain.EMPTY and not bound[unit]
                self.assertEqual(unit in flips, free, state)


class Perturbations(unittest.TestCase):
    def setUp(self):
        self.case = load("dev-k33-noise")
        self.case["perturbation"]["draws"] = 40

    def test_no_perturbation_changes_nothing(self):
        self.case["perturbation"].update(dose_sigma=0.0, energy_sigma_kcal=0.0, draws=1)
        out = perturb.perturbed(self.case)
        for name in ("uncalibrated", "calibrated"):
            self.assertLess(out[name]["tv"][0], 1e-12)

    def test_calibration_is_exact_without_dosing_error(self):
        self.case["perturbation"].update(dose_sigma=0.0)
        out = perturb.perturbed(self.case)
        for missed, tv in zip(out["couplings_out_of_reach"], out["calibrated"]["tv"]):
            if not missed:
                self.assertLess(tv, 1e-11)
        self.assertGreater(perturb.quantile(out["uncalibrated"]["tv"], 50), 0.1)

    def test_calibration_cannot_see_the_dosing_error(self):
        out = perturb.perturbed(self.case)
        self.assertGreater(min(out["calibrated"]["tv"]), 1e-4)

    def test_measurement_error_costs_fidelity(self):
        out = perturb.perturbed(self.case)
        self.assertEqual(list(out["calibrated_with_error"]), ["0.05", "0.1"])
        medians = [perturb.quantile(kind["tv"], 50) for kind in (out["calibrated"], *out["calibrated_with_error"].values())]
        self.assertEqual(medians, sorted(medians))
        self.assertGreater(medians[1], 2 * medians[0])

    def test_tolerance_reuses_the_draws(self):
        """At the case's own sigma the sweep repeats the uncalibrated result."""
        out = perturb.perturbed(self.case)
        place = out["tolerance"]["sigma"].index(0.25)
        for measure in ("tv", "bits_lost"):
            self.assertEqual(out["tolerance"][f"median_{measure}"][place], perturb.quantile(out["uncalibrated"][measure], 50))
            self.assertEqual(out["tolerance"][f"p95_{measure}"][place], perturb.quantile(out["uncalibrated"][measure], 95))
        self.assertEqual(out["tolerance"]["mode_share"][place], sum(out["uncalibrated"]["mode_in_ground_states"]) / 40)

    def test_draws_are_reproducible_and_ordered(self):
        self.assertEqual(perturb.perturbed(self.case), perturb.perturbed(self.case))
        rng, raw = random.Random(3), random.Random(3)
        dosing, binding = perturb.dosing_normals(rng, 2, 3), perturb.binding_normals(rng, 2, 3)
        dose = [raw.gauss(0.0, 1.0) for _ in range(2 * 4 + 3 * 2)]
        bind = [raw.gauss(0.0, 1.0) for _ in range(2 * 12 + 3 * 2)]
        self.assertEqual([dosing["edge"][0][p] for p in (3, 2, 1, 0)], dose[:4])
        self.assertEqual(dosing["field"][0][::-1], dose[8:10])  # y(+) first
        self.assertEqual([v for p in (3, 2, 1, 0) for v in binding["edge"][1][p]], bind[12:24])
        self.assertEqual(binding["field"][2][::-1], bind[-2:])

    def test_compiler_allows_for_foreign_load(self):
        self.assertAlmostEqual(model_a.nominal_cross(self.case), 1e-3 * 4 * 9)
        system = model_a.compile_case(self.case)
        self.assertEqual({e.cross for e in system.edges}, {model_a.nominal_cross(self.case)})
        weaker = dict(self.case, edges=[[i, j, c / 10] for i, j, c in self.case["edges"]])
        self.assertEqual(model_a.nominal_cross(weaker), model_a.nominal_cross(self.case))

    def test_solver_takes_the_smaller_dose_and_stops_at_one(self):
        flat = [[1.0, 1.0, 1.0] for _ in range(4)]
        for coupling in (0.05, 0.6, 1.2, -1.2):
            for cross in (0.0, 0.1):
                x, reached = perturb.solve_edge(coupling, 100.0, flat, cross)
                self.assertTrue(reached)
                self.assertAlmostEqual(x, model_a.edge_dose(coupling, 100.0, cross), places=11)
        weak = [[0.1, 0.1, 0.1] for _ in range(4)]
        self.assertEqual(perturb.solve_edge(1.2, 100.0, weak, 0.0), (1.0, False))

    def test_solver_against_a_fine_scan(self):
        """The load is the first place where J_e reaches its target."""
        rng, unreached = random.Random(17), 0
        for _ in range(120):
            spread = rng.choice((0.4, 1.5))
            d = [[math.exp(spread * rng.gauss(0.0, 1.0)) for _ in range(3)] for _ in range(4)]
            coupling, cross = rng.uniform(0.3, 1.6), rng.choice((0.0, 0.128))

            def strength(x):
                rows = [[x * f[k] if pair in (0, 3) else 0.0 for pair, f in enumerate(d)] for k in (0, 1)]
                bridge = [100.0 * x * f[0] * f[1] * f[2] if pair in (0, 3) else 0.0 for pair, f in enumerate(d)]
                return model_a.effective_objective(model_a.System(2, [model_a.Edge(0, 1, *rows, bridge, cross)], [[0.0, 0.0]] * 2, 100.0))[0][0]

            grid = [strength(k / 400) for k in range(401)]
            first = next((k for k, v in enumerate(grid) if v >= coupling), None)
            x, reached = perturb.solve_edge(coupling, 100.0, d, cross)
            if not reached:
                self.assertIsNone(first)
                self.assertEqual(x, 1.0)
                unreached += 1
                continue
            self.assertAlmostEqual(strength(x), coupling, places=11)
            if first is not None:  # a peak between two grid points may be reached although the grid misses it
                self.assertLessEqual(x, first / 400 + 1e-12)
        self.assertGreater(unreached, 5)

    def test_solver_with_two_peaks(self):
        """Species a thousand-fold apart peak near loads 0.001 and 1. The solver must take the first crossing."""
        d = [[1.0, 1.0, 0.1], [1.0] * 3, [1.0] * 3, [1000.0, 1000.0, 1e-4]]

        def strength(x):
            return 0.25 * (math.log1p(10.0 * x / (1 + x) ** 2) + math.log1p(1e4 * x / (1 + 1000 * x) ** 2))

        self.assertLess(strength(0.03), 0.315)
        x, reached = perturb.solve_edge(0.315, 100.0, d, 0.0)
        self.assertTrue(reached)
        self.assertAlmostEqual(strength(x), 0.315, places=12)
        self.assertAlmostEqual(x, 0.0009, places=4)  # the other two crossings are near 0.0012 and 0.85

    def test_perturbed_system_still_balances(self):
        """A4 for P1, P2 and P3 together, on a graph small enough to list."""
        case = load("dev-triangle-frustrated")
        case["edges"], case["fields"] = case["edges"][:2], [0.2, -0.3, 0.1]
        case["crosstalk"] = 1e-3
        rng = random.Random(9)
        doses = perturb.product(perturb.nominal_doses(case), perturb.scaled(perturb.dosing_normals(rng, 2, 3), 0.02))
        system = perturb.build(case, doses, perturb.scaled(perturb.binding_normals(rng, 2, 3), 0.4 / perturb.RT))
        self.assertGreater(system.edges[0].cross, 0.0)
        report = chain.Chain(system, KINETICS).report(model_a.normalise(model_a.log_weights(system)))
        self.assertEqual((report["unpaired"], report["escaped"], report["communicating_classes"]), (0, 0, 1))
        self.assertLess(report["detailed_balance_residual"], 1e-12)
        self.assertLess(report["marginal_max_error"], 1e-12)


class CommandLine(unittest.TestCase):
    def test_ising_result(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "out.json"
            case = load("dev-triangle-frustrated")
            case["stochastic"] = None
            source = Path(folder) / "case.json"
            source.write_text(json.dumps(case))
            self.assertEqual(run.main(["ising", str(source), str(out)]), 0)
            result = json.loads(out.read_text())
        self.assertEqual(result["ground_states"], [1, 2, 3, 4, 5, 6])
        self.assertEqual(len(result["exact_marginal"]), 8)
        self.assertLess(result["tv"], 1e-12)
        self.assertEqual(result["chain"]["communicating_classes"], 1)


if __name__ == "__main__":
    unittest.main()
