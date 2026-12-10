"""Deterministic offline ($0) dry-run budget estimator for the Reading Orders pilot.

Runs R1 and R8 across all 12 development files using MockModelAdapter (zero
network or API calls, search_ceiling=0), computes R6's raw-text token load
analytically with zero model calls, recommends one shared per-file token
ceiling for both R1 and R8, and prints a 72-run cost table for candidate models.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

if __package__ in (None, ""):
    # Allow direct execution: python3 projects/reading_orders/harness/dry_run_budget.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from projects.reading_orders.harness.passages import Passage, split_passages
from projects.reading_orders.harness.patterns import rewind_allowance
from projects.reading_orders.harness.runner import (
    MockModelAdapter,
    ReadingOrderRunner,
    RunBudget,
    estimate_tokens,
)

DEFAULT_CORPUS_DIR = Path(__file__).resolve().parent.parent / "dev_corpus"
UNBOUNDED_CEILING = 10_000_000


@dataclass(frozen=True)
class ModelPricing:
    """Reference per-1M-token pricing (USD) for pilot spend estimation."""

    model_id: str
    input_per_1m_usd: float
    output_per_1m_usd: float
    note: str = ""


DEFAULT_CANDIDATE_MODELS: List[ModelPricing] = [
    ModelPricing(
        model_id="claude-sonnet-4-5",
        input_per_1m_usd=3.00,
        output_per_1m_usd=15.00,
        note="reference list pricing",
    ),
    ModelPricing(
        model_id="gpt-5.2",
        input_per_1m_usd=1.75,
        output_per_1m_usd=14.00,
        note="reference list pricing",
    ),
    ModelPricing(
        model_id="gemini-4-neon-medium",
        input_per_1m_usd=1.25,
        output_per_1m_usd=10.00,
        note="reference estimate; confirm before spend approval",
    ),
]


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

    for step_idx, tok in enumerate(per_passage, start=1):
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


def _budget_in_out(budget: Dict[str, int]) -> tuple[int, int, int]:
    in_toks = (
        budget["tokens_new_text"]
        + budget["tokens_repeated_text"]
        + budget["tokens_other_input"]
    )
    out_toks = budget["tokens_output"]
    return in_toks, out_toks, budget["total_tokens"]


def run_dry_run_budget(
    corpus_dir: Path = DEFAULT_CORPUS_DIR,
    repeats: int = 3,
    headroom_multiplier: float = 2.0,
    candidate_models: Sequence[ModelPricing] = DEFAULT_CANDIDATE_MODELS,
) -> Dict[str, Any]:
    """Execute offline dry run across all dev files and compute budget & cost tables."""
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

        # R1 dry run (0 searches, ledger-only answer)
        r1_runner = ReadingOrderRunner(
            adapter=MockModelAdapter(),
            budget=RunBudget(token_ceiling=UNBOUNDED_CEILING, search_ceiling=0),
        )
        r1_rec = r1_runner.run_pattern("R1", file_id, passages, questions)
        r1_in, r1_out, r1_tot = _budget_in_out(r1_rec["budget"])

        # R8 typical dry run (4 rewinds, 0 searches, ledger-only answer)
        r8_typ_runner = ReadingOrderRunner(
            adapter=MockModelAdapter(rewind_triggers=_default_r8_triggers(n)),
            budget=RunBudget(token_ceiling=UNBOUNDED_CEILING, search_ceiling=0),
        )
        r8_typ_rec = r8_typ_runner.run_pattern("R8", file_id, passages, questions)
        r8t_in, r8t_out, r8t_tot = _budget_in_out(r8_typ_rec["budget"])

        # R8 max-allowance dry run (full n-1 rewind budget)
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

    # Recommend one shared per-file token ceiling for both R1 and R8:
    # Apply headroom_multiplier to the max single-file R8 max-allowance total,
    # rounded up to the nearest 1,000 tokens.
    recommended_ceiling = int(
        math.ceil((max_single_file_r8_max * headroom_multiplier) / 1000.0) * 1000
    )

    # Re-evaluate analytical R6 projected cutoff against the recommended shared ceiling.
    for row, entry in zip(per_file_rows, files):
        passages = split_passages(
            (corpus_dir / entry["file_name"]).read_text(encoding="utf-8"),
            kind=entry["kind"],
        )
        row["R6_analytical"] = compute_analytical_r6_load(
            passages, token_ceiling=recommended_ceiling
        )

    n_files = len(files)
    total_runs = n_files * 2 * repeats  # R1 + R8 across repeats

    # 72-run cumulative token totals (R1 + R8 across 3 repeats)
    pilot_typical_in = (totals["R1"]["input"] + totals["R8_typical"]["input"]) * repeats
    pilot_typical_out = (totals["R1"]["output"] + totals["R8_typical"]["output"]) * repeats
    pilot_max_in = (totals["R1"]["input"] + totals["R8_max_allowance"]["input"]) * repeats
    pilot_max_out = (totals["R1"]["output"] + totals["R8_max_allowance"]["output"]) * repeats

    # Hard ceiling cap if every single one of the 72 runs hit recommended_ceiling
    # (conservatively split 80% input / 20% output).
    hard_cap_tokens = total_runs * recommended_ceiling
    hard_cap_in = int(hard_cap_tokens * 0.80)
    hard_cap_out = hard_cap_tokens - hard_cap_in

    cost_table: List[Dict[str, Any]] = []
    for m in candidate_models:
        def _usd(inp: int, out: int) -> float:
            return round(
                (inp / 1_000_000.0) * m.input_per_1m_usd
                + (out / 1_000_000.0) * m.output_per_1m_usd,
                4,
            )

        cost_table.append(
            {
                "model_id": m.model_id,
                "input_per_1m_usd": m.input_per_1m_usd,
                "output_per_1m_usd": m.output_per_1m_usd,
                "pilot_72_typical_usd": _usd(pilot_typical_in, pilot_typical_out),
                "pilot_72_max_allowance_usd": _usd(pilot_max_in, pilot_max_out),
                "pilot_72_hard_ceiling_cap_usd": _usd(hard_cap_in, hard_cap_out),
                "note": m.note,
            }
        )

    return {
        "n_files": n_files,
        "arms": ["R1", "R8"],
        "repeats": repeats,
        "total_pilot_runs": total_runs,
        "search_ceiling": 0,
        "answer_time_access": "ledger_only",
        "headroom_multiplier": headroom_multiplier,
        "max_single_file_r8_max_allowance_tokens": max_single_file_r8_max,
        "recommended_shared_token_ceiling_per_file": recommended_ceiling,
        "per_12_files_totals": totals,
        "pilot_72_runs_tokens": {
            "typical": {
                "input": pilot_typical_in,
                "output": pilot_typical_out,
                "total": pilot_typical_in + pilot_typical_out,
            },
            "max_allowance": {
                "input": pilot_max_in,
                "output": pilot_max_out,
                "total": pilot_max_in + pilot_max_out,
            },
            "hard_ceiling_cap": {
                "input": hard_cap_in,
                "output": hard_cap_out,
                "total": hard_cap_tokens,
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
        f"Searches: {report['search_ceiling']} | Answer access: {report['answer_time_access']}"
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
        f"Recommended shared per-file token ceiling ({report['headroom_multiplier']}x headroom): "
        f"{report['recommended_shared_token_ceiling_per_file']:,} tokens"
    )
    p72 = report["pilot_72_runs_tokens"]
    lines.append(
        f"72-run tokens (typical):       in={p72['typical']['input']:,}, "
        f"out={p72['typical']['output']:,}, total={p72['typical']['total']:,}"
    )
    lines.append(
        f"72-run tokens (max allowance): in={p72['max_allowance']['input']:,}, "
        f"out={p72['max_allowance']['output']:,}, total={p72['max_allowance']['total']:,}"
    )
    lines.append(
        f"72-run tokens (ceiling cap):   in={p72['hard_ceiling_cap']['input']:,}, "
        f"out={p72['hard_ceiling_cap']['output']:,}, total={p72['hard_ceiling_cap']['total']:,}"
    )
    lines.append("")
    lines.append("72-Run Cost Table (USD, reference per-1M rates):")
    lines.append(
        f"{'Model':<24} {'In/1M':>7} {'Out/1M':>7} {'Typical':>9} {'MaxAllow':>9} {'CeilCap':>9}"
    )
    lines.append("-" * 70)
    for c in report["cost_table_72_runs"]:
        lines.append(
            f"{c['model_id']:<24} ${c['input_per_1m_usd']:>6.2f} ${c['output_per_1m_usd']:>6.2f} "
            f"${c['pilot_72_typical_usd']:>8.4f} ${c['pilot_72_max_allowance_usd']:>8.4f} "
            f"${c['pilot_72_hard_ceiling_cap_usd']:>8.4f}"
        )
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run $0 offline dry-run budget estimator across the 12 dev files."
    )
    parser.add_argument("--corpus-dir", type=Path, default=DEFAULT_CORPUS_DIR)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--headroom", type=float, default=2.0)
    parser.add_argument("--json", action="store_true", help="Emit full JSON report.")
    args = parser.parse_args(argv)

    report = run_dry_run_budget(
        corpus_dir=args.corpus_dir,
        repeats=args.repeats,
        headroom_multiplier=args.headroom,
    )
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(format_report_text(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
