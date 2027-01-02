#!/usr/bin/env python3
"""Fail-closed validator for Gamma's G4b and cross-lane hybrid contracts, manifests, and receipts."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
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

CANONICAL_G4B_ARMS = (
    "program_residual_g4b",
    "stored_lora_g4a",
    "byte_rank_matched_control",
    "episodic_retrieval_g3",
    "strong_prompting_thinking",
    "unchanged_base_weights",
    "larger_unspecialized_generic_model",
)

HEX_COMMIT_RE = re.compile(r"^[0-9a-f]{7,40}$")
SHA256_DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")


def _is_finite_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(float(val))


def _is_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def _resolve_safe_relative(base: Path, rel: Any, label: str) -> tuple[Path | None, list[str]]:
    if not isinstance(rel, str) or not rel.strip():
        return None, [f"{label} must be a non-empty relative path string"]
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts:
        return None, [f"{label} must stay relative without '..': {rel!r}"]
    base_resolved = base.resolve()
    full = (base_resolved / p).resolve()
    try:
        full.relative_to(base_resolved)
    except ValueError:
        return None, [f"{label} escapes base directory: {rel!r}"]
    return full, []


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return f"sha256:{h.hexdigest()}"


def _linear_quantile(sorted_vals: list[float], pct: float) -> float:
    n = len(sorted_vals)
    if n == 1:
        return sorted_vals[0]
    pos = (pct / 100.0) * (n - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    frac = pos - lo
    return sorted_vals[lo] + frac * (sorted_vals[hi] - sorted_vals[lo])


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


def _validate_threshold_value(key: str, val: Any, spec: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    expected_type = spec.get("type")
    if expected_type == "integer":
        if not _is_int(val):
            return [f"threshold {key} must be an integer, got {val!r}"]
    else:
        if not _is_finite_number(val):
            return [f"threshold {key} must be a finite number, got {val!r}"]

    fval = float(val)
    if "gt" in spec and not (fval > float(spec["gt"])):
        errors.append(f"threshold {key} ({val}) must be > {spec['gt']}")
    if "gte" in spec and not (fval >= float(spec["gte"])):
        errors.append(f"threshold {key} ({val}) must be >= {spec['gte']}")
    if "lt" in spec and not (fval < float(spec["lt"])):
        errors.append(f"threshold {key} ({val}) must be < {spec['lt']}")
    if "lte" in spec and not (fval <= float(spec["lte"])):
        errors.append(f"threshold {key} ({val}) must be <= {spec['lte']}")
    return errors


def validate_g4b_contract(
    data: dict[str, Any],
    workspace_root: Path | None = None,
    require_registry_files: bool = False,
) -> list[str]:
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
    reg_paths = t1_src.get("registry_paths")
    if t1_src.get("mode") != "dynamic_registry_lookup" or not isinstance(reg_paths, list) or not reg_paths:
        errors.append("t1_goals_source must specify dynamic_registry_lookup with non-empty registry_paths")
    else:
        if len(set(reg_paths)) != len(reg_paths):
            errors.append("t1_goals_source.registry_paths contains duplicate paths")
        ws = workspace_root if workspace_root is not None else ROOT.parent
        check_files = require_registry_files or (ws / "ouroboros").is_dir()
        for rel in reg_paths:
            full, path_errs = _resolve_safe_relative(ws, rel, "t1_goals_source.registry_paths")
            errors.extend(path_errs)
            if full is None or not check_files:
                continue
            if not full.is_file():
                errors.append(f"nonexistent T1 registry path: {rel}")
                continue
            try:
                reg = json.loads(full.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                errors.append(f"invalid JSON in T1 registry {rel}: {exc}")
                continue
            if not isinstance(reg, dict) or reg.get("schema") != "deco.goals/v1":
                errors.append(f"T1 registry {rel} must have schema 'deco.goals/v1'")
            if reg.get("triangle") != "T1":
                errors.append(f"T1 registry {rel} has triangle={reg.get('triangle')!r}, expected 'T1'")
            if not isinstance(reg.get("goals"), list) or not reg["goals"]:
                errors.append(f"T1 registry {rel} must contain a non-empty goals list")

    thresholds = data.get("required_preregistered_thresholds")
    bounds = data.get("threshold_bounds")
    if not isinstance(thresholds, list) or len(thresholds) < 4:
        errors.append("required_preregistered_thresholds must list >= 4 frozen threshold keys")
    if not isinstance(bounds, dict):
        errors.append("threshold_bounds must map every required threshold to numeric bounds")
    elif isinstance(thresholds, list):
        for key in thresholds:
            if key not in bounds or not isinstance(bounds[key], dict):
                errors.append(f"threshold_bounds missing spec for {key!r}")
        drop_spec = bounds.get("max_accuracy_drop_vs_g4a_at_32_64_128", {})
        if drop_spec.get("type") != "integer" or drop_spec.get("lte") != 2:
            errors.append("max_accuracy_drop_vs_g4a_at_32_64_128 must enforce integer lte 2 (Dec 23 rule)")

    arm_ids = data.get("canonical_arm_ids")
    if arm_ids != list(CANONICAL_G4B_ARMS):
        errors.append(f"canonical_arm_ids must equal {list(CANONICAL_G4B_ARMS)}")

    ledger = data.get("seven_way_qualification_ledger")
    if not isinstance(ledger, list) or len(ledger) != 7:
        errors.append(
            f"seven_way_qualification_ledger must have 7 arms, got {len(ledger) if isinstance(ledger, list) else type(ledger).__name__}"
        )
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
    if tail.get("quantiles") != list(REQUIRED_QUANTILES):
        errors.append(f"tail_latency.quantiles must be {list(REQUIRED_QUANTILES)}, got {tail.get('quantiles')}")
    if tail.get("quantile_definition") != "linear_interpolation_sorted_complete_requests":
        errors.append("tail_latency.quantile_definition must be 'linear_interpolation_sorted_complete_requests'")

    req_fields = ledgers.get("repository_receipt_prerequisite", {}).get("required_receipt_fields", [])
    for field in (
        "commit_sha",
        "base_checkpoint_digest",
        "dataset_split_hash",
        "seed",
        "verifier_call_count",
        "raw_heldout_outputs_path",
        "raw_heldout_outputs_sha256",
        "latency_measurements_path",
        "latency_measurements_sha256",
        "b_sys_bytes",
        "latency_ms_quantiles",
    ):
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


def validate_g4b_manifest(
    manifest: dict[str, Any],
    contract: dict[str, Any],
    root: Path = ROOT,
) -> list[str]:
    """Fail-closed check for a candidate G4b experiment manifest before execution."""
    errors: list[str] = []

    receipt_rel = manifest.get("g4a_qualified_receipt")
    receipt_path, path_errs = _resolve_safe_relative(root, receipt_rel, "g4a_qualified_receipt")
    errors.extend(path_errs)
    if receipt_path is not None:
        if not receipt_path.is_file():
            errors.append(f"G4b manifest blocked: g4a_qualified_receipt does not exist: {receipt_rel}")
        else:
            try:
                g4a_rec = json.loads(receipt_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                errors.append(f"g4a_qualified_receipt is invalid JSON: {exc}")
                g4a_rec = None
            if isinstance(g4a_rec, dict):
                if g4a_rec.get("status") != "qualified":
                    errors.append("g4a_qualified_receipt must have status == 'qualified'")
                if not HEX_COMMIT_RE.match(str(g4a_rec.get("commit_sha", ""))):
                    errors.append("g4a_qualified_receipt missing valid hex commit_sha")
                if not SHA256_DIGEST_RE.match(str(g4a_rec.get("base_checkpoint_digest", ""))):
                    errors.append("g4a_qualified_receipt missing valid sha256 base_checkpoint_digest")
                if not SHA256_DIGEST_RE.match(str(g4a_rec.get("sealed_eval_hash", ""))):
                    errors.append("g4a_qualified_receipt missing valid sha256 sealed_eval_hash")
                for flag in ("beats_prompting", "beats_retrieval", "exact_undo"):
                    if g4a_rec.get(flag) is not True:
                        errors.append(f"g4a_qualified_receipt must verify {flag} == true")
            elif g4a_rec is not None:
                errors.append("g4a_qualified_receipt must be a JSON object")

    thresholds = manifest.get("thresholds", {})
    bounds = contract.get("threshold_bounds", {})
    if not isinstance(thresholds, dict):
        errors.append("G4b manifest thresholds must be an object")
    else:
        for key in contract.get("required_preregistered_thresholds", []):
            if key not in thresholds:
                errors.append(f"G4b manifest missing numeric pre-registered threshold: {key}")
                continue
            spec = bounds.get(key, {"type": "number"})
            errors.extend(_validate_threshold_value(key, thresholds[key], spec))

    arms = manifest.get("arms", [])
    canonical = set(contract.get("canonical_arm_ids", CANONICAL_G4B_ARMS))
    if not isinstance(arms, list) or not all(isinstance(a, str) for a in arms):
        errors.append("G4b manifest arms must be a list of strings")
    else:
        if len(arms) != 7 or len(set(arms)) != 7:
            errors.append(f"G4b manifest must declare exactly 7 distinct arms, got {len(arms)} ({len(set(arms))} distinct)")
        unknown = sorted(set(arms) - canonical)
        missing = sorted(canonical - set(arms))
        if unknown:
            errors.append(f"G4b manifest contains unrecognized arm IDs: {unknown}")
        if missing:
            errors.append(f"G4b manifest missing canonical arm IDs: {missing}")

    ablations = manifest.get("ablations", [])
    if not isinstance(ablations, list) or not all(isinstance(a, str) for a in ablations):
        errors.append("G4b manifest ablations must be a list of strings")
    else:
        if len(set(ablations)) != len(ablations):
            errors.append("G4b manifest ablations contain duplicates")
        if "program_only" not in ablations or "residual_only" not in ablations:
            errors.append("G4b manifest must include both 'program_only' and 'residual_only' ablations")

    return errors


def _load_and_compute_latencies(path: Path) -> tuple[list[float], list[str]]:
    errors: list[str] = []
    totals: list[float] = []
    lines = path.read_text(encoding="utf-8").splitlines()
    for lineno, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"latency_measurements line {lineno}: invalid JSON ({exc})")
            continue
        if not isinstance(row, dict):
            errors.append(f"latency_measurements line {lineno}: expected JSON object")
            continue
        i_fb = row.get("i_fallback")
        if not _is_int(i_fb) or i_fb not in (0, 1):
            errors.append(f"latency_measurements line {lineno}: i_fallback must be 0 or 1")
            continue
        fields = ("t_pre_ms", "t_inference_ms", "t_post_ms", "t_fallback_ms")
        if not all(_is_finite_number(row.get(k)) and float(row[k]) >= 0.0 for k in fields):
            errors.append(f"latency_measurements line {lineno}: all timing fields must be finite numbers >= 0")
            continue
        t_req = (
            float(row["t_pre_ms"])
            + float(row["t_inference_ms"])
            + float(row["t_post_ms"])
            + i_fb * float(row["t_fallback_ms"])
        )
        totals.append(t_req)
    if not totals:
        errors.append("latency_measurements must contain at least one complete request record")
    return totals, errors


def validate_hybrid_receipt(
    receipt: dict[str, Any],
    contract: dict[str, Any],
    root: Path = ROOT,
) -> list[str]:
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

    if not HEX_COMMIT_RE.match(str(receipt.get("commit_sha", ""))):
        errors.append("receipt commit_sha must be a 7-40 char lowercase hex git SHA")
    if not SHA256_DIGEST_RE.match(str(receipt.get("base_checkpoint_digest", ""))):
        errors.append("receipt base_checkpoint_digest must match sha256:<64-hex>")
    if not SHA256_DIGEST_RE.match(str(receipt.get("dataset_split_hash", ""))):
        errors.append("receipt dataset_split_hash must match sha256:<64-hex>")

    seed = receipt.get("seed")
    if not _is_int(seed) or seed < 0:
        errors.append("receipt seed must be a non-negative integer")

    vcount = receipt.get("verifier_call_count")
    if not _is_int(vcount) or vcount < 0:
        errors.append("receipt verifier_call_count must be a non-negative integer")

    # Verify raw held-out outputs file exists and matches sha256 digest
    out_rel = receipt.get("raw_heldout_outputs_path")
    out_sha = str(receipt.get("raw_heldout_outputs_sha256", ""))
    if not SHA256_DIGEST_RE.match(out_sha):
        errors.append("receipt raw_heldout_outputs_sha256 must match sha256:<64-hex>")
    out_path, out_errs = _resolve_safe_relative(root, out_rel, "raw_heldout_outputs_path")
    errors.extend(out_errs)
    if out_path is not None:
        if not out_path.is_file():
            errors.append(f"receipt raw_heldout_outputs_path does not exist: {out_rel}")
        elif SHA256_DIGEST_RE.match(out_sha):
            actual_out_sha = _file_sha256(out_path)
            if actual_out_sha != out_sha:
                errors.append(
                    f"receipt raw_heldout_outputs_sha256 mismatch: expected {out_sha}, actual {actual_out_sha}"
                )

    # Verify raw per-request latency measurements file, digest, and recomputed quantiles
    lat_rel = receipt.get("latency_measurements_path")
    lat_sha = str(receipt.get("latency_measurements_sha256", ""))
    if not SHA256_DIGEST_RE.match(lat_sha):
        errors.append("receipt latency_measurements_sha256 must match sha256:<64-hex>")
    lat_path, lat_errs = _resolve_safe_relative(root, lat_rel, "latency_measurements_path")
    errors.extend(lat_errs)

    recomputed: dict[str, float] | None = None
    sample_count = 0
    if lat_path is not None:
        if not lat_path.is_file():
            errors.append(f"receipt latency_measurements_path does not exist: {lat_rel}")
        else:
            if SHA256_DIGEST_RE.match(lat_sha):
                actual_lat_sha = _file_sha256(lat_path)
                if actual_lat_sha != lat_sha:
                    errors.append(
                        f"receipt latency_measurements_sha256 mismatch: expected {lat_sha}, actual {actual_lat_sha}"
                    )
            totals, parse_errs = _load_and_compute_latencies(lat_path)
            errors.extend(parse_errs)
            if totals and not parse_errs:
                totals.sort()
                sample_count = len(totals)
                recomputed = {
                    "p50": _linear_quantile(totals, 50.0),
                    "p95": _linear_quantile(totals, 95.0),
                    "p99": _linear_quantile(totals, 99.0),
                }

    q = receipt.get("latency_ms_quantiles")
    if not isinstance(q, dict):
        errors.append("receipt latency_ms_quantiles must be an object with p50, p95, p99")
    else:
        for k in REQUIRED_QUANTILES:
            v = q.get(k)
            if not _is_finite_number(v) or float(v) < 0.0:
                errors.append(f"receipt latency_ms_quantiles.{k} must be a non-negative finite number")
        if all(_is_finite_number(q.get(k)) for k in REQUIRED_QUANTILES):
            if not (float(q["p50"]) <= float(q["p95"]) <= float(q["p99"])):
                errors.append("receipt latency quantiles must satisfy p50 <= p95 <= p99")
        if q.get("computed_from") != "complete_requests":
            errors.append("receipt latency_ms_quantiles.computed_from must be 'complete_requests'")
        if recomputed is not None:
            if q.get("count") != sample_count:
                errors.append(
                    f"receipt latency_ms_quantiles.count ({q.get('count')}) != measured request count ({sample_count})"
                )
            for k in REQUIRED_QUANTILES:
                if _is_finite_number(q.get(k)):
                    diff = abs(float(q[k]) - recomputed[k])
                    if diff > 1e-3:
                        errors.append(
                            f"receipt latency_ms_quantiles.{k} ({q[k]}) disagrees with recomputed {recomputed[k]:.6f}"
                        )

    b = receipt.get("b_sys_bytes")
    if not isinstance(b, dict):
        errors.append("receipt b_sys_bytes must break down weights, program, tables, delta_runtime, total")
    else:
        parts = ("weights", "program", "tables", "delta_runtime")
        if all(_is_int(b.get(k)) and b[k] >= 0 for k in parts):
            expected_total = sum(b[k] for k in parts)
            if b.get("total") != expected_total:
                errors.append(f"receipt b_sys_bytes.total ({b.get('total')}) != sum of parts ({expected_total})")
        else:
            errors.append("receipt b_sys_bytes parts (weights, program, tables, delta_runtime) must be non-negative ints")

    return errors


def check_live_contracts(
    root: Path = ROOT,
    workspace_root: Path | None = None,
    require_registry_files: bool = False,
) -> list[str]:
    g4b_path = root / "projects" / "self_transform" / "g4b_program_residual_contract.v1.json"
    hyb_path = root / "projects" / "distillation" / "cross_lane_hybrid_contract.v1.json"

    g4b_data, errors = _load_canonical_json(g4b_path)
    hyb_data, h_errors = _load_canonical_json(hyb_path)
    errors.extend(h_errors)
    ws = workspace_root if workspace_root is not None else root.parent
    if g4b_data:
        errors.extend(validate_g4b_contract(g4b_data, workspace_root=ws, require_registry_files=require_registry_files))
    if hyb_data:
        errors.extend(validate_hybrid_contract(hyb_data))
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate Gamma G4b and cross-lane hybrid contracts.")
    parser.add_argument("--root", type=Path, default=ROOT, help="Gamma repo root for resolving relative artifact paths.")
    parser.add_argument("--workspace-root", type=Path, default=None, help="Parent workspace root containing sibling ouroboros/.")
    parser.add_argument("--require-registry", action="store_true", help="Fail if sibling T1 registry files are absent.")
    parser.add_argument("--check-g4b-manifest", type=Path, help="Validate a candidate G4b manifest JSON file.")
    parser.add_argument("--check-receipt", type=Path, help="Validate an execution receipt JSON file.")
    args = parser.parse_args(argv)

    errors = check_live_contracts(
        root=args.root,
        workspace_root=args.workspace_root,
        require_registry_files=args.require_registry,
    )
    if args.check_g4b_manifest:
        g4b_data, _ = _load_canonical_json(args.root / "projects" / "self_transform" / "g4b_program_residual_contract.v1.json")
        manifest = json.loads(args.check_g4b_manifest.read_text(encoding="utf-8"))
        errors.extend(validate_g4b_manifest(manifest, g4b_data, root=args.root))
    if args.check_receipt:
        hyb_data, _ = _load_canonical_json(args.root / "projects" / "distillation" / "cross_lane_hybrid_contract.v1.json")
        receipt = json.loads(args.check_receipt.read_text(encoding="utf-8"))
        errors.extend(validate_hybrid_receipt(receipt, hyb_data, root=args.root))

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print("OK: G4b and cross-lane hybrid contracts validated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
