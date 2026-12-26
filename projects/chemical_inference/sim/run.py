#!/usr/bin/env python3
"""Seat 6A's simulators for PROTOCOL.md.

    python3 sim/run.py ising   CASE.json OUT.json
    python3 sim/run.py funnel  CASE.json OUT.json
    python3 sim/run.py readout CASE.json OUT.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import chain  # noqa: E402
import gillespie  # noqa: E402
import model_a  # noqa: E402
import model_f  # noqa: E402
import perturb  # noqa: E402
import readout  # noqa: E402
import relax  # noqa: E402

ISING_CASE = "gamma.chemical_inference.case/v2"
ISING_RESULT = "gamma.chemical_inference.result/v2"
FUNNEL_CASE = "gamma.chemical_inference.funnel-case/v1"
FUNNEL_RESULT = "gamma.chemical_inference.funnel-result/v1"
READOUT_CASE = "gamma.chemical_inference.readout-case/v1"
READOUT_RESULT = "gamma.chemical_inference.readout-result/v1"
CHAIN_EDGES = 3  # the explicit microstate chain is built up to this many edges
RELAX_SPINS = 10  # the slow-flip and Glauber relaxation times are computed up to this many spins


def expect(case: dict, schema: str) -> None:
    if case.get("schema") != schema:
        raise ValueError(f"expected schema {schema}, got {case.get('schema')}")


def run_ising(case: dict) -> dict:
    expect(case, ISING_CASE)
    system = model_a.compile_case(case)
    logs = model_a.target_logs(case)
    target, exact = model_a.normalise(logs), model_a.normalise(model_a.log_weights(system))
    ground = model_a.ground_states(logs)
    couplings, fields = model_a.effective_objective(system)
    out = {
        "schema": ISING_RESULT, "id": case["id"], "seat": "6A",
        "exact_marginal": exact, "target_marginal": target,
        "tv": model_a.total_variation(exact, target),
        "ground_states": ground, "gap": model_a.gap(logs),
        "bits_lost": model_a.bits_lost(exact, target, ground), "blank_bits_lost": model_a.blank_bits_lost(target, ground),
        "mode_in_ground_states": model_a.mode_in(exact, ground),
        "effective_J": couplings, "effective_h": fields,
        "loads": [max(e.side_i) for e in system.edges],
        "foreign_load": model_a.nominal_cross(case), "coupling_ceiling": model_a.ceiling(system.k2, model_a.nominal_cross(case)),
    }
    if len(case["edges"]) <= CHAIN_EDGES:
        out["chain"] = chain.Chain(system, case["kinetics"]).report(exact)
    energy = [-v for v in logs]
    if case["n"] <= RELAX_SPINS:
        out["relaxation"] = relax.compare(system, case["kinetics"]["k_flip"], energy)
    if case.get("stochastic"):
        out["stochastic"] = gillespie.stochastic(system, case["kinetics"], case["stochastic"], energy, exact, ground)
    if case.get("perturbation"):
        out["perturbed"] = perturb.perturbed(case)
    return out


def run_funnel(case: dict) -> dict:
    expect(case, FUNNEL_CASE)
    return {"schema": FUNNEL_RESULT, "id": case["id"], "seat": "6A", **model_f.run(case)}


def run_readout(case: dict) -> dict:
    expect(case, READOUT_CASE)
    expect(case["ising"], ISING_CASE)
    return {"schema": READOUT_RESULT, "id": case["id"], "seat": "6A", **readout.run(case)}


COMMANDS = {"ising": run_ising, "funnel": run_funnel, "readout": run_readout}


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[0] not in COMMANDS:
        print(__doc__, file=sys.stderr)
        return 2
    case = json.loads(Path(argv[1]).read_text())
    Path(argv[2]).write_text(json.dumps(COMMANDS[argv[0]](case), allow_nan=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
