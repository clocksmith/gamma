#!/usr/bin/env python3
"""Second half of 6B's contract check: draft 1 noise settings, calibration, test power, run time.

    python3 checks/contract_check2.py [scan] [noise1] [power] [clock]

Statements here are about the protocol's models. Standard library only.
"""
from __future__ import annotations

import json
import math
import random
import sys
import time
from pathlib import Path

from contract_check import RT, SPIN, compile_ideal, ising_logs, normalise, rank, transitions

DEV = Path(__file__).resolve().parent.parent / "cases" / "dev"


def load(name):
    case = json.loads((DEV / f"{name}.json").read_text())
    return case["n"], [tuple(e) for e in case["edges"]], case["fields"], case["K2"]


def draw(rng, edges, n):
    """6C's order: P1 edges then units, P2 edges (d_i, d_j, d_c per species), then field ligands."""
    order = [(a, b) for a in SPIN for b in SPIN]
    g1x = {(e, a, b): rng.gauss(0, 1) for e in range(len(edges)) for a, b in order}
    g1y = {(i, a): rng.gauss(0, 1) for i in range(n) for a in SPIN}
    g2 = {(e, a, b): (rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)) for e in range(len(edges)) for a, b in order}
    g2y = {(i, a): rng.gauss(0, 1) for i in range(n) for a in SPIN}
    return g1x, g1y, g2, g2y


def edge_logs(loads, factors, c, k2):
    z = {}
    for a in SPIN:
        for b in SPIN:
            left = 1 + c + sum(loads[a, o] * factors[a, o][0] for o in SPIN)
            right = 1 + c + sum(loads[o, b] * factors[o, b][1] for o in SPIN)
            di, dj, dc = factors[a, b]
            z[a, b] = math.log(left * right + k2 * loads[a, b] * di * dj * dc)
    return ((z[1, 1] + z[-1, -1] - z[1, -1] - z[-1, 1]) / 4, (z[1, 1] + z[1, -1] - z[-1, 1] - z[-1, -1]) / 4,
            (z[1, 1] + z[-1, 1] - z[1, -1] - z[-1, -1]) / 4)


def common_load(target, factors, c, k2):
    """Smallest common load on the two species of the right sign that gives the target coupling; None if out of reach."""
    sign = 1 if target > 0 else -1

    def value(t):
        return sign * edge_logs({(a, b): t if a * b == sign else 0.0 for a in SPIN for b in SPIN}, factors, c, k2)[0]

    low, high, t = 0.0, None, 1e-4
    while t < 50:
        if value(t) >= abs(target):
            high = t
            break
        low, t = t, t * 1.15
    if high is None:
        return None
    for _ in range(80):
        mid = (low + high) / 2
        low, high = (low, mid) if value(mid) >= abs(target) else (mid, high)
    return high


