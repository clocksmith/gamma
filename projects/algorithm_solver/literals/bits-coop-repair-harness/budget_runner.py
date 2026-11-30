#!/usr/bin/env python3
"""Budget-enforced, leak-checked, label-independent evaluator for cooperative repair.

Enforces every experimental requirement in code rather than prose:
  1. Channel pinned per arm (`ChannelSpec`); wire cost derived strictly from `len(wire_bytes) * 8`.
  2. Noncanonical packets rejected and counted as FAIL in the full denominator.
  3. Matched arm horizon (`ArmBudget`) charging setup + sender + receiver + retries + verification
     against a hard wall-time, verifier-call, and total wire-bit cap; remaining items count as
     `BUDGET_EXHAUSTED` (FAIL in denominator).
  4. Rendered prompt isolation verified on every case + explicit `reset_session()` per case +
     label-independent dispatch order (`dispatch_seed`).
  5. Dual shuffle controls: unconditional within-context permutation AND separately labeled
     changed-payload stress test (zero dropped collisions; explicit coverage + whole-panel rate).
  6. Per-family and per-seed reporting (refuses decisive CI from <= 6 family clusters),
     single-primary-arity lock OR Holm-Bonferroni correction across multiple arities,
     accuracy-vs-measured-wire-bits reporting, and Rung 2 realized-utility gating checks.
"""
from __future__ import annotations

import inspect
import math
import time
from dataclasses import dataclass
from typing import Any, Callable, Sequence

from channels import ChannelSpec, NonCanonicalPacketError, format_wire_cap_label, validate_wire_packet
from prompt_isolation import (
    AllowedTools,
    ReceiverAgent,
    SenderAgent,
    assert_rendered_receiver_prompt_isolated,
    assert_rendered_sender_prompt_isolated,
    build_label_independent_dispatch_order,
    render_receiver_prompt,
    render_sender_prompt,
)
from shuffle_controls import (
    changed_payload_stress_test,
    summarize_shuffle_outcomes,
    unconditional_within_context_permutation,
)


@dataclass(frozen=True)
class ArmBudget:
    """Hard matched budget horizon enforced identically across compared arms."""
    max_total_wall_s: float = 60.0
    max_verifier_calls: int = 10_000
    max_total_wire_bits: int = 1_000_000
    max_retries_per_case: int = 0
    setup_seconds_charged: float = 0.0


@dataclass(frozen=True)
class ArmSpec:
    name: str
    channel: ChannelSpec
    sender: SenderAgent
    receiver: ReceiverAgent
    tools: AllowedTools
    budget: ArmBudget
    is_positive_control_non_deployable: bool = False
    arity_label: str = "fixed_baseline"
    notes: str = ""


def _verify_fn_accepts_deadline(verify_fn: Callable[..., dict[str, Any]]) -> bool:
    try:
        sig = inspect.signature(verify_fn)
    except (TypeError, ValueError):
        return False
    for p in sig.parameters.values():
        if p.name == "deadline_s" or p.kind == inspect.Parameter.VAR_KEYWORD:
            return True
    return False


def _verify_choice(
    task: Any,
    chosen_output: str | None,
    verify_fn: Callable[..., dict[str, Any]],
    *,
    deadline_s: float,
    accepts_deadline: bool,
) -> dict[str, Any]:
    if chosen_output is None:
        return {"passed": False, "reason": "receiver_none", "verify_ms": 0.0}
    cands = getattr(task, "candidates", ())
    if cands:
        cand_map = {c.patch_id: c.code for c in cands}
        if chosen_output not in cand_map:
            return {"passed": False, "reason": f"unknown_patch_id:{chosen_output}", "verify_ms": 0.0}
        code_to_verify = cand_map[chosen_output]
    else:
        # Option B open-ended synthesis mode: receiver outputs executable Python code directly
        code_to_verify = chosen_output
    if accepts_deadline:
        return verify_fn(task, code_to_verify, deadline_s=deadline_s)
    return verify_fn(task, code_to_verify)


