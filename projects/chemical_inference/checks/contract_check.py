#!/usr/bin/env python3
"""Seat 6B's check of PROTOCOL.md draft 0, written from the protocol text alone.

    python3 checks/contract_check.py            every section
    python3 checks/contract_check.py algebra    one section: algebra, sampling, funnel, noise

Statements here are about the protocol's models. Standard library only.
"""
from __future__ import annotations

import itertools
import json
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPIN = (1, -1)
RT = 0.593


# ---------- Model A, from the definitions ----------

def compile_ideal(edges, fields, k2):
    """A3. Loads keyed (edge index, a, b) and (unit, a)."""
    x, y = {}, {}
    for e, (_, _, coupling) in enumerate(edges):
        eta = math.expm1(2 * abs(coupling))
        load = 2 * eta / ((k2 - 2 * eta) + math.sqrt(k2 * (k2 - 4 * eta)))
        for a in SPIN:
            for b in SPIN:
                x[e, a, b] = load if (a * b > 0) == (coupling > 0) else 0.0
    for i, h in enumerate(fields):
        y[i, 1] = math.expm1(2 * h) if h > 0 else 0.0
        y[i, -1] = math.expm1(-2 * h) if h < 0 else 0.0
    return x, y


def microstates(n, edges, x, y, k2):
    """Every microstate of positive weight, with its weight as the literal product in the protocol.

    A state is (spins, per-edge state, per-unit field pocket). An edge state is ("open", i_side, j_side)
    or ("bridged",). A side is None or the species (a, b) it holds.
    """
    out = {}
    for spins in itertools.product(SPIN, repeat=n):
        per_edge = []
        for e, edge in enumerate(edges):
            a, b = spins[edge[0]], spins[edge[1]]
            left = [(None, 1)] + [((a, other), x[e, a, other]) for other in SPIN if x[e, a, other] > 0]
            right = [(None, 1)] + [((other, b), x[e, other, b]) for other in SPIN if x[e, other, b] > 0]
            options = [(("open", l, r), wl * wr) for l, wl in left for r, wr in right]
            if x[e, a, b] > 0:
                options.append((("bridged",), k2 * x[e, a, b]))
            per_edge.append(options)
        per_unit = [[(0, 1)] + ([(1, y[i, spins[i]])] if y[i, spins[i]] > 0 else []) for i in range(n)]
        for edge_choice in itertools.product(*per_edge):
            for unit_choice in itertools.product(*per_unit):
                weight = 1
                for _, w in edge_choice + unit_choice:
                    weight = weight * w
                out[spins, tuple(s for s, _ in edge_choice), tuple(s for s, _ in unit_choice)] = weight
    return out


def transitions(state, n, edges, x, y, k2, rates):
    """R1 to R4 written from the protocol, with rates only. No weight is consulted."""
    spins, edge_states, pockets = state
    for e, edge in enumerate(edges):
        a, b = spins[edge[0]], spins[edge[1]]
        now = edge_states[e]

        def with_edge(new, e=e):
            return spins, edge_states[:e] + (new,) + edge_states[e + 1:], pockets

        if now[0] == "bridged":
            yield with_edge(("open", (a, b), None)), rates["k_close"] / k2
            yield with_edge(("open", None, (a, b))), rates["k_close"] / k2
            continue
        _, left, right = now
        if left is None:
            for other in SPIN:
                if x[e, a, other] > 0:
                    yield with_edge(("open", (a, other), right)), rates["k_off"] * x[e, a, other]
        else:
            yield with_edge(("open", None, right)), rates["k_off"]
        if right is None:
            for other in SPIN:
                if x[e, other, b] > 0:
                    yield with_edge(("open", left, (other, b))), rates["k_off"] * x[e, other, b]
        else:
            yield with_edge(("open", left, None)), rates["k_off"]
        if (left == (a, b) and right is None) or (right == (a, b) and left is None):
            yield with_edge(("bridged",)), rates["k_close"]
    for i in range(n):
        load = y[i, spins[i]]
        if pockets[i]:
            yield (spins, edge_states, pockets[:i] + (0,) + pockets[i + 1:]), rates["k_h"]
        elif load > 0:
            yield (spins, edge_states, pockets[:i] + (1,) + pockets[i + 1:]), rates["k_h"] * load
        free = pockets[i] == 0
        for e, edge in enumerate(edges):
            if i in edge[:2]:
                now = edge_states[e]
                if now[0] == "bridged" or now[1 if edge[0] == i else 2] is not None:
                    free = False
        if free:
            yield (spins[:i] + (-spins[i],) + spins[i + 1:], edge_states, pockets), rates["k_flip"]