def run(label, n, edges, fields, k2, draws, seed, sigma=0.25, dose=0.02, cross=1e-3, calibrated=False, quiet=False):
    logs = ising_logs(n, edges, fields)
    target, top = normalise(logs), max(logs)
    ground = [s for s, v in enumerate(logs) if v > top - 1e-9]
    share = math.fsum(target[s] for s in ground)
    x, y = compile_ideal(edges, fields, k2)
    c = cross * 4 * len(edges)
    rng = random.Random(seed)
    spread = sigma / RT
    lost, tvs, kls, mode, out_of_reach = [], [], [], 0, 0
    for _ in range(draws):
        g1x, g1y, g2, g2y = draw(rng, edges, n)
        h = [0.0] * n
        factors = [{(a, b): tuple(math.exp(spread * g) for g in g2[e, a, b]) for a in SPIN for b in SPIN} for e in range(len(edges))]
        loads = [{(a, b): x[e, a, b] for a in SPIN for b in SPIN} for e in range(len(edges))]
        ligand = dict(y)
        if calibrated:
            residual, failed = list(fields), False
            for e, (i, j, coupling) in enumerate(edges):
                t = common_load(coupling, factors[e], c, k2) if coupling else 0.0
                if t is None:
                    failed = True
                    break
                sign = 1 if coupling > 0 else -1
                loads[e] = {(a, b): t if a * b == sign else 0.0 for a in SPIN for b in SPIN}
                _, ui, uj = edge_logs(loads[e], factors[e], c, k2)
                residual[i] -= ui
                residual[j] -= uj
            if failed:
                out_of_reach += 1
                lost.append(float("inf"))
                tvs.append(1.0)
                continue
            ligand = {(i, a): (math.expm1(2 * abs(residual[i])) / math.exp(spread * g2y[i, a]) if a * residual[i] > 0 else 0.0) for i in range(n) for a in SPIN}
        for i in range(n):
            f = {a: 1 + ligand[i, a] * math.exp(dose * g1y[i, a] + spread * g2y[i, a]) for a in SPIN}
            h[i] += 0.5 * math.log(f[1] / f[-1])
        built = []
        for e, (i, j, _) in enumerate(edges):
            dosed = {(a, b): loads[e][a, b] * math.exp(dose * g1x[e, a, b]) for a in SPIN for b in SPIN}
            je, ui, uj = edge_logs(dosed, factors[e], c, k2)
            built.append((i, j, je))
            h[i] += ui
            h[j] += uj
        p = normalise(ising_logs(n, built, h))
        lost.append(-math.log2(math.fsum(p[s] for s in ground) / share))
        tvs.append(0.5 * math.fsum(abs(a - b) for a, b in zip(p, target)))
        mode += max(range(len(p)), key=p.__getitem__) in ground
    if not quiet:
        blank = math.log2(share / (len(ground) / 2 ** n))
        gate = "PASS" if rank(lost, .5) <= 1 and rank(lost, .95) <= 3.3 else "FAIL"
        print(f"  {label}: |G| {len(ground)}, p*(G) {share:.3f}, blank loses {blank:.2f}; lost median {rank(lost, .5):.2f}, 95th {rank(lost, .95):.2f} -> {gate}; "
              f"TV median {rank(tvs, .5):.3f}, 95th {rank(tvs, .95):.3f}; right mode {mode / draws:.2f}; out of reach {out_of_reach}", flush=True)
    return lost, tvs


def noise1():
    print("== noise with draft 1 settings (T = 4 edges, P2 on field ligands, 6C's draw order)")
    for name in ("dev-k33-noise", "dev-petersen-noise", "dev-cube4-noise"):
        n, edges, fields, k2 = load(name)
        draws = 300 if n == 16 else 1000
        run(f"{name}", n, edges, fields, k2, draws, 611)
        run(f"{name}, calibrated then 2% dosing", n, edges, fields, k2, draws, 611, calibrated=True)
        run(f"{name}, harsh, calibrated", n, edges, fields, k2, draws, 611, sigma=0.4, calibrated=True)
    print("  -- zero fields hide field errors: same graphs, fields switched on or off")
    n, edges, fields, k2 = load("dev-k33-noise")
    run("K3,3, fields as given", n, edges, fields, k2, 1000, 612)
    run("K3,3, fields zero", n, edges, [0.0] * n, k2, 1000, 612)
    n, edges, fields, k2 = load("dev-petersen-noise")
    rng = random.Random(613)
    given = [round(0.2 * (2 * rng.random() - 1), 3) for _ in range(n)]
    run("Petersen, fields zero", n, edges, fields, k2, 1000, 612)
    run("Petersen, fields up to 0.2", n, edges, given, k2, 1000, 612)
    n, edges, fields, k2 = load("dev-cube4-noise")
    rng = random.Random(614)
    given = [round(0.2 * (2 * rng.random() - 1), 3) for _ in range(n)]
    run("cube4, fields up to 0.2", n, edges, given, k2, 300, 612)
    print("  -- what makes the error: one source at a time, Petersen")
    n, edges, fields, k2 = load("dev-petersen-noise")
    run("dosing only", n, edges, fields, k2, 1000, 615, sigma=0.0, cross=0.0)
    run("spread only", n, edges, fields, k2, 1000, 615, dose=0.0, cross=0.0)
    run("cross-talk only", n, edges, fields, k2, 5, 615, dose=0.0, sigma=0.0)
    for sigma in (0.02, 0.05, 0.1, 0.15):
        run(f"all three, sigma {sigma} kcal/mol", n, edges, fields, k2, 1000, 615, sigma=sigma)
    print("  -- 200 draws: spread of the 95th percentile over 20 seeds, K3,3")
    n, edges, fields, k2 = load("dev-k33-noise")
    marks = sorted(rank(run("", n, edges, fields, k2, 200, 700 + s, quiet=True)[0], .95) for s in range(20))
    print(f"  95th percentile of bits lost ranges {marks[0]:.2f} to {marks[-1]:.2f}; {sum(m <= 3.3 for m in marks)} of 20 seeds pass")


