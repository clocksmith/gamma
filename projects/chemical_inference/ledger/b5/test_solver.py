"""Black-box B5 solver checks on synthetic graphs and seeds."""

import argparse
import hashlib
import itertools
import os
from pathlib import Path
import random
import resource
import selectors
import subprocess
import tempfile
import time
import unittest


SOURCE = Path(__file__).with_name("solver.cpp").resolve()
ENV = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", CUDA_VISIBLE_DEVICES="")


def seed_for(purpose, index):
    digest = hashlib.sha256(f"B5/A/development/v1/{purpose}/{index}".encode()).digest()
    return int.from_bytes(digest[:8], "big")


def synthetic_graph(n, index):
    """A relabeled four-regular circulant with independently signed weights."""
    rng = random.Random(seed_for(f"graph/{n}", index))
    vertices = rng.sample(range(n), n)
    fields = [rng.choice((-1, 1)) * rng.randint(50, 200) for _ in vertices]
    edges = [
        (vertices[i], vertices[(i + offset) % n], rng.choice((-1, 1)) * rng.randint(500, 1200))
        for i in range(n)
        for offset in (1, 3)
    ]
    return fields, edges


def encode_graph(fields, edges):
    rows = [f"{len(fields)} {len(edges)}", " ".join(map(str, fields))]
    rows.extend(f"{i} {j} {coupling}" for i, j, coupling in edges)
    return "\n".join(rows) + "\n"


def score(fields, edges, spins):
    return sum(field * spin for field, spin in zip(fields, spins)) + sum(
        coupling * spins[i] * spins[j] for i, j, coupling in edges
    )


def exact_score(fields, edges):
    return max(score(fields, edges, spins) for spins in itertools.product((-1, 1), repeat=len(fields)))


def parse_spins(line, n):
    tokens = line.split()
    if len(tokens) != n or any(token not in ("+1", "-1") for token in tokens):
        raise ValueError(f"invalid output for {n} spins: {line!r}")
    return tuple(map(int, tokens))


def run_batch(binary, fields, edges, seeds):
    data = encode_graph(fields, edges) + " \t\n".join(map(str, seeds))
    output = subprocess.run(
        [binary], input=data, text=True, capture_output=True, check=True, env=ENV, timeout=30
    )
    if output.stderr:
        raise ValueError(f"unexpected diagnostic: {output.stderr!r}")
    lines = output.stdout.splitlines()
    if len(lines) != len(seeds):
        raise ValueError(f"expected {len(seeds)} output lines, received {len(lines)}")
    return [parse_spins(line, len(fields)) for line in lines]


class SolverTests(unittest.TestCase):
    binary: Path

    def test_signed_fields_and_couplings(self):
        for fields, edges, expected in (
            ([-130], [], (-1,)),
            ([230, -100], [(0, 1, 1100)], (1, 1)),
            ([230, 100], [(1, 0, -1100)], (1, -1)),
            ([-230, -100], [(0, 1, -1200), (1, 0, 300), (0, 0, 900)], (-1, 1)),
        ):
            with self.subTest(fields=fields, edges=edges):
                self.assertEqual(run_batch(self.binary, fields, edges, [9, 24]), [expected] * 2)

    def test_enumerated_frustrated_graphs(self):
        seeds = [seed_for("enumeration/start", i) for i in range(12)]
        for index in range(6):
            fields, edges = synthetic_graph(8 + 2 * (index % 2), index)
            optimum = exact_score(fields, edges)
            with self.subTest(index=index):
                for spins in run_batch(self.binary, fields, edges, seeds):
                    self.assertEqual(score(fields, edges, spins), optimum)

    def test_restarts_are_repeatable_and_order_independent(self):
        fields, edges = synthetic_graph(48, 50)
        seeds = [0, 2**64 - 1, seed_for("ordering/start", 0), seed_for("ordering/start", 1)]
        first = run_batch(self.binary, fields, edges, seeds)
        self.assertEqual(run_batch(self.binary, fields, edges, seeds), first)
        self.assertEqual(run_batch(self.binary, fields, edges, seeds[::-1]), first[::-1])
        self.assertEqual(
            run_batch(self.binary, fields, edges, [seeds[2], seeds[0], seeds[2]]),
            [first[2], first[0], first[2]],
        )
        for seed, expected in zip(seeds, first):
            self.assertEqual(run_batch(self.binary, fields, edges, [seed]), [expected])

    def test_seed_eof_and_whitespace(self):
        self.assertEqual(run_batch(self.binary, [120], [], []), [])
        self.assertEqual(run_batch(self.binary, [120], [], ["+0", "18446744073709551615"]), [(1,), (1,)])

    def test_output_ready_before_eof(self):
        with subprocess.Popen(
            [self.binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=ENV
        ) as process:
            try:
                process.stdin.write("1 0\n50\n42\n")
                process.stdin.flush()
                with selectors.DefaultSelector() as selector:
                    selector.register(process.stdout, selectors.EVENT_READ)
                    self.assertTrue(selector.select(timeout=3), "no result before the seed stream ends")
                self.assertEqual(process.stdout.readline(), "+1\n")
                process.stdin.close()
                self.assertEqual(process.wait(timeout=3), 0)
            finally:
                if process.poll() is None:
                    process.kill()

    def test_rejects_invalid_input(self):
        for data in ("2 0\n20", "1 1\n20\n0 1 20", "1 0\n20\n-1", "1 0\n20\n18446744073709551616"):
            with self.subTest(data=data):
                result = subprocess.run(
                    [self.binary], input=data, text=True, capture_output=True, env=ENV, timeout=3
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertTrue(result.stderr)


def children_cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def report_synthetic_timing(binary):
    print("Development only. CPU sums parent and child user/system time.")
    for n in (48, 64, 96):
        for process_count, seeds_per_process in ((1, 256), (16, 1)):
            start_wall = time.perf_counter()
            start_cpu = time.process_time() + children_cpu()
            fields, edges = synthetic_graph(n, 70)
            for batch in range(process_count):
                seeds = [
                    seed_for(f"timing/{n}/{process_count}/{batch}", i) for i in range(seeds_per_process)
                ]
                outputs = run_batch(binary, fields, edges, seeds)
                for spins in outputs:
                    score(fields, edges, spins)
            spent_cpu = time.process_time() + children_cpu() - start_cpu
            spent_wall = time.perf_counter() - start_wall
            count = process_count * seeds_per_process
            print(
                f"n={n} processes={process_count} restarts={count} "
                f"cpu_s={spent_cpu:.6f} wall_s={spent_wall:.6f} "
                f"cpu_ms_per_restart={spent_cpu * 1000 / count:.3f}"
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timing", action="store_true", help="also measure synthetic process and scoring cost")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="b5-solver-test-", dir="/tmp") as tmp:
        binary = Path(tmp) / "solver"
        subprocess.run(["g++", "-std=c++17", "-O3", SOURCE, "-o", binary], env=ENV, check=True)
        SolverTests.binary = binary
        tests = unittest.defaultTestLoader.loadTestsFromTestCase(SolverTests)
        if not unittest.TextTestRunner(verbosity=2).run(tests).wasSuccessful():
            raise SystemExit(1)
        if args.timing:
            report_synthetic_timing(binary)