def evaluate_arm_enforced(
    tasks: Sequence[Any],
    arm: ArmSpec,
    *,
    verify_fn: Callable[..., dict[str, Any]],
    dispatch_seed: int = 20261129,
    shuffle_mode: str = "none",  # "none" | "unconditional" | "changed_payload_stress"
    shuffle_seed: int = 20261129,
    clock_fn: Callable[[], float] | None = None,
) -> dict[str, Any]:
    """Run one arm under strict prompt isolation, session reset, byte-cost, and deadline enforcement.

    Deadline invariant:
      - Passes remaining wall budget (`deadline_s = max_total_wall_s - charged_wall_s`) to `verify_fn`
        whenever `verify_fn` accepts `deadline_s` or `**kwargs`.
      - Re-checks `charged_wall_s > max_total_wall_s` AFTER sender, AFTER receiver, and AFTER
        verification. Any completion finishing past the arm's wall horizon is REJECTED as
        `passed = False` (`BUDGET_EXHAUSTED_WALL_LATE_*`) in the full denominator.
    """
    if shuffle_mode not in ("none", "unconditional", "changed_payload_stress"):
        raise ValueError(f"Unknown shuffle_mode: {shuffle_mode}")

    def _now() -> float:
        return clock_fn() if clock_fn is not None else time.perf_counter()

    accepts_deadline = _verify_fn_accepts_deadline(verify_fn)
    n = len(tasks)
    dispatch_order = build_label_independent_dispatch_order(n, dispatch_seed)

    # Budget ledger (setup is charged UP FRONT against the arm's hard wall horizon!)
    charged_wall_s = max(0.0, float(arm.budget.setup_seconds_charged))
    used_verifier_calls = 0
    used_wire_bits = 0
    budget_exhausted_cases = 0
    late_completion_rejections = 0
    noncanonical_rejections = 0
    total_sender_s = 0.0
    total_receiver_s = 0.0
    total_retry_s = 0.0
    total_verify_s = 0.0

    # Phase 1: Sender executes in label-independent randomized dispatch order
    raw_packets_by_idx: list[bytes | None] = [None] * n
    packet_err_by_idx: list[str | None] = [None] * n
    wire_accounting_by_idx: list[dict[str, int] | None] = [None] * n
    sender_s_by_idx: list[float] = [0.0] * n
    retry_s_by_idx: list[float] = [0.0] * n
    exhausted_by_idx: list[bool] = [False] * n

    for idx in dispatch_order:
        task = tasks[idx]
        if charged_wall_s >= arm.budget.max_total_wall_s:
            exhausted_by_idx[idx] = True
            packet_err_by_idx[idx] = "BUDGET_EXHAUSTED_WALL"
            budget_exhausted_cases += 1
            continue

        rendered_sp = render_sender_prompt(task)
        assert_rendered_sender_prompt_isolated(task, rendered_sp)

        attempts = 1 + max(0, arm.budget.max_retries_per_case)
        accepted_pkt: bytes | None = None
        last_err: str | None = None
        last_acct: dict[str, int] | None = None

        for attempt in range(attempts):
            if charged_wall_s >= arm.budget.max_total_wall_s:
                exhausted_by_idx[idx] = True
                last_err = "BUDGET_EXHAUSTED_WALL"
                budget_exhausted_cases += 1
                break
            arm.sender.reset_session()
            t0 = _now()
            base_wall = charged_wall_s
            tx_tools = arm.tools.with_remaining_wall_fn(
                lambda _t0=t0, _base=base_wall: max(0.0, arm.budget.max_total_wall_s - (_base + max(0.0, _now() - _t0)))
            )
            try:
                raw_pkt = arm.sender.send(rendered_sp, arm.channel, tx_tools)
                acct = validate_wire_packet(arm.channel, raw_pkt)
                dt = max(0.0, _now() - t0)
                charged_wall_s += dt
                if attempt == 0:
                    sender_s_by_idx[idx] += dt
                    total_sender_s += dt
                else:
                    retry_s_by_idx[idx] += dt
                    total_retry_s += dt
                if charged_wall_s > arm.budget.max_total_wall_s:
                    exhausted_by_idx[idx] = True
                    last_err = "BUDGET_EXHAUSTED_WALL_LATE_SENDER"
                    budget_exhausted_cases += 1
                    late_completion_rejections += 1
                    accepted_pkt = None
                    last_acct = None
                    break
                accepted_pkt = bytes(raw_pkt)
                last_acct = acct
                last_err = None
                break
            except NonCanonicalPacketError as exc:
                dt = max(0.0, _now() - t0)
                charged_wall_s += dt
                if attempt == 0:
                    sender_s_by_idx[idx] += dt
                    total_sender_s += dt
                else:
                    retry_s_by_idx[idx] += dt
                    total_retry_s += dt
                last_err = f"NONCANONICAL_PACKET:{exc}"
                if charged_wall_s > arm.budget.max_total_wall_s:
                    exhausted_by_idx[idx] = True
                    last_err = "BUDGET_EXHAUSTED_WALL_LATE_SENDER"
                    budget_exhausted_cases += 1
                    late_completion_rejections += 1
                    break
            except Exception as exc:
                dt = max(0.0, _now() - t0)
                charged_wall_s += dt
                if attempt == 0:
                    sender_s_by_idx[idx] += dt
                    total_sender_s += dt
                else:
                    retry_s_by_idx[idx] += dt
                    total_retry_s += dt
                last_err = f"SENDER_ERROR:{type(exc).__name__}:{exc}"
                if charged_wall_s > arm.budget.max_total_wall_s:
                    exhausted_by_idx[idx] = True
                    last_err = "BUDGET_EXHAUSTED_WALL_LATE_SENDER"
                    budget_exhausted_cases += 1
                    late_completion_rejections += 1
                    break

        if exhausted_by_idx[idx]:
            packet_err_by_idx[idx] = last_err
            continue
        if accepted_pkt is None or last_acct is None:
            if last_err and last_err.startswith("NONCANONICAL_PACKET:"):
                noncanonical_rejections += 1
            packet_err_by_idx[idx] = last_err or "SENDER_FAILED"
            continue

        # Enforce hard wire-bit budget strictly from measured serialized bytes!
        pkt_bits = last_acct["measured_wire_bits"]
        if used_wire_bits + pkt_bits > arm.budget.max_total_wire_bits:
            exhausted_by_idx[idx] = True
            packet_err_by_idx[idx] = "BUDGET_EXHAUSTED_WIRE_BITS"
            budget_exhausted_cases += 1
            continue

        used_wire_bits += pkt_bits
        raw_packets_by_idx[idx] = accepted_pkt
        wire_accounting_by_idx[idx] = last_acct

    # Optional shuffle control between sender and receiver (zero dropped items!)
    shuffle_audit: dict[str, Any] | None = None
    delivered_packets = list(raw_packets_by_idx)
    delivered_errors = list(packet_err_by_idx)
    delivered_acct = list(wire_accounting_by_idx)
    if shuffle_mode == "unconditional":
        shuf_pkts, src_map, shuffle_audit = unconditional_within_context_permutation(
            tasks, raw_packets_by_idx, shuffle_seed
        )
        delivered_packets = shuf_pkts
        delivered_errors = [packet_err_by_idx[s] for s in src_map]
        delivered_acct = [wire_accounting_by_idx[s] for s in src_map]
    elif shuffle_mode == "changed_payload_stress":
        shuf_pkts, src_map, shuffle_audit = changed_payload_stress_test(
            tasks, raw_packets_by_idx, shuffle_seed
        )
        delivered_packets = shuf_pkts
        delivered_errors = [packet_err_by_idx[s] for s in src_map]
        delivered_acct = [wire_accounting_by_idx[s] for s in src_map]

    # Phase 2: Receiver & verifier execute in a fresh label-independent dispatch order
    rx_dispatch_order = build_label_independent_dispatch_order(n, dispatch_seed + 17)
    rows_by_idx: list[dict[str, Any] | None] = [None] * n

    for idx in rx_dispatch_order:
        task = tasks[idx]
        pkt = delivered_packets[idx]
        perr = delivered_errors[idx]
        acct = delivered_acct[idx]

        if exhausted_by_idx[idx] or pkt is None or acct is None:
            rows_by_idx[idx] = {
                "task_id": task.task_id,
                "group_id": task.group_id,
                "family": task.family,
                "split": task.split,
                "mode": task.mode,
                "chosen_patch_id": None,
                "passed": False,
                "reason": perr or "PACKET_REJECTED",
                "measured_wire_bytes": 0 if acct is None else acct["measured_wire_bytes"],
                "measured_wire_bits": 0 if acct is None else acct["measured_wire_bits"],
                "payload_bits": 0 if acct is None else acct["payload_bits"],
                "framing_bits": 0 if acct is None else acct["framing_bits"],
                "padding_bits": 0 if acct is None else acct["padding_bits"],
                "sender_s": round(sender_s_by_idx[idx], 6),
                "retry_s": round(retry_s_by_idx[idx], 6),
                "receiver_s": 0.0,
                "verify_s": 0.0,
            }
            continue

        if charged_wall_s >= arm.budget.max_total_wall_s:
            budget_exhausted_cases += 1
            rows_by_idx[idx] = {
                "task_id": task.task_id,
                "group_id": task.group_id,
                "family": task.family,
                "split": task.split,
                "mode": task.mode,
                "chosen_patch_id": None,
                "passed": False,
                "reason": "BUDGET_EXHAUSTED_WALL",
                "measured_wire_bytes": acct["measured_wire_bytes"],
                "measured_wire_bits": acct["measured_wire_bits"],
                "payload_bits": acct["payload_bits"],
                "framing_bits": acct["framing_bits"],
                "padding_bits": acct["padding_bits"],
                "sender_s": round(sender_s_by_idx[idx], 6),
                "retry_s": round(retry_s_by_idx[idx], 6),
                "receiver_s": 0.0,
                "verify_s": 0.0,
            }
            continue

        rendered_rp = render_receiver_prompt(task, pkt, arm.channel)
        assert_rendered_receiver_prompt_isolated(task, rendered_rp)
        arm.receiver.reset_session()

        t1 = _now()
        base_wall_rx = charged_wall_s
        rx_tools = arm.tools.with_remaining_wall_fn(
            lambda _t1=t1, _base=base_wall_rx: max(0.0, arm.budget.max_total_wall_s - (_base + max(0.0, _now() - _t1)))
        )
        rec_err: str | None = None
        chosen_output: str | None = None
        try:
            chosen_output = arm.receiver.receive(rendered_rp, pkt, arm.channel, rx_tools)
        except Exception as exc:
            rec_err = f"RECEIVER_ERROR:{type(exc).__name__}:{exc}"
        r_s = max(0.0, _now() - t1)
        charged_wall_s += r_s
        total_receiver_s += r_s

        if charged_wall_s > arm.budget.max_total_wall_s:
            budget_exhausted_cases += 1
            late_completion_rejections += 1
            ver = {"passed": False, "reason": "BUDGET_EXHAUSTED_WALL_LATE_RECEIVER", "verify_ms": 0.0}
            v_s = 0.0
        elif rec_err is not None:
            ver = {"passed": False, "reason": rec_err, "verify_ms": 0.0}
            v_s = 0.0
        elif used_verifier_calls >= arm.budget.max_verifier_calls:
            budget_exhausted_cases += 1
            ver = {"passed": False, "reason": "BUDGET_EXHAUSTED_VERIFIER_CALLS", "verify_ms": 0.0}
            v_s = 0.0
        elif charged_wall_s >= arm.budget.max_total_wall_s:
            budget_exhausted_cases += 1
            ver = {"passed": False, "reason": "BUDGET_EXHAUSTED_WALL", "verify_ms": 0.0}
            v_s = 0.0
        else:
            remaining_wall_s = max(0.0, arm.budget.max_total_wall_s - charged_wall_s)
            used_verifier_calls += 1
            tv0 = _now()
            ver = _verify_choice(
                task,
                chosen_output,
                verify_fn,
                deadline_s=remaining_wall_s,
                accepts_deadline=accepts_deadline,
            )
            v_s = max(0.0, _now() - tv0)
            charged_wall_s += v_s
            total_verify_s += v_s
            # CRITICAL DEADLINE ENFORCEMENT: reject any verification completing past wall horizon!
            if charged_wall_s > arm.budget.max_total_wall_s:
                budget_exhausted_cases += 1
                late_completion_rejections += 1
                ver = {
                    "passed": False,
                    "reason": "BUDGET_EXHAUSTED_WALL_LATE_VERIFIER",
                    "verify_ms": round(v_s * 1000.0, 3),
                }

        cands = getattr(task, "candidates", ())
        rows_by_idx[idx] = {
            "task_id": task.task_id,
            "group_id": task.group_id,
            "family": task.family,
            "split": task.split,
            "mode": task.mode,
            "chosen_patch_id": chosen_output if cands else ("<synthesized_code>" if chosen_output else None),
            "passed": bool(ver["passed"]),
            "reason": ver["reason"],
            "measured_wire_bytes": acct["measured_wire_bytes"],
            "measured_wire_bits": acct["measured_wire_bits"],
            "payload_bits": acct["payload_bits"],
            "framing_bits": acct["framing_bits"],
            "padding_bits": acct["padding_bits"],
            "sender_s": round(sender_s_by_idx[idx], 6),
            "retry_s": round(retry_s_by_idx[idx], 6),
            "receiver_s": round(r_s, 6),
            "verify_s": round(v_s, 6),
        }

    rows = [r for r in rows_by_idx if r is not None]
    assert len(rows) == n

    def _agg(sub: list[dict[str, Any]]) -> dict[str, Any]:
        tot = len(sub)
        pas = sum(1 for r in sub if r["passed"])
        return {"passed": pas, "total": tot, "pass_rate": round(pas / max(1, tot), 4)}

    trace_rows = [r for r in rows if r["mode"] == "trace_disambiguated"]
    holdout_rows = [r for r in trace_rows if r["split"] == "family_holdout"]
    dev_rows = [r for r in trace_rows if r["split"] == "dev"]
    sanity_rows = [r for r in rows if r["mode"] == "b_unaided_sanity"]

    per_family_holdout: dict[str, dict[str, Any]] = {}
    for fam in sorted({r["family"] for r in holdout_rows}):
        per_family_holdout[fam] = _agg([r for r in holdout_rows if r["family"] == fam])

    per_family_dev: dict[str, dict[str, Any]] = {}
    for fam in sorted({r["family"] for r in dev_rows}):
        per_family_dev[fam] = _agg([r for r in dev_rows if r["family"] == fam])

    n_t = max(1, len(trace_rows))
    mean_wire_bits = round(sum(r["measured_wire_bits"] for r in trace_rows) / n_t, 3)

    shuffle_summary = None
    if shuffle_audit is not None:
        shuffle_summary = summarize_shuffle_outcomes(rows, shuffle_audit)

    return {
        "arm": arm.name,
        "arity_label": arm.arity_label,
        "pinned_channel": arm.channel.name,
        "is_positive_control_non_deployable": arm.is_positive_control_non_deployable,
        "allowed_tools": {
            "allow_candidate_exec": arm.tools.allow_candidate_exec,
            "allow_network": arm.tools.allow_network,
            "allow_filesystem": arm.tools.allow_filesystem,
        },
        "dispatch_seed": dispatch_seed,
        "dispatch_order_prefix": dispatch_order[:12],
        "shuffle_mode": shuffle_mode,
        "shuffle_summary": shuffle_summary,
        "primary_trace_disambiguated": {
            "all": _agg(trace_rows),
            "dev": _agg(dev_rows),
            "family_holdout": _agg(holdout_rows),
        },
        "per_family_dev": per_family_dev,
        "per_family_holdout": per_family_holdout,
        "singleton_b_unaided_sanity": _agg(sanity_rows),
        "wire_accounting_from_serialized_bytes": {
            "mean_measured_wire_bits": mean_wire_bits,
            "max_measured_wire_bits": max((r["measured_wire_bits"] for r in trace_rows), default=0),
            "channel_exact_wire_bits": arm.channel.exact_wire_bits,
            "channel_payload_bits": arm.channel.payload_bits,
            "channel_framing_bits": arm.channel.framing_bits,
            "channel_padding_bits": arm.channel.padding_bits,
            "total_measured_wire_bits_all_items": used_wire_bits,
        },
        "enforced_budget_accounting": {
            "horizon_max_total_wall_s": arm.budget.max_total_wall_s,
            "horizon_max_verifier_calls": arm.budget.max_verifier_calls,
            "horizon_max_total_wire_bits": arm.budget.max_total_wire_bits,
            "setup_s": round(arm.budget.setup_seconds_charged, 6),
            "sender_s": round(total_sender_s, 6),
            "retry_s": round(total_retry_s, 6),
            "receiver_s": round(total_receiver_s, 6),
            "verify_s": round(total_verify_s, 6),
            "total_charged_wall_s": round(charged_wall_s, 6),
            "verifier_calls_used": used_verifier_calls,
            "budget_exhausted_cases": budget_exhausted_cases,
            "late_completion_rejections": late_completion_rejections,
            "noncanonical_rejections": noncanonical_rejections,
        },
        "rows": rows,
    }


