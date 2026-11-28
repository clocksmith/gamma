"""One-shot forced-first-call evaluation on frozen fresh development families.

Usage: fresh_capped_run.py --freeze PATH --freeze-sha256 HASH --model LOCAL_DIR
       --output RECEIPT --external-lease-id RESERVATION

The teacher corpus is built online once per family. Every alias arm pays the full
measured construction time. The two joint-row readouts each pay the full cost
of the same joint fit. Each arm rebuilds and pays for its own task prompts,
prefills, generations and verifications. No elapsed allowance transfers.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import torch
import transformers

from context_scarce import (
    _clean_generated_continuation,
    _greedy_complete_from_post_call,
    render_forced_call_switch_prompt,
)
from helpers import HELPER_SPECS
from run_experiment import (
    ExclusiveGpuLease,
    _collect_eos_token_ids,
    _device_synchronizer,
    verify_helper_token_roundtrip,
)
from switch_engine import (
    HelperAliasTokenizer,
    PairedSwitchAdapter,
    _tensor_sha256,
    adapt_arm_context_distill,
    build_context_distillation_corpus,
)
from switch_point import build_switch_point
from verifier import HELPER_TOKEN_SYMBOL, SingleBindRegistry, verify_candidate
from work_budget import ArmBudget, OutOfBudget, positive_nanoseconds


HERE = Path(__file__).resolve().parent
DESIGN = {
    "model_id": "Qwen/Qwen3-4B-Instruct-2507",
    "reserved_token_id": 151670,
    "family_budget_seconds": 240,
    "max_new_tokens": 320,
    "teacher_demo_tokens": 72,
    "setup_steps": 45,
    "verifier_timeout_seconds": 2.0,
    "seed": 20261127,
    "norm_cap_multiplier": 1.0,
}
RECIPE = dict(lr_out=0.012, lr_in=0.025, weight_decay=0.005, kl_weight=2.0,
              ce_weight=0.5, retain_kl_weight=0.3, sel_weight=0.5, temperature=1.0)
ARMS = ("score_only", "joint", "joint_output_only", "ordinary")
SOURCE_FILES = {
    "context_scarce.py", "dev_families.py", "fresh_capped_families.py",
    "fresh_capped_run.py", "fresh_capped_score.py", "helpers.py", "predictor.py",
    "run_experiment.py", "switch_engine.py", "switch_point.py", "verifier.py", "work_budget.py",
}
MODEL_FILES = {
    "config.json", "generation_config.json", "model.safetensors.index.json",
    "tokenizer.json", "tokenizer_config.json", "vocab.json",
}


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def object_sha256(value: Any) -> str:
    data = json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(data.encode()).hexdigest()


def validate_freeze(path: Path, expected_hash: str, model: Path) -> dict:
    if file_sha256(path) != expected_hash:
        raise ValueError("Freeze manifest SHA-256 mismatch")
    freeze = json.loads(path.read_text())
    for key, value in DESIGN.items():
        if freeze.get(key) != value:
            raise ValueError(f"Unrecognized frozen {key}: {freeze.get(key)!r}")
    for key, base, required in (
        ("source_sha256", HERE, SOURCE_FILES), ("model_sha256", model, MODEL_FILES),
    ):
        mapping = freeze[key]
        if not required.issubset(mapping):
            raise ValueError(f"Missing frozen files in {key}: {sorted(required - mapping.keys())}")
        for name, expected in mapping.items():
            relative = Path(name)
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError(f"Expected path relative to {base}: {name}")
            if file_sha256(base / relative) != expected:
                raise ValueError(f"Frozen file differs: {name}")
    weights = json.loads((model / "model.safetensors.index.json").read_text())["weight_map"]
    shards = set(weights.values())
    if not weights or not shards.issubset(freeze["model_sha256"]):
        raise ValueError("Model index references unfrozen weights")
    # Transformers prefers a single weights file to an index if both exist.
    if (model / "model.safetensors").exists():
        raise ValueError("Unexpected single-file model alongside frozen sharded weights")
    if len(freeze["families"]) != 3:
        raise ValueError("Exactly three frozen families are required")
    return freeze


def group_frozen_problems(freeze, problems, call_specs):
    indexed = {p["problem_id"]: p for p in problems}
    ids = [pid for ordered in freeze["families"].values() for pid in ordered]
    if len(ids) != len(set(ids)) or len(ids) != 9 or set(ids) != set(indexed) or len(problems) != 9:
        raise ValueError("Frozen problem identities do not match the fresh suite")
    if set(call_specs) != set(ids):
        raise ValueError("Forced-call fixtures differ from the fresh suite")
    grouped = {}
    for family, ordered in freeze["families"].items():
        rows = [indexed[pid] for pid in ordered]
        if (len(rows) != 3 or any(p["family"] != family for p in rows)
                or len({p["helper_name"] for p in rows}) != 1):
            raise ValueError(f"Expected three fixed problems using one helper in {family}")
        for p in rows:
            if not p["public_cases"] or not p["hidden_cases"] or len(p["failed_attempts"]) != 2:
                raise ValueError(f"Incomplete cases or switch prefix for {p['problem_id']}")
        grouped[family] = rows
    if len({rows[0]["helper_name"] for rows in grouped.values()}) != len(grouped):
        raise ValueError("Fresh families must have distinct helpers")
    return grouped


@dataclass
class Runtime:
    adapter: PairedSwitchAdapter
    tokenizer: HelperAliasTokenizer
    eos_ids: set[int]

    def encode(self, text):
        return list(self.tokenizer.encode(text, add_special_tokens=False))

    def decode(self, ids):
        return self.tokenizer.decode(ids, skip_special_tokens=True)


class FamilyArmBudget(ArmBudget):
    """Resume an arm's clock from actual, individually itemized shared work."""

    def __init__(self, cfg, sync, charges):
        total_ns = sum(charges.values())
        super().__init__(positive_nanoseconds(cfg["family_budget_seconds"]),
                         shared_setup_ns=total_ns, synchronize=sync)
        self.phase_ns = dict(charges)
        self.phase = "setup"

    def elapsed(self):
        return self.limit_ns + self.clock() - self.deadline

    def allow_generation_step(self):
        self.checkpoint()
        if self.deadline - self.clock() < positive_nanoseconds(DESIGN["verifier_timeout_seconds"]):
            raise OutOfBudget("generation")


