#!/usr/bin/env python3
"""Write the demo's recorded development data.

Inputs: Gamma's public development cases (cases/dev at d774d545b) and the
frozen simulator's outputs on those cases (development runs, audited by 6C).
Nothing here comes from a holdout case or from seat 6B.
    python3 make_data.py GAMMA_PROJECT_DIR RECORDED_OUT_DIR OUT_JS
"""
import json, math, sys
from pathlib import Path

project, recorded, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])

def q(values, p):
    values = sorted(values)
    return values[max(0, math.ceil(p * len(values)) - 1)]

def r(x, digits=4):
    return round(float(x), digits)

def ring(count, radius, phase=-90.0, cx=0.5, cy=0.5):
    return [[r(cx + radius * math.cos(math.radians(phase + 360.0 * k / count))), r(cy + radius * math.sin(math.radians(phase + 360.0 * k / count)))] for k in range(count)]

LAYOUT = {
    "dev-k33-noise": [[0.2, 0.24], [0.5, 0.24], [0.8, 0.24], [0.2, 0.76], [0.5, 0.76], [0.8, 0.76]],
    "dev-petersen-noise": ring(5, 0.42) + ring(5, 0.19),
    "dev-cube4-noise": [[r(0.5 + sum((1 if i >> b & 1 else -1) * v[0] for b, v in enumerate(((0.2, 0), (0, 0.2), (0.1, 0.075), (-0.075, 0.1))))),
                         r(0.5 + sum((1 if i >> b & 1 else -1) * v[1] for b, v in enumerate(((0.2, 0), (0, 0.2), (0.1, 0.075), (-0.075, 0.1)))))] for i in range(16)],
}
NAMES = {"dev-k33-noise": "K3,3", "dev-petersen-noise": "Petersen", "dev-cube4-noise": "4-cube"}

cases = []
for case_id in ("dev-k33-noise", "dev-petersen-noise", "dev-cube4-noise"):
    case = json.loads((project / "cases" / "dev" / f"{case_id}.json").read_text())
    res = json.loads((recorded / f"{case_id}.json").read_text())
    pert, tol = res["perturbed"], res["perturbed"]["tolerance"]
    def block(b):
        return {"medianBits": r(q(b["bits_lost"], 0.5)), "p95Bits": r(q(b["bits_lost"], 0.95)), "medianTv": r(q(b["tv"], 0.5)), "p95Tv": r(q(b["tv"], 0.95)),
                "modeShare": r(sum(b["mode_in_ground_states"]) / len(b["mode_in_ground_states"]))}
    cases.append({
        "id": case_id, "name": NAMES[case_id], "n": case["n"], "edges": case["edges"], "fields": case["fields"], "layout": LAYOUT[case_id],
        "recorded": {
            "ground": res["ground_states"], "gap": r(res["gap"], 6), "blankBitsLost": r(res["blank_bits_lost"], 6),
            "draws": case["perturbation"]["draws"], "assumedSigma": case["perturbation"]["energy_sigma_kcal"],
            "sweep": {"sigma": tol["sigma"], "medianBits": [r(x) for x in tol["median_bits_lost"]], "p95Bits": [r(x) for x in tol["p95_bits_lost"]],
                      "medianTv": [r(x) for x in tol["median_tv"]], "p95Tv": [r(x) for x in tol["p95_tv"]], "modeShare": [r(x) for x in tol["mode_share"]]},
            "tolerance": {"sampling": tol["sampling_tolerance"], "search": tol["search_tolerance"]},
            "dosing": {"uncalibrated": block(pert["uncalibrated"]), "calibrated": block(pert["calibrated"]),
                       "error005": block(pert["calibrated_with_error"]["0.05"]), "error01": block(pert["calibrated_with_error"]["0.1"])},
        },
    })

ledger = json.loads((project / "ledger" / "ledger.json").read_text())["binding_energy_knowledge"]
data = {
    "schema": "simulatte.chemicalInference.recorded/v1",
    "source": {"repository": "clocksmith/gamma", "commit": "d774d545bd07c04402342f534394b9c67770dc2a", "project": "projects/chemical_inference",
               "kind": "development cases; simulated; no holdout gate scored"},
    "thresholds": {"searchMedianBits": 1, "searchP95Bits": 3.3, "samplingMedianTv": 0.05, "samplingP95Tv": 0.10},
    "known": {"betweenSyntheses": r(ledger["between_syntheses_sigma_kcal"], 3), "measured": r(ledger["measured_sigma_kcal"], 3),
              "designed": [r(x, 3) for x in ledger["designed_from_sequence_sigma_kcal"]]},
    "cases": cases,
}
body = json.dumps(data, separators=(",", ":"))
out.write_text("// Recorded development results for the Chemical Inference page. Written by a generator; do not edit by hand.\n"
               "(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;root.ChemicalInferenceData=api;})"
               "(typeof globalThis!=='undefined'?globalThis:window,function(){return " + body + ";});\n")
print("wrote", out, len(body), "bytes")