def edge_partition(x, e, a, b, k2):
    left = x[e, a, 1] + x[e, a, -1]
    right = x[e, 1, b] + x[e, -1, b]
    return (1 + left) * (1 + right) + k2 * x[e, a, b]


def algebra():
    print("== algebra (A1 to A5)")
    rng = random.Random(601)
    graphs = {"edge": (2, [(0, 1)]), "path3": (3, [(0, 1), (1, 2)]), "triangle": (3, [(0, 1), (1, 2), (0, 2)]),
              "double-edge-star": (4, [(0, 1), (0, 2), (0, 3)])}
    rates = {"k_off": 1.3, "k_h": 0.7, "k_close": 9.0, "k_flip": 0.4}
    worst_a2 = worst_db = worst_a5 = 0.0
    for name, (n, plain) in graphs.items():
        edges = [(i, j, 0.0) for i, j in plain]
        # A1 in exact rational arithmetic, all four species present on each edge.
        x = {(e, a, b): Fraction(rng.randint(1, 40), 40) for e in range(len(edges)) for a in SPIN for b in SPIN}
        y = {(i, a): Fraction(rng.randint(1, 40), 20) for i in range(n) for a in SPIN}
        k2 = Fraction(rng.randint(50, 200))
        if len(edges) <= 2:
            states = microstates(n, edges, x, y, k2)
            by_spin = {}
            for (spins, _, _), w in states.items():
                by_spin[spins] = by_spin.get(spins, 0) + w
            for spins, total in by_spin.items():
                product = Fraction(1)
                for e, (i, j, _) in enumerate(edges):
                    product *= edge_partition(x, e, spins[i], spins[j], k2)
                for i in range(n):
                    product *= 1 + y[i, spins[i]]
                assert product == total, "A1 fails"
        # A2 with floats and arbitrary loads.
        xf = {k: float(v) for k, v in x.items()}
        yf = {k: float(v) for k, v in y.items()}
        kf = float(k2)
        logs = {}
        for spins in itertools.product(SPIN, repeat=n):
            logs[spins] = sum(math.log(edge_partition(xf, e, spins[i], spins[j], kf)) for e, (i, j, _) in enumerate(edges)) + sum(
                math.log1p(yf[i, spins[i]]) for i in range(n))
        h = [0.5 * math.log((1 + yf[i, 1]) / (1 + yf[i, -1])) for i in range(n)]
        coupling = []
        for e, (i, j, _) in enumerate(edges):
            z = {(a, b): math.log(edge_partition(xf, e, a, b, kf)) for a in SPIN for b in SPIN}
            coupling.append((z[1, 1] + z[-1, -1] - z[1, -1] - z[-1, 1]) / 4)
            h[i] += (z[1, 1] + z[1, -1] - z[-1, 1] - z[-1, -1]) / 4
            h[j] += (z[1, 1] + z[-1, 1] - z[1, -1] - z[-1, -1]) / 4
        gaps = [logs[s] - sum(coupling[e] * s[i] * s[j] for e, (i, j, _) in enumerate(edges)) - sum(h[i] * s[i] for i in range(n)) for s in logs]
        worst_a2 = max(worst_a2, max(gaps) - min(gaps))
        # A4 on the explicit chain: rates from R1 to R4, weights from the product. They share no code.
        if len(edges) == 3:
            for key in x:  # two species per edge keep the chain small
                if key[1] * key[2] < 0:
                    xf[key] = 0.0
        states = microstates(n, edges, xf, yf, kf)
        flow, count = {}, 0
        for s in states:
            for t, r in transitions(s, n, edges, xf, yf, kf, rates):
                assert t in states, "a transition leaves the state space"
                flow[s, t] = flow.get((s, t), 0.0) + r
                count += 1
        for (s, t), r in flow.items():
            assert (t, s) in flow, "unpaired transition"
            f, g = states[s] * r, states[t] * flow[t, s]
            worst_db = max(worst_db, abs(f - g) / max(f, g))
        seen, stack = {next(iter(states))}, [next(iter(states))]
        neighbours = {}
        for s, t in flow:
            neighbours.setdefault(s, []).append(t)
        while stack:
            for t in neighbours[stack.pop()]:
                if t not in seen:
                    seen.add(t)
                    stack.append(t)
        assert len(seen) == len(states), "more than one class"
        # A5: r_i(s) = k_flip * P(every pocket of i empty | s), and it is reversible for p_A.
        total, empty = {}, {}
        for (spins, edge_states, pockets), w in states.items():
            total[spins] = total.get(spins, 0.0) + w
            for i in range(n):
                free = pockets[i] == 0 and all(
                    edge_states[e][0] == "open" and edge_states[e][1 if edges[e][0] == i else 2] is None for e in range(len(edges)) if i in edges[e][:2])
                if free:
                    empty[spins, i] = empty.get((spins, i), 0.0) + w
        for spins in total:
            for i in range(n):
                formula = 1 / (1 + yf[i, spins[i]])
                for e, (p, q, _) in enumerate(edges):
                    if i == p:
                        formula *= (1 + xf[e, 1, spins[q]] + xf[e, -1, spins[q]]) / edge_partition(xf, e, spins[p], spins[q], kf)
                    elif i == q:
                        formula *= (1 + xf[e, spins[p], 1] + xf[e, spins[p], -1]) / edge_partition(xf, e, spins[p], spins[q], kf)
                worst_a5 = max(worst_a5, abs(empty[spins, i] / total[spins] / formula - 1))
                other = spins[:i] + (-spins[i],) + spins[i + 1:]
                worst_a5 = max(worst_a5, abs(empty[spins, i] / empty[other, i] - 1))
        print(f"  {name}: {len(states)} microstates, {count} transitions, one class")
    print(f"  A1 exact in rationals (edge, path3). A2 worst residual {worst_a2:.1e}. A4 worst relative residual {worst_db:.1e}. A5 worst {worst_a5:.1e}")
    worst = 0.0
    for k2 in (5.0, 100.0, 1e4):
        ceiling = 0.5 * math.log(1 + k2 / 4)
        for step in range(1, 200):
            j = ceiling * step / 200
            x, _ = compile_ideal([(0, 1, j)], [0, 0], k2)
            z = {(a, b): edge_partition(x, 0, a, b, k2) for a in SPIN for b in SPIN}
            worst = max(worst, abs(0.25 * math.log(z[1, 1] * z[-1, -1] / (z[1, -1] * z[-1, 1])) - j))
            assert x[0, 1, 1] <= 1
        beyond = 0.5 * math.log(1 + k2 * 1.5 / 2.5 ** 2)
        assert beyond < ceiling
    print(f"  A3 worst |J error| {worst:.1e} over three K2 values; past x = 1 the coupling falls")
    # P2 with the R2 rates exactly as printed.
    d_i, d_j, d_c, k = 1.5, 0.7, 1.2, 100.0
    x0 = 0.1
    left, bridged = x0 * d_i, k * x0 * d_i * d_j * d_c
    print(f"  P2 with R2's printed reverse k_close/K2: forward/reverse flow ratio {left * 1.0 / (bridged * 1.0 / k):.3f}, not 1")