# ==============================================================================
# Statistical Discipline, Accuracy-vs-Wire-Bits, and Rung 2 Utility Gating
# ==============================================================================

def compare_arms_with_multiplicity_control(
    candidate_runs: Sequence[dict[str, Any]],
    strongest_fixed_baseline_run: dict[str, Any],
    *,
    primary_arity: str | None = None,
    alpha: float = 0.05,
    min_clusters_for_decisive_ci: int = 12,
) -> dict[str, Any]:
    """Compare candidate arms against the strongest non-oracle fixed baseline.

    Enforces:
      - Refuses to declare a decisive CI when family cluster count < `min_clusters_for_decisive_ci`
        (e.g., 6 holdout families is explicitly flagged INSUFFICIENT_CLUSTERS_FOR_DECISIVE_CI).
      - Requires either a single predeclared `primary_arity` OR Holm-Bonferroni correction across
        all compared arities when `len(candidate_runs) > 1`.
      - Reports accuracy vs measured wire bits and exact wording ("same 24-bit cap" vs equal bytes).
    """
    if strongest_fixed_baseline_run.get("is_positive_control_non_deployable"):
        raise ValueError("Reference baseline must be deployable, not a non-deployable positive control")

    ref_fams = strongest_fixed_baseline_run["per_family_holdout"]
    fams = sorted(ref_fams.keys())
    n_clusters = len(fams)
    ref_rate = strongest_fixed_baseline_run["primary_trace_disambiguated"]["family_holdout"]["pass_rate"]
    ref_wire = strongest_fixed_baseline_run["wire_accounting_from_serialized_bytes"]["mean_measured_wire_bits"]

    wire_by_arm = {strongest_fixed_baseline_run["arm"]: ref_wire}
    accuracy_vs_wire_table: list[dict[str, Any]] = [
        {
            "arm": strongest_fixed_baseline_run["arm"],
            "role": "strongest_fixed_baseline",
            "measured_wire_bits": ref_wire,
            "holdout_pass_rate": ref_rate,
            "holdout_passed": strongest_fixed_baseline_run["primary_trace_disambiguated"]["family_holdout"]["passed"],
            "holdout_total": strongest_fixed_baseline_run["primary_trace_disambiguated"]["family_holdout"]["total"],
        }
    ]

    raw_tests: list[dict[str, Any]] = []
    for run in candidate_runs:
        wire_bits = run["wire_accounting_from_serialized_bytes"]["mean_measured_wire_bits"]
        wire_by_arm[run["arm"]] = wire_bits
        cand_rate = run["primary_trace_disambiguated"]["family_holdout"]["pass_rate"]
        cand_fams = run["per_family_holdout"]
        fam_deltas = {f: round(cand_fams[f]["pass_rate"] - ref_fams[f]["pass_rate"], 4) for f in fams}

        # Exact paired sign-test p-value across family clusters (one-sided: cand > ref)
        pos = sum(1 for d in fam_deltas.values() if d > 0)
        neg = sum(1 for d in fam_deltas.values() if d < 0)
        non_tie = pos + neg
        if non_tie == 0:
            p_one_sided = 1.0
        else:
            p_one_sided = sum(math.comb(non_tie, k) for k in range(pos, non_tie + 1)) / (2 ** non_tie)

        accuracy_vs_wire_table.append(
            {
                "arm": run["arm"],
                "role": "candidate",
                "arity_label": run["arity_label"],
                "measured_wire_bits": wire_bits,
                "holdout_pass_rate": cand_rate,
                "holdout_passed": run["primary_trace_disambiguated"]["family_holdout"]["passed"],
                "holdout_total": run["primary_trace_disambiguated"]["family_holdout"]["total"],
                "delta_vs_ref": round(cand_rate - ref_rate, 4),
            }
        )
        raw_tests.append(
            {
                "arm": run["arm"],
                "arity_label": run["arity_label"],
                "point_delta": round(cand_rate - ref_rate, 4),
                "per_family_deltas": fam_deltas,
                "families_won": pos,
                "families_lost": neg,
                "exact_cluster_sign_p_raw": round(p_one_sided, 6),
            }
        )

    # Apply single-primary-arity lock OR Holm-Bonferroni correction across multiple arities
    m_tests = len(raw_tests)
    if primary_arity is not None:
        multiplicity_method = f"single_primary_arity_locked:{primary_arity}"
        for t in raw_tests:
            t["is_primary_arity"] = t["arity_label"] == primary_arity
            t["adjusted_p"] = t["exact_cluster_sign_p_raw"] if t["is_primary_arity"] else None
    elif m_tests > 1:
        multiplicity_method = "holm_bonferroni"
        order = sorted(range(m_tests), key=lambda i: raw_tests[i]["exact_cluster_sign_p_raw"])
        running_max = 0.0
        for rank_idx, orig_idx in enumerate(order):
            adj = min(1.0, raw_tests[orig_idx]["exact_cluster_sign_p_raw"] * (m_tests - rank_idx))
            running_max = max(running_max, adj)
            raw_tests[orig_idx]["is_primary_arity"] = True
            raw_tests[orig_idx]["adjusted_p"] = round(running_max, 6)
    else:
        multiplicity_method = "single_candidate_arm"
        for t in raw_tests:
            t["is_primary_arity"] = True
            t["adjusted_p"] = t["exact_cluster_sign_p_raw"]

    cluster_sufficiency = (
        "SUFFICIENT_CLUSTERS"
        if n_clusters >= min_clusters_for_decisive_ci
        else f"INSUFFICIENT_CLUSTERS_FOR_DECISIVE_CI ({n_clusters} < {min_clusters_for_decisive_ci}; report per-family & per-seed only)"
    )

    for t in raw_tests:
        if n_clusters < min_clusters_for_decisive_ci:
            t["statistical_verdict"] = "DESCRIPTIVE_ONLY_INSUFFICIENT_CLUSTERS"
        elif t["adjusted_p"] is not None and t["adjusted_p"] < alpha and t["point_delta"] > 0:
            t["statistical_verdict"] = "SIGNIFICANT_WIN_AFTER_CORRECTION"
        else:
            t["statistical_verdict"] = "NO_SIGNIFICANT_WIN"

    return {
        "reference_arm": strongest_fixed_baseline_run["arm"],
        "wire_cost_wording": format_wire_cap_label(wire_by_arm, cap_bits=24),
        "family_cluster_count": n_clusters,
        "cluster_sufficiency": cluster_sufficiency,
        "multiplicity_control": multiplicity_method,
        "alpha": alpha,
        "accuracy_vs_measured_wire_bits": accuracy_vs_wire_table,
        "comparisons": raw_tests,
    }


