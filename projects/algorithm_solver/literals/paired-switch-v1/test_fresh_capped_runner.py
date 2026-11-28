"""Mechanical CPU checks for the fresh, forced-call development runner."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import torch

from fresh_capped_families import FRESH_FORCED_CALL_SPECS, FRESH_PROBLEMS, construct_summary, fresh_helper_bindings
from fresh_capped_run import (
    ARMS, DESIGN, HERE, MODEL_FILES, SOURCE_FILES, FamilyArmBudget, Runtime, cap_reference,
    evaluate_arm, file_sha256, run_family, validate_freeze,
)
from fresh_capped_score import inspect_receipt, replay_pass
from switch_engine import ByteLevelTestTokenizer, HelperAliasTokenizer, PairedSwitchAdapter, build_synthetic_transformer
from work_budget import OutOfBudget


def tiny_runtime():
    model = build_synthetic_transformer(hidden_size=16, num_hidden_layers=1, num_attention_heads=2)
    base = ByteLevelTestTokenizer()
    base.all_special_ids = [base.bos_token_id, base.eos_token_id, base.pad_token_id]
    adapter = PairedSwitchAdapter(model, base.helper_token_id)
    tok = HelperAliasTokenizer(base, helper_token_id=base.helper_token_id)
    return Runtime(adapter, tok, {base.eos_token_id})


class FreshRunnerTests(unittest.TestCase):
    def setUp(self):
        scope = fresh_helper_bindings()
        scope.__enter__()
        self.addCleanup(scope.__exit__, None, None, None)

    def test_freeze_matches_files_and_rejects_changed_shard(self):
        with tempfile.TemporaryDirectory() as tmp:
            model = Path(tmp)
            for name in MODEL_FILES:
                (model / name).write_text("{}")
            shard = model / "model-00001-of-00001.safetensors"
            shard.write_bytes(b"synthetic")
            (model / "model.safetensors.index.json").write_text(json.dumps({"weight_map": {"w": shard.name}}))
            manifest = {**DESIGN, "families": {"one": [], "two": [], "three": []},
                        "source_sha256": {n: file_sha256(HERE / n) for n in SOURCE_FILES},
                        "model_sha256": {p.name: file_sha256(p) for p in model.iterdir()}}
            path = model / "freeze.json"
            path.write_text(json.dumps(manifest))
            digest = file_sha256(path)
            self.assertEqual(validate_freeze(path, digest, model), manifest)
            shard.write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "Frozen file differs"):
                validate_freeze(path, digest, model)

    def test_shared_cost_can_exhaust_before_first_case(self):
        cfg = {**DESIGN, "family_budget_seconds": 1}
        budget = FamilyArmBudget(cfg, lambda: None, {"teacher_corpus": 1_000_000_001})
        with self.assertRaises(OutOfBudget):
            budget.enter("fit")
        runtime = tiny_runtime()
        self.addCleanup(runtime.adapter.close)
        problems = FRESH_PROBLEMS[:3]
        result = evaluate_arm(runtime, cfg, problems[0]["family"], "joint", problems, FRESH_FORCED_CALL_SPECS,
                              {"teacher_corpus": 1_000_000_001}, None, {}, construct_summary)
        self.assertEqual(len(result["cells"]), 3)
        self.assertTrue(all(c["verifier_status"] == "budget_timeout" for c in result["cells"]))
        self.assertGreater(result["elapsed_ns"], result["budget_ns"])

    def test_reference_norm_deduplicates_and_uses_even_median(self):
        runtime = tiny_runtime()
        self.addCleanup(runtime.adapter.close)
        with patch.object(runtime, "encode", return_value=[259, 10, 10, 257, 11]), torch.no_grad():
            weight = runtime.adapter.embed.weight
            weight[10].zero_()
            weight[11].zero_()
            weight[10, 0], weight[11, 0] = 2.0, 6.0
            ref = cap_reference(runtime, FRESH_PROBLEMS[0]["helper_name"])
        self.assertEqual(ref["signature_token_ids"], [10, 11])
        self.assertEqual(ref["cap_l2"], 4.0)

    def test_tiny_model_end_to_end_through_independent_scorer(self):
        # A synthetic CPU model and a fake GPU lease exercise the record and
        # scorer interfaces. No production receipt is written or qualified.
        torch.set_num_threads(1)
        runtime = tiny_runtime()
        self.addCleanup(runtime.adapter.close)
        groups = {}
        for p in FRESH_PROBLEMS:
            groups.setdefault(p["family"], []).append(p)
        cfg = {**DESIGN, "setup_steps": 1, "max_new_tokens": 2, "teacher_demo_tokens": 1,
               "reserved_token_id": runtime.adapter.helper_token_id, "model_id": "synthetic-cpu",
               "model_sha256": {"synthetic": "mechanical QA"},
               "families": {k: [p["problem_id"] for p in v] for k, v in groups.items()}}
        records = []
        with contextlib.redirect_stderr(io.StringIO()):
            for family, cases in groups.items():
                records.append(run_family(runtime, cfg, family, cases, FRESH_FORCED_CALL_SPECS,
                                          10_000, construct_summary, lambda record: None))
        for record in records:
            arms = record["arms"]
            self.assertEqual(set(arms), set(ARMS))
            self.assertTrue(all(row["exact"] for row in record["pre_call_isolation"]))
            self.assertEqual(arms["joint"]["phase_ns"]["fit"], arms["joint_output_only"]["phase_ns"]["fit"])
            for result in arms.values():
                self.assertEqual(sum(result["phase_ns"].values()), result["elapsed_ns"])
                self.assertTrue(all(c["candidate_source"] for c in result["cells"]))
        receipt = {"freeze_sha256": "unit-test", "families": records, "design": cfg,
                   "model_id": cfg["model_id"], "model_sha256": cfg["model_sha256"], "resident_model_setup_ns": 10_000,
                   "gpu_lease": {"lease_held_for_full_run": True, "exclusive_maintained_throughout_run": True,
                                 "mid_run_intrusions": [], "watchdog_polls": 1}}
        result = inspect_receipt(receipt, cfg, "unit-test", FRESH_PROBLEMS, FRESH_FORCED_CALL_SPECS, construct_summary, replay_pass)
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["overall"]["n"], 9)