# ---------- sampling traps in G1.3 ----------

def solve_small(edges, fields, k2, rates):
    n = len(fields)
    x, y = compile_ideal(edges, fields, k2)
    states = microstates(n, edges, x, y, k2)
    exact, jump = {}, {}
    total = sum(states.values())
    exit_total = 0.0
    for s, w in states.items():
        exit_rate = sum(r for _, r in transitions(s, n, edges, x, y, k2, rates))
        exact[s[0]] = exact.get(s[0], 0.0) + w / total
        jump[s[0]] = jump.get(s[0], 0.0) + w * exit_rate
        exit_total += w * exit_rate
    return exact, {s: v / exit_total for s, v in jump.items()}, exit_total / total


def sampling():
    print("== sampling (G1.3)")
    rates = {"k_off": 1.0, "k_h": 1.0, "k_close": 10.0, "k_flip": 1.0}
    for name in ("dev-edge", "dev-triangle-frustrated"):
        case = json.loads((HERE.parent / "cases" / "dev" / f"{name}.json").read_text())
        exact, jump, events = solve_small([tuple(e) for e in case["edges"]], case["fields"], case["K2"], rates)
        tv = 0.5 * sum(abs(exact[s] - jump[s]) for s in exact)
        chi = 20000 * sum((exact[s] - jump[s]) ** 2 / exact[s] for s in exact)
        print(f"  {name}: sampling every k-th event instead of every fixed time: TV {tv:.4f}, expected chi-square shift at 20,000 samples {chi:.0f}, {events:.2f} events per unit time")


# ---------- Model F, from the definitions ----------

def survival(matched, mismatched, open_sites, a, disc, open_disc, c, l, digestions=1):
    q = -math.expm1(-a)
    closed = q ** matched * (-math.expm1(-a / disc)) ** mismatched
    if open_sites:
        closed *= 0.0 if open_disc is None else (-math.expm1(-a / open_disc)) ** open_sites
    return closed * c ** digestions + (1 - closed) * l ** digestions