def power():
    print("== power of G1.3 at 20,000 independent samples (dev-k33)")
    n, edges, fields, _ = load("dev-k33")
    p = normalise(ising_logs(n, edges, fields))
    # A chi-square with 63 degrees of freedom at p = 0.001/12 rejects half the time near a shift of 50.
    for label, e2, h2 in (
        ("couplings x 1.05", [(i, j, 1.05 * c) for i, j, c in edges], fields),
        ("couplings x 1.10", [(i, j, 1.10 * c) for i, j, c in edges], fields),
        ("couplings x 1.20", [(i, j, 1.20 * c) for i, j, c in edges], fields),
        ("one coupling + 0.05", [(i, j, c + 0.05 * (k == 0)) for k, (i, j, c) in enumerate(edges)], fields),
        ("every field dropped", edges, [0.0] * n),
        ("every field sign flipped", edges, [-h for h in fields]),
    ):
        q = normalise(ising_logs(n, e2, h2))
        shift = 20000 * sum((a - b) ** 2 / b for a, b in zip(q, p))
        print(f"  wrong simulator with {label}: chi-square shift {shift:.0f} on the state histogram, {shift / 20:.1f} with 1,000 samples")


def clock():
    print("== events needed (a plain Gillespie loop over R1 to R4)")
    rates = {"k_off": 1.0, "k_h": 1.0, "k_close": 10.0, "k_flip": 1.0}
    for name, limit in (("dev-triangle-frustrated", 1500000), ("dev-k33", 1500000)):
        n, edges, fields, k2 = load(name)
        x, y = compile_ideal(edges, fields, k2)
        rng = random.Random(616)
        state = (tuple(1 for _ in range(n)), tuple(("open", None, None) for _ in edges), (0,) * n)
        cache, now, grid, step, energy, spin = {}, 0.0, 0.0, 1.0, [], []
        flips = 0
        started = time.time()
        for _ in range(limit):
            if state not in cache:
                moves = list(transitions(state, n, edges, x, y, k2, rates))
                cache[state] = (moves, sum(r for _, r in moves))
            moves, total = cache[state]
            now += rng.expovariate(total)
            while grid < now:
                s = state[0]
                energy.append(-sum(c * s[i] * s[j] for i, j, c in edges) - sum(h * v for h, v in zip(fields, s)))
                spin.append(s[0])
                grid += step
            pick = rng.random() * total
            for target, r in moves:
                pick -= r
                if pick < 0:
                    break
            flips += target[0] != state[0]
            state = target
        taus = []
        for series in (energy, spin):
            mean = sum(series) / len(series)
            var = sum((v - mean) ** 2 for v in series) / len(series)
            tau, lag = 1.0, 1
            while lag < 2000:  # integrated time 1 + 2 sum rho, window 6 tau
                rho = sum((series[k] - mean) * (series[k + lag] - mean) for k in range(0, len(series) - lag, 7)) / (len(range(0, len(series) - lag, 7)) * var)
                tau += 2 * rho
                if lag > 6 * tau:
                    break
                lag += 1
            taus.append(tau)
        per_time = limit / now
        need = 20000 * 5 * max(taus) * per_time
        print(f"  {name}: {per_time:.2f} events per unit time, {limit / flips:.1f} events per flip, integrated time {taus[0]:.1f} (energy) {taus[1]:.1f} (spin 0); "
              f"20,000 samples at 5 times the larger need {need:.2e} events; this loop does {limit / (time.time() - started):.2e} events per second", flush=True)


def scan():
    print("== largest passing spread, fields switched on")
    for name, seed, draws, sigmas in (("dev-petersen-noise", 613, 1000, (0.02, 0.05, 0.08, 0.1, 0.15, 0.2, 0.25)), ("dev-cube4-noise", 614, 150, (0.05, 0.08, 0.1, 0.15, 0.2))):
        n, edges, _, k2 = load(name)
        rng = random.Random(seed)
        fields = [round(0.2 * (2 * rng.random() - 1), 3) for _ in range(n)]
        for sigma in sigmas:
            run(f"{name} with fields up to 0.2, sigma {sigma}", n, edges, fields, k2, draws, 620, sigma=sigma)


SECTIONS = {"scan": scan, "noise1": noise1, "power": power, "clock": clock}

if __name__ == "__main__":
    for section in sys.argv[1:] or SECTIONS:
        SECTIONS[section]()
