#!/usr/bin/env python3
"""How small cross-talk must be for many programmed instances to share one tube, in Model A. Arithmetic on a model; nothing was measured.

    python3 crosstalk.py [--sim PATH_TO_sim]      --sim also checks the limit against the frozen compiler

Model A (PROTOCOL.md): every arm binds every foreign edge pocket at `crosstalk` times its load, so a pocket carries the foreign load
c = crosstalk * (total arm load in the bath). A coupling J with cooperativity K2 can be reached at a load of at most 1 only while
K2 / (2 + c)^2 >= exp(2|J|) - 1, which gives c_max = sqrt(K2 / (exp(2|J|) - 1)) - 2.

ASSUMPTION: each pooled instance is programmed by its own bridge species, four an edge, none shared between instances.
Two totals for the bath:
  filler      the protocol's rule: inert arms hold the total at 4 an edge, whatever the couplings.
  no filler   kinder to chemistry: only the two loads each coupling needs are present. They grow with c, so the limit is solved for.
"""
import argparse, json, math, sys

INPUTS = {
    "K2": 100.0,                                  # cooperativity of the gated cases (PROTOCOL.md, Cases)
    "coupling_low": 0.5, "coupling_high": 1.2,    # study B1's first range, uniform in magnitude
    "species_per_edge": 4,                        # PROTOCOL.md, Model A
    "edges_per_spin": 2,                          # four-regular graphs, study B1
    "development_crosstalk": 0.001,               # cases/make_dev.py
    "win_factor": 10,                             # PROTOCOL.md, G3
    "run_usd": 250.0,                             # ledger: low reagents, deep reads (unverified)
    "cpu_core_hour_usd": 0.1,                     # ledger: high end (assumed)
    "reads": 1e9, "miss_probability": 1e-3,       # ledger (assumed)
    "worst_solver_seconds": {"64": 0.475, "96": 5.28, "128": 10.2, "145": 206.3},   # study B1, first range
}


def needed(j): return math.expm1(2 * abs(j))
def largest_foreign_load(j, k2): return math.sqrt(k2 / needed(j)) - 2


def load(j, k2, c):
    """The smaller x with K2 x / (1 + c + x)^2 = exp(2|J|) - 1."""
    eta, base = needed(j), 1 + c; b = k2 - 2 * eta * base; return 2 * eta * base * base / (b + math.sqrt(b * b - 4 * eta * eta * base * base))


def no_filler_limit(k2, low, high, steps=400):
    """Largest crosstalk * edges in the bath: the maximum over c of c / (mean load an edge brings at that c)."""
    top = largest_foreign_load(high, k2); js = [low + (high - low) * (i + 0.5) / steps for i in range(steps)]
    return max((c / (2 * sum(load(j, k2, c) for j in js) / steps), c) for c in (top * k / 400 for k in range(1, 401)))


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--sim"); args = parser.parse_args(); I = INPUTS
    k2, high = I["K2"], I["coupling_high"]; c = largest_foreign_load(high, k2); loose, at = no_filler_limit(k2, I["coupling_low"], high)
    print(json.dumps(I)); print(f"\nLargest foreign load at |J| = {high}: {c:.4f}. Crosstalk times edges in the bath: at most {c / I['species_per_edge']:.4f} with filler, {loose:.3f} without (reached at c = {at:.3f}).")
    cap = I["reads"] / -math.log(I["miss_probability"]); print(f"One run reads out at most {cap:.3g} instances.\n")
    print("| Spins | Edges | Instances a ten-fold win needs in one run | Largest crosstalk, filler | Largest crosstalk, no filler | Instances that fit at the development crosstalk, filler | No filler |\n" + "| --- " * 7 + "|")
    for n, seconds in I["worst_solver_seconds"].items():
        edges = int(n) * I["edges_per_spin"]; m = I["win_factor"] * I["run_usd"] / (seconds * I["cpu_core_hour_usd"] / 3600); d = I["development_crosstalk"]
        fits = [f"{math.floor(x / (d * edges))}" for x in (c / I["species_per_edge"], loose)]
        limits = [f"{x / (m * edges):.2g}" for x in (c / I["species_per_edge"], loose)] if m <= cap else ["no win possible: over the read count"] * 2
        print(f"| {n} | {edges} | {m:.3g} | {limits[0]} | {limits[1]} | {fits[0]} | {fits[1]} |")
    if args.sim:
        sys.path.insert(0, args.sim); import model_a
        for j in (0.5, 0.9, 1.2):
            top = largest_foreign_load(j, k2); x = model_a.edge_dose(j, k2, top * (1 - 1e-9)); assert x <= 1 and abs(x - 1) < 1e-4, x
            assert abs(load(j, k2, top / 2) - model_a.edge_dose(j, k2, top / 2)) < 1e-12
            try: model_a.edge_dose(j, k2, top * (1 + 1e-6)); raise SystemExit("the compiler accepted a load past the limit")
            except ValueError: pass
        print("\nThe frozen compiler reaches |J| = 0.5, 0.9 and 1.2 just below each limit, at a load of 1, and refuses just above it.")


if __name__ == "__main__": main()