def funnel():
    print("== funnel (F1 to F4)")
    rng = random.Random(602)
    worst = 0.0
    for _ in range(200000):
        n = rng.randint(1, 40)
        a = 10 ** rng.uniform(-6, 2)
        disc = 10 ** rng.uniform(0, 7)
        c = rng.random()
        l = 10 ** rng.uniform(-9, 0)
        d = rng.randint(1, 4)
        t, m = survival(n, 0, 0, a, disc, None, c, l, d), survival(n - 1, 1, 0, a, disc, None, c, l, d)
        worst = max(worst, t / m / disc)
    print(f"  F1, one round, discrimination >= 1: largest enrichment / discrimination in 200,000 draws {worst:.6f}")
    t, m = survival(8, 0, 0, 1.7, 0.5, None, 1, 0), survival(7, 1, 0, 1.7, 0.5, None, 1, 0)
    print(f"  F1 with discrimination 0.5: enrichment {t / m:.3f}, above the discrimination")
    t, m = survival(8, 0, 0, 1.7, 1e4, None, 1, 1e-3), survival(7, 1, 0, 1.7, 1e4, None, 1, 1e-3)
    print(f"  F1 over two re-challenge rounds: {(t / m) ** 2:.0f} with discrimination 10000, per-round {t / m:.0f}")
    l = 1e-3
    two_open = survival(6, 0, 2, 1.7, 1e4, None, 1, l)
    print(f"  F2, target with two open sites, leak 1e-3: against three-open {two_open / survival(5, 0, 3, 1.7, 1e4, None, 1, l):.4f}, "
          f"against one mismatch and none open {two_open / survival(7, 1, 0, 1.7, 1e4, None, 1, l):.4f}, "
          f"against a fully sealed wrong answer {two_open / survival(8, 0, 0, 1.7, 1e4, None, 1, l):.5f}")
    soft = survival(5, 0, 1, 1.2, 5, 40, 0.9, 0.05) / survival(4, 1, 1, 1.2, 5, 40, 0.9, 0.05)
    print(f"  F2 with a finite open discrimination (dev-closure-soft settings): enrichment {soft:.4f}, not 1")
    for d in (1, 2, 4, 8):
        t, m = survival(8, 0, 0, 1.7, 1e4, None, 1, 1e-3, d), survival(7, 1, 0, 1.7, 1e4, None, 1, 1e-3, d)
        print(f"  F3, {d} digestions: enrichment {t / m:.1f}, ceiling {-math.expm1(-1.7) / -math.expm1(-1.7e-4):.1f}")
    s, r, u = 0.5, 0.8, 4
    print(f"  F4: target keeps r*E^-u = {r * s ** u:.4f}; E^-u = {s ** u:.4f} only when base recovery is 1")
    p = survival(7, 0, 1, 1.7, 1e4, None, 1, 1e-6)
    print(f"  G2: dev-closure-8 one-open class survives {p:.1e}: chance a correct million-molecule run sees none {math.exp(-1e6 * p):.2f}, and then its standard error is 0")


# ---------- noise gate ----------

def ising_logs(n, edges, h):
    """Log weight of every state by doubling; bit i set when s_i = +1."""
    near = [[] for _ in range(n)]
    for i, j, coupling in edges:
        near[max(i, j)].append((min(i, j), coupling))
    logs = [0.0]
    for k in range(n):
        local = [h[k]]
        couple = dict()
        for i, coupling in near[k]:
            couple[i] = couple.get(i, 0.0) + coupling
        for i in range(k):
            g = couple.get(i, 0.0)
            local = [v - g for v in local] + [v + g for v in local] if g else local + local
        logs = [v - f for v, f in zip(logs, local)] + [v + f for v, f in zip(logs, local)]
    return logs


def normalise(logs):
    top = max(logs)
    weights = [math.exp(v - top) for v in logs]
    total = math.fsum(weights)
    return [w / total for w in weights]


