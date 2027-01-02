"""Unit tests for Gamma's G4b and cross-lane hybrid contract validator."""

from __future__ import annotations

import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from tools.check_hybrid_contracts import (
    CANONICAL_G4B_ARMS,
    G4B_CONTRACT_PATH,
    HYBRID_CONTRACT_PATH,
    check_live_contracts,
    validate_g4b_contract,
    validate_g4b_manifest,
    validate_hybrid_contract,
    validate_hybrid_receipt,
)


def _sha256_bytes(data: bytes) -> str:
    return f"sha256:{hashlib.sha256(data).hexdigest()}"


class HybridContractsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.g4b = json.loads(G4B_CONTRACT_PATH.read_text(encoding="utf-8"))
        self.hybrid = json.loads(HYBRID_CONTRACT_PATH.read_text(encoding="utf-8"))

    def test_live_contracts_pass(self) -> None:
        self.assertEqual(check_live_contracts(), [])

    def test_rejects_wrong_router_gate_shape(self) -> None:
        bad = copy.deepcopy(self.g4b)
        bad["verified_architecture"]["shapes"]["mlp.gate.weight"] = [128, 1024]
        errs = validate_g4b_contract(bad)
        self.assertTrue(any("mlp.gate.weight" in e for e in errs))

    def test_rejects_hardcoded_t1_goal_count(self) -> None:
        bad = copy.deepcopy(self.g4b)
        bad["current_prerequisites_status"]["t1_goals_met"] = "0/8"
        errs = validate_g4b_contract(bad)
        self.assertTrue(any("t1_goals_met" in e for e in errs))

    def test_regression_rejects_nonexistent_t1_registry_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            (ws / "ouroboros" / "deco" / "mesh" / "registry" / "goals").mkdir(parents=True)
            bad = copy.deepcopy(self.g4b)
            bad["current_prerequisites_status"]["t1_goals_source"]["registry_paths"] = [
                "ouroboros/deco/mesh/registry/goals/does_not_exist.json"
            ]
            errs = validate_g4b_contract(bad, workspace_root=ws, require_registry_files=True)
            self.assertTrue(any("nonexistent T1 registry path" in e for e in errs))

    def test_rejects_missing_generic_model_arm_or_ambiguous_trigger(self) -> None:
        bad = copy.deepcopy(self.g4b)
        bad["seven_way_qualification_ledger"].pop()
        errs = validate_g4b_contract(bad)
        self.assertTrue(any("7 arms" in e for e in errs))

        bad2 = copy.deepcopy(self.g4b)
        bad2["seven_way_qualification_ledger"][0]["disqualification_trigger"] = "Fails if nearly the same."
        errs2 = validate_g4b_contract(bad2)
        self.assertTrue(any("nearly the same" in e for e in errs2))

    def test_rejects_mean_fallback_formula_or_missing_p95(self) -> None:
        bad = copy.deepcopy(self.hybrid)
        bad["binding_ledgers"]["tail_latency"]["formula"] = "T_pre + T_inference + T_post + p_fallback * T_fallback"
        bad["binding_ledgers"]["tail_latency"]["quantiles"] = ["p50", "p99"]
        errs = validate_hybrid_contract(bad)
        self.assertTrue(any("fallback-weighted mean" in e for e in errs))
        self.assertTrue(any("quantiles" in e for e in errs))

    def test_regression_g4b_manifest_rejects_fake_receipt_duplicate_arms_and_oob_thresholds(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rec_path = root / "projects" / "self_transform" / "g4a_receipt.json"
            rec_path.parent.mkdir(parents=True)
            rec_path.write_text(
                json.dumps(
                    {
                        "status": "qualified",
                        "commit_sha": "64fc10614afc65d55376c24ba895bcfa9ad8cfc2",
                        "base_checkpoint_digest": "sha256:" + "a" * 64,
                        "sealed_eval_hash": "sha256:" + "b" * 64,
                        "beats_prompting": True,
                        "beats_retrieval": True,
                        "exact_undo": True,
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )

            valid_manifest = {
                "g4a_qualified_receipt": "projects/self_transform/g4a_receipt.json",
                "thresholds": {
                    "min_program_marginal_gain_pp": 3.0,
                    "max_residual_only_retention_fraction": 0.5,
                    "max_fit_flop_ratio_vs_g4a": 2.0,
                    "min_net_byte_saving_fraction": 0.25,
                    "max_accuracy_drop_vs_g4a_at_32_64_128": 2,
                    "max_switch_to_first_token_ms": 2000.0,
                },
                "arms": list(CANONICAL_G4B_ARMS),
                "ablations": ["program_only", "residual_only"],
            }
            self.assertEqual(validate_g4b_manifest(valid_manifest, self.g4b, root=root), [])

            # Exploit payload: fake G4a receipt, 7 identical arms, all thresholds = 99
            exploit_manifest = {
                "g4a_qualified_receipt": "projects/self_transform/nonexistent_fake.json",
                "thresholds": {k: 99 for k in self.g4b["required_preregistered_thresholds"]},
                "arms": ["larger_unspecialized_generic_model"] * 7,
                "ablations": ["program_only", "residual_only"],
            }
            errs = validate_g4b_manifest(exploit_manifest, self.g4b, root=root)
            self.assertTrue(any("does not exist" in e for e in errs))
            self.assertTrue(any("7 distinct arms" in e for e in errs))
            self.assertTrue(any("max_accuracy_drop_vs_g4a_at_32_64_128" in e for e in errs))
            self.assertTrue(any("max_residual_only_retention_fraction" in e for e in errs))
            self.assertTrue(any("min_net_byte_saving_fraction" in e for e in errs))

    def test_regression_hybrid_receipt_rejects_bad_hashes_negative_counts_and_invented_latencies(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_dir = root / "runs" / "demo"
            run_dir.mkdir(parents=True)

            outputs_bytes = b'{"id": 1, "out": "hola"}\n{"id": 2, "out": "mundo"}\n'
            outputs_path = run_dir / "outputs.jsonl"
            outputs_path.write_bytes(outputs_bytes)

            # Complete per-request totals: 10.0, 20.0, 30.0, 40.0, 100.0 (fallback triggered on req 5)
            lat_rows = [
                {"t_pre_ms": 1.0, "t_inference_ms": 8.0, "t_post_ms": 1.0, "i_fallback": 0, "t_fallback_ms": 50.0},
                {"t_pre_ms": 2.0, "t_inference_ms": 16.0, "t_post_ms": 2.0, "i_fallback": 0, "t_fallback_ms": 50.0},
                {"t_pre_ms": 3.0, "t_inference_ms": 24.0, "t_post_ms": 3.0, "i_fallback": 0, "t_fallback_ms": 50.0},
                {"t_pre_ms": 4.0, "t_inference_ms": 32.0, "t_post_ms": 4.0, "i_fallback": 0, "t_fallback_ms": 50.0},
                {"t_pre_ms": 5.0, "t_inference_ms": 40.0, "t_post_ms": 5.0, "i_fallback": 1, "t_fallback_ms": 50.0},
            ]
            lat_bytes = ("\n".join(json.dumps(r) for r in lat_rows) + "\n").encode("utf-8")
            lat_path = run_dir / "latencies.jsonl"
            lat_path.write_bytes(lat_bytes)

            # Linear-interpolated quantiles over [10, 20, 30, 40, 100]:
            # p50: idx 2.0 -> 30.0; p95: idx 3.8 -> 40 + 0.8*60 = 88.0; p99: idx 3.96 -> 40 + 0.96*60 = 97.6
            valid_receipt = {
                "commit_sha": "64fc10614afc65d55376c24ba895bcfa9ad8cfc2",
                "base_checkpoint_digest": "sha256:" + "1" * 64,
                "dataset_split_hash": "sha256:" + "2" * 64,
                "seed": 11,
                "verifier_call_count": 256,
                "raw_heldout_outputs_path": "runs/demo/outputs.jsonl",
                "raw_heldout_outputs_sha256": _sha256_bytes(outputs_bytes),
                "latency_measurements_path": "runs/demo/latencies.jsonl",
                "latency_measurements_sha256": _sha256_bytes(lat_bytes),
                "b_sys_bytes": {
                    "weights": 1000,
                    "program": 200,
                    "tables": 300,
                    "delta_runtime": 50,
                    "total": 1550,
                },
                "latency_ms_quantiles": {
                    "p50": 30.0,
                    "p95": 88.0,
                    "p99": 97.6,
                    "count": 5,
                    "computed_from": "complete_requests",
                },
            }
            self.assertEqual(validate_hybrid_receipt(valid_receipt, self.hybrid, root=root), [])

            # Exploit payload: invalid hashes, negative verifier count, nonexistent outputs, invented latencies
            exploit_receipt = copy.deepcopy(valid_receipt)
            exploit_receipt["commit_sha"] = "not-a-sha"
            exploit_receipt["base_checkpoint_digest"] = "md5:bad"
            exploit_receipt["verifier_call_count"] = -5
            exploit_receipt["raw_heldout_outputs_path"] = "runs/demo/missing.jsonl"
            exploit_receipt["latency_ms_quantiles"]["p99"] = 41.2
            errs = validate_hybrid_receipt(exploit_receipt, self.hybrid, root=root)
            self.assertTrue(any("commit_sha" in e for e in errs))
            self.assertTrue(any("base_checkpoint_digest" in e for e in errs))
            self.assertTrue(any("verifier_call_count" in e for e in errs))
            self.assertTrue(any("raw_heldout_outputs_path does not exist" in e for e in errs))
            self.assertTrue(any("disagrees with recomputed" in e for e in errs))


if __name__ == "__main__":
    unittest.main()