def evaluate_rung2_channel_gate_utility(
    silence_rows: Sequence[dict[str, Any]],
    channel_rows: Sequence[dict[str, Any]],
    gate_decisions: Sequence[bool],
    *,
    solve_reward: float = 1.0,
    cost_per_wire_bit: float = 0.015,
    gate_overhead_per_item: float = 0.02,
) -> dict[str, Any]:
    """Rung 2 utility evaluator: gate predicts when to use the channel and MUST beat BOTH
    `always_channel` and `never_channel` on realized net utility.

    Utility per item:
      - never_channel:  reward * I(silence_pass)
      - always_channel: reward * I(channel_pass) - cost_per_wire_bit * wire_bits
      - gated_channel:  reward * I(chosen_pass) - cost_per_wire_bit * used_bits - gate_overhead
    """
    n = len(silence_rows)
    if not (len(channel_rows) == n and len(gate_decisions) == n):
        raise ValueError("silence_rows, channel_rows, and gate_decisions must have equal length")

    u_never = 0.0
    u_always = 0.0
    u_gated = 0.0
    gated_invocations = 0
    gated_solved = 0
    always_solved = 0
    never_solved = 0

    for sr, cr, use_ch in zip(silence_rows, channel_rows, gate_decisions):
        s_pass = 1.0 if sr["passed"] else 0.0
        c_pass = 1.0 if cr["passed"] else 0.0
        bits = float(cr["measured_wire_bits"])

        never_solved += int(s_pass)
        always_solved += int(c_pass)

        u_never += solve_reward * s_pass
        u_always += solve_reward * c_pass - cost_per_wire_bit * bits

        if use_ch:
            gated_invocations += 1
            gated_solved += int(c_pass)
            u_gated += solve_reward * c_pass - cost_per_wire_bit * bits - gate_overhead_per_item
        else:
            gated_solved += int(s_pass)
            u_gated += solve_reward * s_pass - gate_overhead_per_item

    beats_always = u_gated > u_always
    beats_never = u_gated > u_never
    return {
        "items": n,
        "solve_reward": solve_reward,
        "cost_per_wire_bit": cost_per_wire_bit,
        "gate_overhead_per_item": gate_overhead_per_item,
        "never_channel": {"solved": never_solved, "realized_utility": round(u_never, 4)},
        "always_channel": {"solved": always_solved, "realized_utility": round(u_always, 4)},
        "gated_channel": {
            "invocations": gated_invocations,
            "solved": gated_solved,
            "realized_utility": round(u_gated, 4),
        },
        "beats_always_channel": beats_always,
        "beats_never_channel": beats_never,
        "rung2_utility_pass": bool(beats_always and beats_never),
    }
