"""Deterministic offline ($0) dry-run budget estimator for the Reading Orders pilot.

Runs R1 and R8 across all 12 development files using MockModelAdapter (zero
network or API calls, search_ceiling=0), computes R6's raw-text token load
analytically with zero model calls, computes the exact per-run token ceiling
(per single (file, arm, repeat) run across 72 runs) that guarantees total
worst-case billable spend (input + output + thinking + retries) <= $20.00 for
gemini-4-neon-medium at Gamma's recorded $2.50 / $0.25 cache / $15.00 rates,
and prints the corrected 72-run cost table.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

if __package__ in (None, ""):
    # Allow direct execution: python3 projects/reading_orders/harness/dry_run_budget.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from projects.reading_orders.harness.passages import Passage, split_passages
from projects.reading_orders.harness.patterns import rewind_allowance
from projects.reading_orders.harness.pricing import (
    DEFAULT_CANDIDATE_MODELS,
    ModelPricing,
)
from projects.reading_orders.harness.runner import (
    MockModelAdapter,
    ReadingOrderRunner,
    RunBudget,
    estimate_tokens,
)

DEFAULT_CORPUS_DIR = Path(__file__).resolve().parent.parent / "dev_corpus"
UNBOUNDED_CEILING = 10_000_000
DEFAULT_SPEND_CAP_USD = 20.00
DEFAULT_WORST_CASE_OUT_THINK_SHARE = 0.25  # 75% input / 25% output+thinking


def compute_analytical_r6_load(
    passages: Sequence[Passage],
    token_ceiling: Optional[int] = None,
) -> Dict[str, Any]:
    """Compute R6 cumulative raw-text token load analytically (0 model calls).

    In R6, step k loads [P1..Pk]. Total raw-text tokens loaded across n steps:
        sum_{k=1..n} sum_{i=1..k} tokens(P_i) = sum_{i=1..n} (n - i + 1) * tokens(P_i)
    """
    n = len(passages)
    per_passage = [estimate_tokens(p.text) for p in passages]
    file_raw_tokens = sum(per_passage)

    cumulative = 0
    r6_raw_tokens = 0
    cutoff_passage: Optional[str] = None
    cutoff_step: Optional[int] = None

    for step_idx, _tok in enumerate(per_passage, start=1):
        prefix_tokens = sum(per_passage[:step_idx])
        r6_raw_tokens += prefix_tokens
        cumulative += prefix_tokens
        if token_ceiling is not None and cutoff_passage is None and cumulative > token_ceiling:
            cutoff_step = step_idx
            cutoff_passage = f"P{step_idx}"

    multiplier = (r6_raw_tokens / file_raw_tokens) if file_raw_tokens else 0.0
    return {
        "passages": n,
        "file_raw_tokens": file_raw_tokens,
        "r6_raw_tokens": r6_raw_tokens,
        "r6_raw_multiplier": round(multiplier, 3),
        "r6_model_calls_used": 0,
        "r6_projected_raw_cutoff_passage": cutoff_passage,
        "r6_projected_raw_cutoff_step": cutoff_step,
    }


def compute_spend_safe_per_run_ceiling(
    spend_cap_usd: float,
    total_runs: int,
    pricing: ModelPricing,
    out_and_thinking_share: float = DEFAULT_WORST_CASE_OUT_THINK_SHARE,
    round_down_to: int = 1000,
) -> int:
    """Compute the largest per-run billable token ceiling that guarantees
    total_runs * worst_case_run_cost <= spend_cap_usd.
    """
    blended_per_1m = (
        (1.0 - out_and_thinking_share) * pricing.input_per_1m_usd
        + out_and_thinking_share * pricing.output_per_1m_usd
    )
    max_tokens_total = (spend_cap_usd / blended_per_1m) * 1_000_000.0
    raw_per_run = max_tokens_total / total_runs
    return int(math.floor(raw_per_run / round_down_to) * round_down_to)


def _default_r8_triggers(n_passages: int) -> Dict[str, List[str]]:
    """Deterministic realistic R8 rewind schedule (4 rewinds across late passages)."""
    triggers: Dict[str, List[str]] = {}
    if n_passages >= 14:
        triggers["P12"] = ["P2"]
        triggers["P13"] = ["P3"]
        triggers["P14"] = ["P5"]
    if n_passages >= 16:
        triggers["P16"] = ["P6"]
    return triggers


def _max_allowance_r8_triggers(n_passages: int) -> Dict[str, List[str]]:
    """Worst-case R8 schedule consuming the full R5-matched rewind allowance (n - 1)."""
    allowance = rewind_allowance(n_passages)
    triggers: Dict[str, List[str]] = {}
    used = 0
    for step in range(2, n_passages + 1):
        if used >= allowance:
            break
        target = f"P{max(1, step - 1)}"
        triggers[f"P{step}"] = [target]
        used += 1
    return triggers


def _budget_in_out(budget: Dict[str, Any]) -> tuple[int, int, int]:
    in_toks = (
        int(budget["tokens_new_text"])
        + int(budget["tokens_repeated_text"])
        + int(budget["tokens_other_input"])
    )
    out_toks = int(budget["tokens_output"])
    return in_toks, out_toks, int(budget["total_tokens"])


def run_dry_run_budget(
    corpus_dir: Path = DEFAULT_CORPUS_DIR,
    repeats: int = 3,
    spend_cap_usd: float = DEFAULT_SPEND_CAP_USD,
    worst_case_out_think_share: float = DEFAULT_WORST_CASE_OUT_THINK_SHARE,
    thinking_to_output_ratio: float = 1.0,
    retry_overhead_fraction: float = 0.10,
    candidate_models: Sequence[ModelPricing] = DEFAULT_CANDIDATE_MODELS,
) -> Dict[str, Any]:
    """Execute offline dry run across all dev files and compute per-run ceilings & costs."""
    questions_path = corpus_dir / "dev_questions.json"
    q_data = json.loads(questions_path.read_text(encoding="utf-8"))
    files = q_data["files"]

    per_file_rows: List[Dict[str, Any]] = []
    totals = {
        "R1": {"input": 0, "output": 0, "total": 0},
        "R8_typical": {"input": 0, "output": 0, "total": 0},
        "R8_max_allowance": {"input": 0, "output": 0, "total": 0},
        "R6_analytical_raw": 0,
    }

    max_single_file_r8_max = 0

    for entry in files:
        file_id = entry["file_id"]
        file_path = corpus_dir / entry["file_name"]
        passages = split_passages(file_path.read_text(encoding="utf-8"), kind=entry["kind"])
        questions = entry["questions"]
        n = len(passages)

        r1_runner = ReadingOrderRunner(
            adapter=MockModelAdapter(),
            budget=RunBudget(token_ceiling=UNBOUNDED_CEILING, search_ceiling=0),
        )
        r1_rec = r1_runner.run_pattern("R1", file_id, passages, questions)
        r1_in, r1_out, r1_tot = _budget_in_out(r1_rec["budget"])

        r8_typ_runner = ReadingOrderRunner(
            adapter=MockModelAdapter(rewind_triggers=_default_r8_triggers(n)),
            budget=RunBudget(token_ceiling=UNBOUNDED_CEILING, search_ceiling=0),
        )
        r8_typ_rec = r8_typ_runner.run_pattern("R8", file_id, passages, questions)
        r8t_in, r8t_out, r8t_tot = _budget_in_out(r8_typ_rec["budget"])

        r8_max_runner = ReadingOrderRunner(
            adapter=MockModelAdapter(rewind_triggers=_max_allowance_r8_triggers(n)),
            budget=RunBudget(token_ceiling=UNBOUNDED_CEILING, search_ceiling=0),
        )
        r8_max_rec = r8_max_runner.run_pattern("R8", file_id, passages, questions)
        r8m_in, r8m_out, r8m_tot = _budget_in_out(r8_max_rec["budget"])

        max_single_file_r8_max = max(max_single_file_r8_max, r8m_tot)

        r6_raw = compute_analytical_r6_load(passages)

        totals["R1"]["input"] += r1_in
        totals["R1"]["output"] += r1_out
        totals["R1"]["total"] += r1_tot

        totals["R8_typical"]["input"] += r8t_in
        totals["R8_typical"]["output"] += r8t_out
        totals["R8_typical"]["total"] += r8t_tot

        totals["R8_max_allowance"]["input"] += r8m_in
        totals["R8_max_allowance"]["output"] += r8m_out
        totals["R8_max_allowance"]["total"] += r8m_tot

        totals["R6_analytical_raw"] += r6_raw["r6_raw_tokens"]

        per_file_rows.append(
            {
                "file_id": file_id,
                "kind": entry["kind"],
                "passages": n,
                "file_raw_tokens": r6_raw["file_raw_tokens"],
                "R1": {"input": r1_in, "output": r1_out, "total": r1_tot},
                "R8_typical": {
                    "input": r8t_in,
                    "output": r8t_out,
                    "total": r8t_tot,
                    "rewinds": len(r8_typ_rec["rewinds"]),
                },
                "R8_max_allowance": {
                    "input": r8m_in,
                    "output": r8m_out,
                    "total": r8m_tot,
                    "rewinds": len(r8_max_rec["rewinds"]),
                },
                "R6_analytical": r6_raw,
            }
        )

    n_files = len(files)
    total_runs = n_files * 2 * repeats  # 72 runs: 12 files x 2 arms (R1, R8) x 3 repeats

    # Anchor per-run ceiling to the primary pilot candidate (gemini-4-neon-medium)
    # so 72 runs x per_run_ceiling stays <= spend_cap_usd even at 75% input / 25% output+thinking.
    primary_model = candidate_models[0]
    per_run_ceiling = compute_spend_safe_per_run_ceiling(
        spend_cap_usd=spend_cap_usd,
        total_runs=total_runs,
        pricing=primary_model,
        out_and_thinking_share=worst_case_out_think_share,
        round_down_to=1000,
    )

    for row, entry in zip(per_file_rows, files):
        passages = split_passages(
            (corpus_dir / entry["file_name"]).read_text(encoding="utf-8"),
            kind=entry["kind"],
        )
        row["R6_analytical"] = compute_analytical_r6_load(
            passages, token_ceiling=per_run_ceiling
        )

    # 72-run cumulative token totals (R1 + R8 across 3 repeats)
    pilot_typical_in = (totals["R1"]["input"] + totals["R8_typical"]["input"]) * repeats
    pilot_typical_out = (totals["R1"]["output"] + totals["R8_typical"]["output"]) * repeats
    pilot_typical_think = int(round(pilot_typical_out * thinking_to_output_ratio))

    pilot_max_in = (totals["R1"]["input"] + totals["R8_max_allowance"]["input"]) * repeats
    pilot_max_out = (totals["R1"]["output"] + totals["R8_max_allowance"]["output"]) * repeats
    pilot_max_think = int(round(pilot_max_out * thinking_to_output_ratio))

    # Retry-adjusted max allowance (all retries counted inside the same ceiling/cap).
    retry_mult = 1.0 + retry_overhead_fraction
    pilot_max_retry_in = int(round(pilot_max_in * retry_mult))
    pilot_max_retry_out_think = int(round((pilot_max_out + pilot_max_think) * retry_mult))

    # Hard ceiling cap if every single one of the 72 runs hit per_run_ceiling
    # at worst_case_out_think_share (default 75% input / 25% output+thinking).
    hard_cap_tokens = total_runs * per_run_ceiling
    hard_cap_out_think = int(round(hard_cap_tokens * worst_case_out_think_share))
    hard_cap_in = hard_cap_tokens - hard_cap_out_think

    # Audit comparison: what the old 89,000/run ceiling would cost at real rates.
    old_89k_total = total_runs * 89_000
    old_89k_in_80 = int(old_89k_total * 0.80)
    old_89k_out_20 = old_89k_total - old_89k_in_80
    old_89k_neon_cost_80_20 = round(
        (old_89k_in_80 / 1_000_000.0) * primary_model.input_per_1m_usd
        + (old_89k_out_20 / 1_000_000.0) * primary_model.output_per_1m_usd,
        4,
    )

    cost_table: List[Dict[str, Any]] = []
    for m in candidate_models:
        def _usd(inp: int, out_plus_think: int) -> float:
            return round(
                (inp / 1_000_000.0) * m.input_per_1m_usd
                + (out_plus_think / 1_000_000.0) * m.output_per_1m_usd,
                4,
            )

        cost_table.append(
            {
                "model_id": m.model_id,
                "cli": m.cli,
                "effort": m.effort,
                "input_per_1m_usd": m.input_per_1m_usd,
                "cache_read_per_1m_usd": m.cache_read_per_1m_usd,
                "output_per_1m_usd": m.output_per_1m_usd,
                "pilot_72_typical_with_thinking_usd": _usd(
                    pilot_typical_in, pilot_typical_out + pilot_typical_think
                ),
                "pilot_72_max_allow_with_thinking_and_retries_usd": _usd(
                    pilot_max_retry_in, pilot_max_retry_out_think
                ),
                "pilot_72_hard_ceiling_cap_usd": _usd(hard_cap_in, hard_cap_out_think),
                "note": m.note,
            }
        )

    return {
        "n_files": n_files,
        "arms": ["R1", "R8"],
        "repeats": repeats,
        "total_pilot_runs": total_runs,
        "search_ceiling": 0,
        "max_retries_per_call": 1,
        "answer_time_access": "ledger_only",
        "spend_cap_usd": spend_cap_usd,
        "ceiling_scope": "per_run (per single (file, arm, repeat) run across 72 runs)",
        "worst_case_out_and_thinking_share": worst_case_out_think_share,
        "max_single_file_r8_max_allowance_tokens": max_single_file_r8_max,
        "recommended_per_run_token_ceiling": per_run_ceiling,
        "per_run_ceiling_covers_full_r8": per_run_ceiling >= max_single_file_r8_max,
        "audit_old_89k_neon_80_20_usd": old_89k_neon_cost_80_20,
        "per_12_files_totals": totals,
        "pilot_72_runs_tokens": {
            "typical_with_thinking": {
                "input": pilot_typical_in,
                "output": pilot_typical_out,
                "thinking_est": pilot_typical_think,
                "total_billable": pilot_typical_in + pilot_typical_out + pilot_typical_think,
            },
            "max_allowance_with_thinking_and_retries": {
                "input": pilot_max_retry_in,
                "output_plus_thinking": pilot_max_retry_out_think,
                "total_billable": pilot_max_retry_in + pilot_max_retry_out_think,
            },
            "hard_ceiling_cap": {
                "input": hard_cap_in,
                "output_plus_thinking": hard_cap_out_think,
                "total_billable": hard_cap_tokens,
            },
        },
        "cost_table_72_runs": cost_table,
        "per_file": per_file_rows,
    }


def format_report_text(report: Dict[str, Any]) -> str:
    lines: List[str] = []
    lines.append("Reading Orders Pilot Dry-Run Budget Report ($0 offline)")
    lines.append(
        f"Files: {report['n_files']} | Arms: {', '.join(report['arms'])} | "
        f"Repeats: {report['repeats']} | Total runs: {report['total_pilot_runs']} | "
        f"Searches: {report['search_ceiling']} | Retries/call: <= {report['max_retries_per_call']}"
    )
    lines.append(
        f"Ceiling scope: {report['ceiling_scope']} | Hard spend cap: ${report['spend_cap_usd']:.2f}"
    )
    lines.append("")
    lines.append(
        f"{'File':<28} {'P':>2} {'Raw':>5} {'R1 tot':>7} {'R8 typ':>7} {'R8 max':>7} {'R6 raw':>7} {'R6x':>5}"
    )
    lines.append("-" * 76)
    for row in report["per_file"]:
        r6 = row["R6_analytical"]
        lines.append(
            f"{row['file_id']:<28} {row['passages']:>2} {row['file_raw_tokens']:>5} "
            f"{row['R1']['total']:>7} {row['R8_typical']['total']:>7} "
            f"{row['R8_max_allowance']['total']:>7} {r6['r6_raw_tokens']:>7} "
            f"{r6['r6_raw_multiplier']:>5.2f}"
        )
    lines.append("-" * 76)
    t = report["per_12_files_totals"]
    lines.append(
        f"{'12-file sum':<28} {'':>2} {'':>5} "
        f"{t['R1']['total']:>7} {t['R8_typical']['total']:>7} "
        f"{t['R8_max_allowance']['total']:>7} {t['R6_analytical_raw']:>7}"
    )
    lines.append("")
    lines.append(
        f"Max single-file R8 (full allowance): "
        f"{report['max_single_file_r8_max_allowance_tokens']:,} tokens"
    )
    lines.append(
        f"Recommended PER-RUN token ceiling (guaranteed <= ${report['spend_cap_usd']:.2f} "
        f"at {int((1 - report['worst_case_out_and_thinking_share']) * 100)}/"
        f"{int(report['worst_case_out_and_thinking_share'] * 100)} in/out+thinking): "
        f"{report['recommended_per_run_token_ceiling']:,} billable tokens/run"
    )
    lines.append(
        f"Audit check: old 89,000/run ceiling at real $2.50/$15.00 rates (80/20) = "
        f"${report['audit_old_89k_neon_80_20_usd']:.2f} (exceeds $20.00)"
    )
    p72 = report["pilot_72_runs_tokens"]
    lines.append(
        f"72-run billable tokens (typical + 1x thinking): "
        f"in={p72['typical_with_thinking']['input']:,}, "
        f"out={p72['typical_with_thinking']['output']:,}, "
        f"think={p72['typical_with_thinking']['thinking_est']:,}, "
        f"total={p72['typical_with_thinking']['total_billable']:,}"
    )
    lines.append(
        f"72-run billable tokens (max allow + think + 10% retry): "
        f"in={p72['max_allowance_with_thinking_and_retries']['input']:,}, "
        f"out+think={p72['max_allowance_with_thinking_and_retries']['output_plus_thinking']:,}, "
        f"total={p72['max_allowance_with_thinking_and_retries']['total_billable']:,}"
    )
    lines.append(
        f"72-run billable tokens (49k/run ceiling cap): "
        f"in={p72['hard_ceiling_cap']['input']:,}, "
        f"out+think={p72['hard_ceiling_cap']['output_plus_thinking']:,}, "
        f"total={p72['hard_ceiling_cap']['total_billable']:,}"
    )
    lines.append("")
    lines.append("Corrected 72-Run Cost Table (USD, thinking billed at output rate):")
    lines.append(
        f"{'Model':<22} {'CLI':<10} {'In/1M':>6} {'Out/1M':>7} {'Typ+Thk':>8} {'Max+Rty':>8} {'CeilCap':>8}"
    )
    lines.append("-" * 76)
    for c in report["cost_table_72_runs"]:
        lines.append(
            f"{c['model_id']:<22} {c['cli']:<10} ${c['input_per_1m_usd']:>5.2f} "
            f"${c['output_per_1m_usd']:>6.2f} "
            f"${c['pilot_72_typical_with_thinking_usd']:>7.4f} "
            f"${c['pilot_72_max_allow_with_thinking_and_retries_usd']:>7.4f} "
            f"${c['pilot_72_hard_ceiling_cap_usd']:>7.4f}"
        )
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run $0 offline dry-run budget estimator across the 12 dev files."
    )
    parser.add_argument("--corpus-dir", type=Path, default=DEFAULT_CORPUS_DIR)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--spend-cap-usd", type=float, default=DEFAULT_SPEND_CAP_USD)
    parser.add_argument("--json", action="store_true", help="Emit full JSON report.")
    args = parser.parse_args(argv)

    report = run_dry_run_budget(
        corpus_dir=args.corpus_dir,
        repeats=args.repeats,
        spend_cap_usd=args.spend_cap_usd,
    )
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(format_report_text(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