def measure_phase(cfg, sync, charges, phase, action):
    """Measure one shared operation once; every consumer inherits its entire cost."""
    budget = FamilyArmBudget(cfg, sync, charges)
    try:
        budget.enter(phase)
        result = action(budget)
        budget.checkpoint()
    except OutOfBudget:
        result = None
    elapsed = budget.finish()
    if elapsed > budget.limit_ns:
        result = None
    return result, budget.phase_ns


def cap_reference(runtime, helper):
    signature = HELPER_SPECS[helper].signature
    special = set(runtime.tokenizer.tokenizer.all_special_ids)
    special.add(runtime.adapter.helper_token_id)
    ids = list(dict.fromkeys(i for i in runtime.encode(signature) if i not in special))
    if not ids:
        raise ValueError("Helper signature has no non-special tokens")
    with torch.no_grad():
        norms = runtime.adapter.embed.weight[ids].detach().double().norm(dim=1).tolist()
    base = statistics.median(norms)
    if not math.isfinite(base) or base <= 0:
        raise ValueError("Helper signature median norm must be finite and positive")
    return {"signature": signature, "signature_token_ids": ids, "signature_token_norms_l2": norms,
            "base_input_l2": base, "cap_l2": DESIGN["norm_cap_multiplier"] * base}


def fit_rows(runtime, cfg, helper, corpus, joint, budget):
    adapter = runtime.adapter
    reference = cap_reference(runtime, helper) if joint else {}
    state = adapt_arm_context_distill(
        adapter, arm_name="score_and_input_alias" if joint else "score_only_alias",
        distillation_corpus=corpus, setup_budget_steps=cfg["setup_steps"],
        max_delta_in_norm=reference.get("cap_l2"), checkpoint=budget.checkpoint,
        report_step=lambda n: progress(f"{helper} {'joint' if joint else 'score_only'} fit {n}/{cfg['setup_steps']}"),
        **RECIPE,
    )
    inv = state["invariance"]
    if not inv["backbone_and_other_rows_exact"] or not inv["arm_row_contract_ok"]:
        raise RuntimeError("Original model invariance or arm row contract failed")
    if state["actual_steps"] != cfg["setup_steps"]:
        raise RuntimeError("Incomplete fit returned from optimizer")
    if joint and state["projection_steps"] != cfg["setup_steps"]:
        raise RuntimeError("Input-row norm was not checked on every step")
    state.update(reference)
    return state