def perturbed_parameters(edges, fields, k2, x, y, rng, dose, sigma, cross):
    spread = sigma / RT
    dosed = {k: v * math.exp(dose * rng.gauss(0, 1)) if v else 0.0 for k, v in x.items()}
    dosed_y = {k: v * math.exp(dose * rng.gauss(0, 1) + spread * rng.gauss(0, 1)) if v else 0.0 for k, v in y.items()}
    c = cross * 2 * sum(dosed.values())
    n = len(fields)
    h = [0.5 * math.log((1 + dosed_y[i, 1]) / (1 + dosed_y[i, -1])) for i in range(n)]
    out = []
    for e, (i, j, _) in enumerate(edges):
        di = {(a, b): math.exp(spread * rng.gauss(0, 1)) for a in SPIN for b in SPIN}
        dj = {(a, b): math.exp(spread * rng.gauss(0, 1)) for a in SPIN for b in SPIN}
        dc = {(a, b): math.exp(spread * rng.gauss(0, 1)) for a in SPIN for b in SPIN}
        z = {}
        for a in SPIN:
            for b in SPIN:
                left = 1 + c + sum(dosed[e, a, o] * di[a, o] for o in SPIN)
                right = 1 + c + sum(dosed[e, o, b] * dj[o, b] for o in SPIN)
                z[a, b] = math.log(left * right + k2 * dosed[e, a, b] * di[a, b] * dj[a, b] * dc[a, b])
        out.append((i, j, (z[1, 1] + z[-1, -1] - z[1, -1] - z[-1, 1]) / 4))
        h[i] += (z[1, 1] + z[1, -1] - z[-1, 1] - z[-1, -1]) / 4
        h[j] += (z[1, 1] + z[-1, 1] - z[1, -1] - z[-1, -1]) / 4
    return out, h


def rank(values, share):
    ordered = sorted(values)
    return ordered[max(0, math.ceil(share * len(ordered)) - 1)]


def noise_row(label, n, edges, fields, k2, draws, seed, sigma=0.25, dose=0.02, cross=1e-3):
    target_logs = ising_logs(n, edges, fields)
    target = normalise(target_logs)
    top = max(target_logs)
    ground = [s for s, v in enumerate(target_logs) if v > top - 1e-9]
    share = math.fsum(target[s] for s in ground)
    x, y = compile_ideal(edges, fields, k2)
    rng = random.Random(seed)
    lost, tvs, argmax = [], [], 0
    for _ in range(draws):
        je, h = perturbed_parameters(edges, fields, k2, x, y, rng, dose, sigma, cross)
        p = normalise(ising_logs(n, je, h))
        lost.append(-math.log2(math.fsum(p[s] for s in ground) / share))
        tvs.append(0.5 * math.fsum(abs(a - b) for a, b in zip(p, target)))
        argmax += max(range(len(p)), key=p.__getitem__) in ground
    blank = math.log2(share / (len(ground) / 2 ** n))
    print(f"  {label}: p*(G) {share:.3f}, blank design loses {blank:.2f} bits; bits lost median {rank(lost, .5):.2f}, 95th {rank(lost, .95):.2f}, "
          f"share negative {sum(v < 0 for v in lost) / draws:.2f}; TV median {rank(tvs, .5):.2f}, 95th {rank(tvs, .95):.2f}; right mode {argmax / draws:.2f}", flush=True)
    return lost, tvs


def noise():
    print("== noise gate (my reading of P1 to P3)")
    dev = HERE.parent / "cases" / "dev"
    for name in ("dev-k33-noise", "dev-petersen-noise", "dev-cube4-noise"):
        case = json.loads((dev / f"{name}.json").read_text())
        edges = [tuple(e) for e in case["edges"]]
        draws = 200 if case["n"] == 16 else 1000
        for sigma in (0.25, 0.40):
            noise_row(f"{name}, sigma {sigma}", case["n"], edges, case["fields"], case["K2"], draws, 603, sigma)
    # The same graph with other coupling scales: the case author's choice moves the gate.
    case = json.loads((dev / "dev-petersen-noise.json").read_text())
    for scale in (0.1, 0.25, 0.5, 1.0, 1.35):
        noise_row(f"Petersen, couplings x {scale}", 10, [(i, j, c * scale) for i, j, c in case["edges"]], case["fields"], 100.0, 1000, 604)
    # A design that is uniformly too cold: every coupling 30 percent too strong.
    edges = [tuple(e) for e in case["edges"]]
    target = normalise(ising_logs(10, edges, case["fields"]))
    cold = normalise(ising_logs(10, [(i, j, 1.3 * c) for i, j, c in edges], case["fields"]))
    best = max(target)
    ground = [s for s, v in enumerate(target) if v > best * (1 - 1e-9)]
    lost = -math.log2(sum(cold[s] for s in ground) / sum(target[s] for s in ground))
    print(f"  Petersen with every coupling 30 percent too strong: bits lost {lost:.2f}, TV {0.5 * sum(abs(a - b) for a, b in zip(cold, target)):.2f}")


SECTIONS = {"algebra": algebra, "sampling": sampling, "funnel": funnel, "noise": noise}

if __name__ == "__main__":
    for section in sys.argv[1:] or SECTIONS:
        SECTIONS[section]()
