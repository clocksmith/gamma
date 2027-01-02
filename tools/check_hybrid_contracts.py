#!/usr/bin/env python3
"""Fail-closed validator for Gamma's G4b and cross-lane hybrid contracts, manifests, and receipts."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
G4B_CONTRACT_PATH = ROOT / "projects" / "self_transform" / "g4b_program_residual_contract.v1.json"
HYBRID_CONTRACT_PATH = ROOT / "projects" / "distillation" / "cross_lane_hybrid_contract.v1.json"

FORBIDDEN_AMBIGUOUS_PHRASES = (
    "nearly the same",
    "disproportionate",
    "trivial byte savings",
)

REQUIRED_QUANTILES = ("p50", "p95", "p99")
EXPECTED_INKLING_GATE_SHAPE = [128, 2304]


def _load_canonical_json(path: Path) -> tuple[dict[str, Any], list[str]]:
    errors: list[str] = []
    if not path.is_file():
        return {}, [f"missing file: {path}"]
    raw = path.read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return {}, [f"invalid JSON in {path}: {exc}"]
    if not isinstance(data, dict):
        return {}, [f"expected top-level JSON object in {path}"]
    canonical = json.dumps(data, indent=2) + "\n"
    if raw != canonical:
        errors.append(f"non-canonical JSON formatting in {path}")
    return data, errors


def validate_g4b_contract(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if data.get("schema") != "gamma.self_transform.g4b_program_residual_contract/v1":
        errors.append("g4b contract schema mismatch")

    shapes = data.get("verified_architecture", {}).get("shapes", {})
    if shapes.get("mlp.gate.weight") != EXPECTED_INKLING_GATE_SHAPE:
        errors.append(
            f"mlp.gate.weight must be {EXPECTED_INKLING_GATE_SHAPE}, got {shapes.get('mlp.gate.weight')}"
        )

    prereq = data.get("current_prerequisites_status", {})
    if "t1_goals_met" in prereq:
        errors.append("t1_goals_met must not be hardcoded; use dynamic t1_goals_source")
    t1_src = prereq.get("t1_goals_source", {})
    if t1_src.get("mode") != "dynamic_registry_lookup" or not t1_src.get("registry_paths"):
        errors.append("t1_goals_source must specify dynamic_registry_lookup with registry_paths")

    thresholds = data.get("required_preregistered_thresholds")
    if not isinstance(thresholds, list) or len(thresholds) < 4:
        errors.append("required_preregistered_thresholds must list >= 4 frozen threshold keys")

    ledger = data.get("seven_way_qualification_ledger")
    if not isinstance(ledger, list) or len(ledger) != 7:
        errors.append(f"seven_way_qualification_ledger must have 7 arms, got {len(ledger) if isinstance(ledger, list) else type(ledger).__name__}")
    else:
        names = " ".join(str(arm.get("name", "")) for arm in ledger).lower()
        if "larger unspecialized generic model" not in names:
            errors.append("seven_way_qualification_ledger must include Larger Unspecialized Generic Model (AGENTS.md Rule 4)")
        for arm in ledger:
            trig = str(arm.get("disqualification_trigger", "")).lower()
            for phrase in FORBIDDEN_AMBIGUOUS_PHRASES:
                if phrase in trig:
                    errors.append(f"ambiguous trigger phrase {phrase!r} in arm {arm.get('arm')}")

    ablations = " ".join(str(a) for a in data.get("mandatory_ablations", [])).lower()
    if "program only" not in ablations or "residual only" not in ablations:
        errors.append("mandatory_ablations must include both Program Only and Residual Only")

    return errors


def validate_hybrid_contract(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if data.get("schema") != "gamma.distillation.cross_lane_hybrid_contract/v1":
        errors.append("cross-lane hybrid contract schema mismatch")

    ledgers = data.get("binding_ledgers", {})
    tail = ledgers.get("tail_latency", {})
    if "formula" in tail and "p_fallback * T_fallback" in str(tail.get("formula", "")):
        errors.append("tail_latency must not use fallback-weighted mean formula as quantile definition")
    per_req = str(tail.get("per_request_formula", ""))
    if "I_fallback" not in per_req:
        errors.append("tail_latency.per_request_formula must use per-request indicator I_fallback")
    quantiles = tail.get("quantiles")
    if quantiles != list(REQUIRED_QUANTILES):
        errors.append(f"tail_latency.quantiles must be {list(REQUIRED_QUANTILES)}, got {quantiles}")

    req_fields = ledgers.get("repository_receipt_prerequisite", {}).get("required_receipt_fields", [])
    for field in ("commit_sha", "base_checkpoint_digest", "dataset_split_hash", "seed", "verifier_call_count", "b_sys_bytes", "latency_ms_quantiles"):
        if field not in req_fields:
            errors.append(f"repository_receipt_prerequisite missing required field {field!r}")

    lanes = data.get("lanes", {})
    for lane in ("translation_en_es", "embeddinggemma_subsets", "wgsl_synthesis", "rl_policy_study"):
        if lane not in lanes:
            errors.append(f"missing required lane {lane!r}")

    emb_kill = str(lanes.get("embeddinggemma_subsets", {}).get("mandatory_baseline_and_kill_criterion", ""))
    if "p50/p95/p99" not in emb_kill:
        errors.append("embeddinggemma_subsets kill criterion must align with p50/p95/p99")

    return errors


def validate_g4b_manifest(manifest: dict[str, Any], contract: dict[str, Any]) -> list[str]:
    """Fail-closed check for a candidate G4b experiment manifest before execution."""
    errors: list[str] = []
    if not manifest.get("g4a_qualified_receipt"):
        errors.append("G4b manifest blocked: missing g4a_qualified_receipt")

    thresholds = manifest.get("thresholds", {})
    if not isinstance(thresholds, dict):
        errors.append("G4b manifest thresholds must be an object")
    else:
        for key in contract.get("required_preregistered_thresholds", []):
            val = thresholds.get(key)
            if not isinstance(val, (int, float)) or isinstance(val, bool):
                errors.append(f"G4b manifest missing numeric pre-registered threshold: {key}")

    arms = manifest.get("arms", [])
    if not isinstance(arms, list) or len(arms) < 7:
        errors.append("G4b manifest must declare all 7 qualification ledger arms")
    else:
        arm_text = " ".join(str(a).lower() for a in arms)
        if "generic" not in arm_text and "qwen" not in arm_text:
            errors.append("G4b manifest missing larger unspecialized generic model arm")

    ablations = manifest.get("ablations", [])
    ab_text = " ".join(str(a).lower() for a in ablations) if isinstance(ablations, list) else ""
    if "program_only" not in ab_text or "residual_only" not in ab_text:
        errors.append("G4b manifest must include program_only and residual_only ablations")

    return errors


def validate_hybrid_receipt(receipt: dict[str, Any], contract: dict[str, Any]) -> list[str]:
    """Fail-closed check for an execution receipt emitted by any cross-lane hybrid study."""
    errors: list[str] = []
    req_fields = (
        contract.get("binding_ledgers", {})
        .get("repository_receipt_prerequisite", {})
        .get("required_receipt_fields", [])
    )
    for field in req_fields:
        if field not in receipt or receipt[field] is None or receipt[field] == "":
            errors.append(f"receipt missing required field: {field}")

    q = receipt.get("latency_ms_quantiles")
    if not isinstance(q, dict):
        errors.append("receipt latency_ms_quantiles must be an object with p50, p95, p99")
    else:
        for k in REQUIRED_QUANTILES:
            v = q.get(k)
            if not isinstance(v, (int, float)) or isinstance(v, bool) or v < 0:
                errors.append(f"receipt latency_ms_quantiles.{k} must be a non-negative number")
        if all(isinstance(q.get(k), (int, float)) and not isinstance(q.get(k), bool) for k in REQUIRED_QUANTILES):
            if not (q["p50"] <= q["p95"] <= q["p99"]):
                errors.append("receipt latency quantiles must satisfy p50 <= p95 <= p99")
        if q.get("computed_from") != "complete_requests":
            errors.append("receipt latency_ms_quantiles.computed_from must be 'complete_requests'")

    b = receipt.get("b_sys_bytes")
    if not isinstance(b, dict):
        errors.append("receipt b_sys_bytes must break down weights, program, tables, delta_runtime, total")
    else:
        parts = ("weights", "program", "tables", "delta_runtime")
        if all(isinstance(b.get(k), int) and not isinstance(b.get(k), bool) and b.get(k) >= 0 for k in parts):
            expected_total = sum(b[k] for k in parts)
            if b.get("total") != expected_total:
                errors.append(f"receipt b_sys_bytes.total ({b.get('total')}) != sum of parts ({expected_total})")
        else:
            errors.append("receipt b_sys_bytes parts (weights, program, tables, delta_runtime) must be non-negative ints")

    return errors


def check_live_contracts(root: Path = ROOT) -> list[str]:
    g4b_path = root / "projects" / "self_transform" / "g4b_program_residual_contract.v1.json"
    hyb_path = root / "projects" / "distillation" / "cross_lane_hybrid_contract.v1.json"

    g4b_data, errors = _load_canonical_json(g4b_path)
    hyb_data, h_errors = _load_canonical_json(hyb_path)
    errors.extend(h_errors)
    if g4b_data:
        errors.extend(validate_g4b_contract(g4b_data))
    if hyb_data:
        errors.extend(validate_hybrid_contract(hyb_data))
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate Gamma G4b and cross-lane hybrid contracts.")
    parser.add_argument("--check-g4b-manifest", type=Path, help="Validate a candidate G4b manifest JSON file.")
    parser.add_argument("--check-receipt", type=Path, help="Validate an execution receipt JSON file.")
    args = parser.parse_args(argv)

    errors = check_live_contracts()
    if args.check_g4b_manifest:
        g4b_data, _ = _load_canonical_json(G4B_CONTRACT_PATH)
        manifest = json.loads(args.check_g4b_manifest.read_text(encoding="utf-8"))
        errors.extend(validate_g4b_manifest(manifest, g4b_data))
    if args.check_receipt:
        hyb_data, _ = _load_canonical_json(HYBRID_CONTRACT_PATH)
        receipt = json.loads(args.check_receipt.read_text(encoding="utf-8"))
        errors.extend(validate_hybrid_receipt(receipt, hyb_data))

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print("OK: G4b and cross-lane hybrid contracts validated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