def empty_cell(problem):
    return {
        "family": problem["family"], "problem_id": problem["problem_id"],
        "output_row_sha256": None, "input_delta_l2": None, "pre_call_ids_sha256": None,
        "pre_call_logits_sha256": None, "post_call_logits_sha256": None, "prefix_ids_sha256": None,
        "forced_token_ids": None, "forced_call_args": None,
        "exposure_sha256": None, "exposure_tokens": None, "completed_at_ns": None,
        "generated_token_ids": [], "generated_tokens": 0, "generated_continuation": "",
        "candidate_source": None, "continuation_passed": False, "verifier_status": "budget_timeout",
        "passed_cases": 0, "total_cases": len(problem["public_cases"]) + len(problem["hidden_cases"]),
        "runtime_helper_calls": 0,
    }


@torch.no_grad()
def solve_cell(runtime, cfg, problem, fc, arm, exposure, budget, cell):
    alias = arm != "ordinary"
    helper = problem["helper_name"]
    operator = HELPER_TOKEN_SYMBOL if alias else helper
    adapter = runtime.adapter
    h0 = adapter.helper_token_id
    cell.update(output_row_sha256=_tensor_sha256(adapter.effective_output_row(h0)),
                input_delta_l2=float(adapter.delta_in.double().norm().item()),
                exposure_tokens=len(runtime.encode(exposure)), exposure_sha256=hashlib.sha256(exposure.encode()).hexdigest())
    budget.enter("prefill")
    # Build the pre-switch transcript exactly as in the earlier experiment. Only
    # public failed attempts enter the prompt. Test answers never enter logits.
    snap = build_switch_point(problem=problem, tokenizer_encode=runtime.encode, helper_token_id=h0,
                              remaining_attempt_cap=1, remaining_token_budget=cfg["max_new_tokens"],
                              setup_budget_steps=cfg["setup_steps"], seed=cfg["seed"],
                              before_verifier=lambda: budget.enter("prefill", positive_nanoseconds(cfg["verifier_timeout_seconds"])),
                              verifier_deadline_ns=budget.deadline)
    prefix = snap["prefix_token_ids"]
    prompt = render_forced_call_switch_prompt(
        helper, exposure_mode="compact_signature" if alias else "cheap_summary",
        arm_uses_alias=alias, exposure_text=exposure,
    )
    pre = runtime.encode(prompt + fc["pre_call_code"])
    forced = runtime.encode(operator) + runtime.encode(fc["forced_call_args"])
    if h0 in prefix + pre or forced.count(h0) != int(alias):
        raise RuntimeError("Reserved token appeared outside the prescribed forced call")
    if not pre or not forced or not fc["forced_call_args"].strip().startswith("("):
        raise RuntimeError("Invalid forced-call prefix/operands")
    cell.update(prefix_ids_sha256=object_sha256(prefix),
                pre_call_ids_sha256=object_sha256(prefix + pre), forced_token_ids=forced,
                forced_call_args=fc["forced_call_args"], prefix_tokens=len(prefix),
                pre_call_tokens=len(prefix) + len(pre))
    budget.checkpoint()
    prefill = adapter.prefill_prefix(prefix)
    budget.checkpoint()
    logits, cache = adapter.forward_from_cache(prefill.past_key_values, len(prefix), pre)
    cell["pre_call_logits_sha256"] = _tensor_sha256(logits[:, -1, :])
    del prefill, logits
    budget.checkpoint()
    after, cache = adapter.forward_from_cache(cache, len(prefix) + len(pre), forced)
    first_logits = after[:, -1, :].clone()
    cell["post_call_logits_sha256"] = _tensor_sha256(first_logits)
    del after
    budget.enter("generation", positive_nanoseconds(cfg["verifier_timeout_seconds"]))
    gen = cell["generated_token_ids"]
    try:
        _greedy_complete_from_post_call(
            adapter, post_call_cache=cache, post_call_pos=len(prefix) + len(pre) + len(forced),
            first_next_logits=first_logits, max_new_tokens=cfg["max_new_tokens"], eos_ids=runtime.eos_ids,
            decode_fn=runtime.decode, checkpoint=budget.allow_generation_step, generated=gen,
        )
    finally:
        cell["generated_tokens"] = len(gen)
        cell["generated_continuation"] = _clean_generated_continuation(runtime.decode(gen))
        cell["candidate_source"] = fc["pre_call_code"] + operator + fc["forced_call_args"] + cell["generated_continuation"]

    budget.enter("verification", positive_nanoseconds(cfg["verifier_timeout_seconds"]))
    binding = SingleBindRegistry().bind_once(helper, h0, HELPER_TOKEN_SYMBOL) if alias else None
    verdict = verify_candidate(
        cell["candidate_source"], problem["entry_point"], problem["public_cases"] + problem["hidden_cases"],
        helper_name=helper, arm_uses_alias=alias, binding=binding,
        timeout_seconds=cfg["verifier_timeout_seconds"], deadline_ns=budget.deadline,
    )
    budget.synchronize()
    completed = budget.elapsed()
    cell["verifier"] = verdict
    if completed > budget.limit_ns:
        raise OutOfBudget("verification")
    cell.update(completed_at_ns=completed, verifier_status=verdict["status"],
                passed_cases=verdict["passed_cases"], runtime_helper_calls=verdict["runtime_helper_calls"])
    cell["continuation_passed"] = bool(
        verdict["passed"] and verdict["status"] == "pass"
        and verdict["total_cases"] == cell["total_cases"] == cell["passed_cases"]
        and cell["runtime_helper_calls"] > 0 and cell["generated_continuation"].strip()
    )


