"""Unit tests for Gamma's G4b and cross-lane hybrid contract validator."""

from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from tools.check_hybrid_contracts import (
    G4B_CONTRACT_PATH,
    HYBRID_CONTRACT_PATH,
    check_live_contracts,
    validate_g4b_contract,
    validate_g4b_manifest,
    validate_hybrid_contract,
    validate_hybrid_receipt,
)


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

    def test_g4b_manifest_validation_pass_and_fail_closed(self) -> None:
        valid_manifest = {
            "g4a_qualified_receipt": "projects/self_transform/example/g4a_receipt.json",
            "thresholds": {
                "min_program_marginal_gain_pp": 3.0,
                "max_residual_only_retention_fraction": 0.5,
                "max_fit_flop_ratio_vs_g4a": 2.0,
                "min_net_byte_saving_fraction": 0.25,
                "max_accuracy_drop_vs_g4a_at_32_64_128": 2,
                "max_switch_to_first_token_ms": 2000.0,
            },
            "arms": [
                "program_residual",
                "stored_lora_g4a",
                "byte_matched_control",
                "episodic_retrieval",
                "strong_prompting",
                "base_weights",
                "larger_generic_qwen_35b",
            ],
            "ablations": ["program_only", "residual_only"],
        }
        self.assertEqual(validate_g4b_manifest(valid_manifest, self.g4b), [])

        missing_g4a = copy.deepcopy(valid_manifest)
        missing_g4a["g4a_qualified_receipt"] = ""
        self.assertTrue(any("g4a_qualified_receipt" in e for e in validate_g4b_manifest(missing_g4a, self.g4b)))

        missing_thresh = copy.deepcopy(valid_manifest)
        del missing_thresh["thresholds"]["min_net_byte_saving_fraction"]
        self.assertTrue(any("min_net_byte_saving_fraction" in e for e in validate_g4b_manifest(missing_thresh, self.g4b)))

    def test_hybrid_receipt_validation_pass_and_fail_closed(self) -> None:
        valid_receipt = {
            "commit_sha": "9587123a03336b03ef0144cd2cb68c824857ba18",
            "base_checkpoint_digest": "sha256:abc123",
            "dataset_split_hash": "sha256:def456",
            "seed": 11,
            "verifier_call_count": 256,
            "raw_heldout_outputs_path": "runs/demo/outputs.jsonl",
            "b_sys_bytes": {
                "weights": 1000,
                "program": 200,
                "tables": 300,
                "delta_runtime": 50,
                "total": 1550,
            },
            "latency_ms_quantiles": {
                "p50": 12.4,
                "p95": 28.0,
                "p99": 41.2,
                "computed_from": "complete_requests",
            },
        }
        self.assertEqual(validate_hybrid_receipt(valid_receipt, self.hybrid), [])

        bad_receipt = copy.deepcopy(valid_receipt)
        bad_receipt["b_sys_bytes"]["total"] = 999
        bad_receipt["latency_ms_quantiles"]["p99"] = 10.0
        bad_receipt["latency_ms_quantiles"]["computed_from"] = "mean_formula"
        errs = validate_hybrid_receipt(bad_receipt, self.hybrid)
        self.assertTrue(any("b_sys_bytes.total" in e for e in errs))
        self.assertTrue(any("p50 <= p95 <= p99" in e for e in errs))
        self.assertTrue(any("complete_requests" in e for e in errs))


if __name__ == "__main__":
    unittest.main()
