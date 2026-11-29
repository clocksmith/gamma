#!/usr/bin/env python3
"""Reproducible empirical probe for Obligation O5 (SciPy / HiGHS checkable proof capability).

Verifies directly against the installed SciPy + bundled HiGHS runtime:
  1. Which options `scipy.optimize.milp` declares as supported (`supported_options`), and
     whether the bundled HiGHS C++ options/wrapper library exposes any VIPR / VeriPB / MIP
     certificate export option.
  2. What result attributes `scipy.optimize.milp` returns on:
       (a) an integer-infeasible MIP (`2*x == 1`, `x in {0, 1}`), and
       (b) a non-trivial integer gap MIP (`x + y >= 1.5`, `x, y in {0, 1}`).
  3. Whether `scipy.optimize.linprog(..., method="highs")` exposes dual marginals usable for an
     independently checkable integer-potential root-LP lower bound (Lemma 2).

Prints pure JSON to stdout.
"""
from __future__ import annotations

import ast
import inspect
import json
import pathlib
import platform
import re
import subprocess
import sys
from typing import Any

import numpy as np
import scipy
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
import scipy.optimize._milp as _milp_mod


def _extract_supported_options() -> list[str]:
    src = inspect.getsource(_milp_mod._milp_iv)
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "supported_options":
                    val = ast.literal_eval(node.value)
                    return sorted(str(x) for x in val)
    return []


def _capture_highs_banner() -> tuple[str, str]:
    code = (
        "import numpy as np; from scipy.optimize import Bounds, LinearConstraint, milp; "
        "milp(c=np.array([1.0]), integrality=np.array([1]), bounds=Bounds(0, 1), "
        "constraints=LinearConstraint(np.array([[2.0]]), [1.0], [1.0]), options={'disp': True})"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
    m = re.search(r"Running HiGHS\s+([0-9.]+)\s*\(git hash:\s*([^)]+)\)", combined)
    if not m:
        return "unknown", "unknown"
    return m.group(1), m.group(2)


def _scan_highs_option_binaries() -> dict[str, Any]:
    mod = sys.modules[_milp_mod._highs_wrapper.__module__]
    base_dir = pathlib.Path(mod.__file__).resolve().parent
    option_binaries = sorted(base_dir.glob("*options*.so"))
    if not option_binaries:
        option_binaries = sorted(base_dir.glob("*.so"))
    scanned = [p.name for p in option_binaries]
    hits: dict[str, list[str]] = {}
    for kw in ("vipr", "veripb", "proof", "certif"):
        kw_b = kw.encode("ascii")
        found: set[str] = set()
        for p in option_binaries:
            raw = p.read_bytes()
            for chunk in raw.split(b"\x00"):
                if 2 < len(chunk) < 90 and kw_b in chunk.lower():
                    txt = chunk.decode("ascii", "ignore")
                    if "highs" in txt.lower() or "mip" in txt.lower() or "vipr" in txt.lower() or "veripb" in txt.lower() or "cert" in txt.lower() or "proof" in txt.lower():
                        found.add(txt)
        hits[kw] = sorted(found)[:20]
    return {"binaries_scanned": scanned, "option_string_hits": hits}


def probe() -> dict[str, Any]:
    accepted_options = _extract_supported_options()
    highs_version, highs_git_hash = _capture_highs_banner()
    bin_scan = _scan_highs_option_binaries()

    # 1. Integer-infeasible MIP: 2*x == 1, x in {0, 1}
    res_infeas = milp(
        c=np.array([1.0]),
        integrality=np.array([1]),
        bounds=Bounds(0, 1),
        constraints=LinearConstraint(np.array([[2.0]]), [1.0], [1.0]),
    )

    # 2. Non-trivial integer gap MIP: min x + y s.t. x + y >= 1.5, x, y in {0, 1} (LP=1.5, IP=2.0)
    res_gap = milp(
        c=np.array([1.0, 1.0]),
        integrality=np.array([1, 1]),
        bounds=Bounds(0, 1),
        constraints=LinearConstraint(np.array([[1.0, 1.0]]), [1.5], [np.inf]),
    )

    # 3. Root LP dual marginals via linprog(..., method="highs")
    res_lp = linprog(
        c=np.array([1.0, 1.0]),
        A_ub=np.array([[-1.0, -1.0]]),
        b_ub=np.array([-1.5]),
        bounds=[(0, 1), (0, 1)],
        method="highs",
    )

    infeas_keys = sorted(res_infeas.keys())
    gap_keys = sorted(res_gap.keys())
    has_mip_proof_object = any(
        any(tok in k.lower() for tok in ("proof", "cert", "vipr", "veripb", "tree", "cut"))
        for k in set(infeas_keys) | set(gap_keys)
    )
    has_option_proof_export = any(
        len(bin_scan["option_string_hits"][kw]) > 0 for kw in ("vipr", "veripb", "certif")
    )

    lp_dual_available = (
        res_lp.status == 0
        and res_lp.ineqlin is not None
        and res_lp.ineqlin.marginals is not None
        and len(res_lp.ineqlin.marginals) == 1
    )

    return {
        "schema": "bits-o5-highs-probe-v1",
        "python_version": platform.python_version(),
        "scipy_version": scipy.__version__,
        "numpy_version": np.__version__,
        "highs_version": highs_version,
        "highs_git_hash": highs_git_hash,
        "milp_supported_options": accepted_options,
        "highs_options_binary_scan": bin_scan,
        "infeasible_mip_probe": {
            "status": int(res_infeas.status),
            "success": bool(res_infeas.success),
            "message": str(res_infeas.message),
            "mip_dual_bound": None if res_infeas.mip_dual_bound is None else float(res_infeas.mip_dual_bound),
            "result_keys": infeas_keys,
        },
        "gap_mip_probe": {
            "status": int(res_gap.status),
            "fun": None if res_gap.fun is None else float(res_gap.fun),
            "mip_dual_bound": None if res_gap.mip_dual_bound is None else float(res_gap.mip_dual_bound),
            "result_keys": gap_keys,
        },
        "root_lp_dual_probe": {
            "status": int(res_lp.status),
            "fun": None if res_lp.fun is None else float(res_lp.fun),
            "ineqlin_marginals": None if not lp_dual_available else [float(x) for x in res_lp.ineqlin.marginals],
            "lp_dual_export_supported": bool(lp_dual_available),
        },
        "o5_verdict": {
            "highs_exports_checkable_mip_proof": bool(has_mip_proof_object or has_option_proof_export),
            "highs_exports_root_lp_duals": bool(lp_dual_available),
            "evidence_classes": {
                "feasible_dictionary": "independently replayed upper bound",
                "checkable_relaxation_bound": "exact integer potentials verified by Lemma 2 (e.g. root LP / Lagrangian dual)",
                "integer_infeasibility_proof": "retained proof verified by a separate checker (solver INFEASIBLE status or scalar mip_dual_bound is NOT one)",
            },
            "policy": (
                "Retain HiGHS MIP as a strong performance baseline and report solver-claimed verdicts "
                "and bounds in a separate column from independently certified verdicts. Never claim "
                "another method beat HiGHS at solving solely because it emitted a checkable certificate."
            ),
        },
    }


if __name__ == "__main__":
    print(json.dumps(probe(), indent=2, sort_keys=True))