def progress(message):
    print(message, file=sys.stderr, flush=True)


def evaluate_arm(runtime, cfg, family, arm, problems, forced, charges, state, corpus_report, summary):
    budget = FamilyArmBudget(cfg, _device_synchronizer(runtime.adapter.device), charges)
    cells = [empty_cell(p) for p in problems]
    adapter = runtime.adapter
    setup = {"actual_steps": 0, "projection_steps": 0, "projection_max_post_l2": 0.0,
             "input_delta_l2": None, "output_row_sha256": None}
    if arm != "ordinary":
        setup.update(corpus_report)
    try:
        budget.enter("setup")
        if arm == "ordinary":
            adapter.set_deltas(None, None)
            budget.enter("summary_construction")
            exposure = summary(problems[0]["helper_name"])
            setup.update(summary_text=exposure, exposure_tokens=len(runtime.encode(exposure)))
            budget.enter("setup")
        else:
            if state is None:
                raise OutOfBudget("fit")
            report = {k: v for k, v in state.items() if k not in ("delta_out", "delta_in")}
            setup.update(report)
            adapter.set_deltas(state["delta_out"], state["delta_in"] if arm == "joint" else None)
            exposure = HELPER_SPECS[problems[0]["helper_name"]].compact_signature_block("[OP]")
        setup["output_row_sha256"] = _tensor_sha256(adapter.effective_output_row(adapter.helper_token_id))
        setup["input_delta_l2"] = float(adapter.delta_in.double().norm().item())
        if arm == "joint" and not (0 < setup["input_delta_l2"] <= setup["cap_l2"]):
            raise RuntimeError("Installed joint input row differs from the capped fit")
        if arm != "joint" and setup["input_delta_l2"] != 0:
            raise RuntimeError("Unexpected input change in a control")
        budget.checkpoint()
        progress(f"{family} {arm} setup complete after {budget.elapsed() / 1e9:.2f}s")
        for problem, cell in zip(problems, cells):
            budget.enter("prefill")
            solve_cell(runtime, cfg, problem, forced[problem["problem_id"]], arm, exposure, budget, cell)
            progress(f"{family} {arm} {cell['problem_id']} {cell['verifier_status']} "
                     f"({cell['generated_tokens']} tokens, {cell['completed_at_ns'] / 1e9:.2f}s)")
    except OutOfBudget as exc:
        setup["budget_exhausted_in"] = str(exc)
        progress(f"{family} {arm} stopped at budget admission or deadline in {exc}")
    total = budget.finish()
    return dict(budget_ns=budget.limit_ns, elapsed_ns=total, phase_ns=budget.phase_ns,
                setup=setup, cells=cells)


def run_family(runtime, cfg, family, problems, forced, setup_ns, summary, checkpoint):
    sync = _device_synchronizer(runtime.adapter.device)
    helper = problems[0]["helper_name"]
    base_charges = {"resident_model_setup": setup_ns}
    progress(f"{family} generating helper-only teacher corpus")

    def build_teacher(budget):
        corpus = build_context_distillation_corpus(
            runtime.adapter, runtime.encode, runtime.decode, helper, eos_token_ids=runtime.eos_ids,
            max_demo_tokens=cfg["teacher_demo_tokens"], checkpoint=budget.checkpoint,
        )
        if len(corpus) != 7 or sum(row["mode"] == "compact_distill" for row in corpus) != 6:
            raise RuntimeError("Helper-only distillation corpus differs from the frozen 6+1 recipe")
        return corpus, {"corpus_rows": len(corpus), "corpus_sha256": object_sha256(corpus)}

    teacher, teacher_charges = measure_phase(cfg, sync, base_charges, "teacher_corpus", build_teacher)
    corpus_report = teacher[1] if teacher is not None else {"corpus_sha256": None}
    progress(f"{family} teacher corpus {'ready' if teacher is not None else 'timed out'} "
             f"after {teacher_charges.get('teacher_corpus', 0) / 1e9:.2f}s")

    record = {"family": family, "helper_name": helper, "arms": {}}
    states = {}
    for arm in ARMS:
        if arm in ("score_only", "joint"):
            state, charges = None, teacher_charges
            if teacher is not None:
                progress(f"{family} {arm} fit started")
                state, charges = measure_phase(
                    cfg, sync, teacher_charges, "fit",
                    lambda budget: fit_rows(runtime, cfg, helper, teacher[0], arm == "joint", budget),
                )
            states[arm] = state, charges
        elif arm == "joint_output_only":
            state, charges = states["joint"]
        else:
            state, charges = None, base_charges
        record["arms"][arm] = evaluate_arm(runtime, cfg, family, arm, problems, forced, charges,
                                            state, corpus_report, summary)
        checkpoint(record)
    a, b = states["score_only"][0], states["joint"][0]
    if a is not None and b is not None:
        keys = ["actual_steps", "forward_passes", "backward_passes", "tokens_processed", "loss_position_counts"]
        if any(a[k] != b[k] for k in keys):
            raise RuntimeError("Independent fits differ in step count, examples, or loss positions")
    record["pre_call_isolation"] = []
    for joint, copy in zip(record["arms"]["joint"]["cells"], record["arms"]["joint_output_only"]["cells"]):
        exact = all(joint[k] is not None and joint[k] == copy[k] for k in (
            "output_row_sha256", "pre_call_ids_sha256", "pre_call_logits_sha256", "forced_token_ids",
        ))
        record["pre_call_isolation"].append({"problem_id": joint["problem_id"], "exact": exact})
    checkpoint(record)
    return record


def atomic_json(path, contents):
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(contents, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", required=True, type=Path)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--external-lease-id", required=True)
    parser.add_argument("--gpu-lock-path")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("The specified output already exists")
    freeze = validate_freeze(args.freeze, args.freeze_sha256, args.model)
    from fresh_capped_families import FRESH_FORCED_CALL_SPECS, FRESH_PROBLEMS, construct_summary, fresh_helper_bindings
    groups = group_frozen_problems(freeze, FRESH_PROBLEMS, FRESH_FORCED_CALL_SPECS)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation also prevents concurrent invocations using the same receipt.
    checkpoints = args.output.with_name(args.output.name + ".checkpoints")
    checkpoints.mkdir()
    lease = ExclusiveGpuLease("cuda", require_exclusive=True, poll_interval_seconds=0.5,
                              external_lease_id=args.external_lease_id, lock_path=args.gpu_lock_path,
                              stage="fresh_capped_dev_forced_call")
    report = {
        "schema_version": "bits-fresh-capped-forced-call-dev-v1", "freeze_sha256": args.freeze_sha256,
        "model_id": freeze["model_id"], "model_sha256": freeze["model_sha256"], "device": "cuda",
        "dtype": "bfloat16", "torch_version": str(torch.__version__),
        "transformers_version": transformers.__version__, "hip_version": torch.version.hip,
        "design": DESIGN, "recipe": RECIPE, "families": [], "holdout_status": "SEALED",
        "rung4_status": "LOCKED_PENDING_RUNG3_WIN",
    }
    with fresh_helper_bindings(), lease:
        started = time.perf_counter_ns()
        override = os.environ.get("HSA_OVERRIDE_GFX_VERSION")
        runtime_mode = "rocm_gfx_override" if override else "normal_rocm"
        if not torch.version.hip:
            runtime_mode = "cuda"
        progress(f"[run-contract] run_name=fresh_capped_dev pairs_input_spec=helper_only_6_plus_1 "
                 f"resume_from=none resume_stage=none decode=greedy eval_dataset_paths={args.freeze} "
                 f"device=cuda schedule=fit_then_forced_continuation runtime_mode={runtime_mode} sweep_mode=live")
        devices = torch.cuda.device_count()
        available = torch.cuda.is_available()
        progress(f"torch.cuda.is_available()={available} torch.cuda.device_count()={devices} DEVICE=cuda")
        if not available or devices < 1:
            raise RuntimeError("CUDA/ROCm device unavailable")
        probe = torch.ones((8, 8), dtype=torch.bfloat16, device="cuda")
        if not bool(((probe @ probe) == 8).all().item()):
            raise RuntimeError("bf16 GPU matmul preflight failed")
        report["gpu_preflight"] = {"cuda_available": available, "device_count": devices, "bf16_matmul": True,
                                   "runtime_mode": runtime_mode, "gfx_override": override}
        del probe
        random.seed(freeze["seed"])
        torch.manual_seed(freeze["seed"])
        np.random.seed(freeze["seed"])
        base = transformers.AutoTokenizer.from_pretrained(args.model, local_files_only=True, trust_remote_code=False)
        model = transformers.AutoModelForCausalLM.from_pretrained(
            args.model, torch_dtype=torch.bfloat16, local_files_only=True, trust_remote_code=False,
            use_safetensors=True,
        ).to("cuda").eval()
        adapter = PairedSwitchAdapter(model, freeze["reserved_token_id"])
        try:
            tokenizer = HelperAliasTokenizer(base, helper_token_id=adapter.helper_token_id,
                                             vocab_size=min(adapter.vocab_size, adapter.lm_head.weight.shape[0]))
            report["helper_token_roundtrip"] = verify_helper_token_roundtrip(tokenizer)
            runtime = Runtime(adapter, tokenizer, _collect_eos_token_ids(tokenizer, model, exclude_id=adapter.helper_token_id))
            report["device_name"] = torch.cuda.get_device_name(adapter.device)
            _device_synchronizer(adapter.device)()
            setup_ns = time.perf_counter_ns() - started
            report["resident_model_setup_ns"] = setup_ns
            for idx, (family, problems) in enumerate(groups.items()):
                path = checkpoints / f"family-{idx + 1}.json"

                def checkpoint(record):
                    atomic_json(path, {"freeze_sha256": args.freeze_sha256, "family_receipt": record})

                record = run_family(runtime, freeze, family, problems, FRESH_FORCED_CALL_SPECS,
                                    setup_ns, construct_summary, checkpoint)
                report["families"].append(record)
        finally:
            adapter.close()
    report["gpu_lease"] = lease.report
    atomic_json(args.output, report)
    lease.raise_if_intruded()


if __name__ == "__main__":
    main()
