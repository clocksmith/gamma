"""Deterministic blind scorer and paired per-file comparison metrics.

Per STUDY_PROTOCOL.md:
- The file is the unit of analysis (a file's score is the share of its
  decisions answered correctly, averaged over repeats).
- Reports decision accuracy, false alarms on lookalikes, missed corrections
  on real late qualifiers, evidence credit, and paired per-file differences.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence

from .ledger import OUTCOME_NO_CHANGE, OUTCOME_REVISED, Ledger

TYPE_REAL_QUALIFIER = "real_late_qualifier"
TYPE_LOOKALIKE = "lookalike"
TYPE_REASON_FAILS = "reason_fails_conclusion_stands"
VALID_DECISION_TYPES = (
    TYPE_REAL_QUALIFIER,
    TYPE_LOOKALIKE,
    TYPE_REASON_FAILS,
)


def _norm(value: Any) -> str:
    return " ".join(str(value or "").strip().lower().split())


@dataclass(frozen=True)
class DecisionScore:
    """Blind score for one decision in one run."""

    decision_id: str
    file_id: str
    decision_type: str
    correct: bool
    cites_earlier_span: bool
    cites_later_span: bool
    evidence_credit: bool
    error_type: str
    predicted_reading: str
    expected_reading: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "decision_id": self.decision_id,
            "file_id": self.file_id,
            "decision_type": self.decision_type,
            "correct": self.correct,
            "cites_earlier_span": self.cites_earlier_span,
            "cites_later_span": self.cites_later_span,
            "evidence_credit": self.evidence_credit,
            "error_type": self.error_type,
            "predicted_reading": self.predicted_reading,
            "expected_reading": self.expected_reading,
        }


@dataclass(frozen=True)
class RunScore:
    """Scored output for one (arm, file, repeat) run."""

    run_id: str
    arm: str
    file_id: str
    repeat_index: int
    decision_scores: List[DecisionScore]
    accuracy: float
    evidence_credit_rate: float
    false_alarms: int
    lookalikes_total: int
    missed_corrections: int
    real_qualifiers_total: int
    reason_fails_total: int = 0
    reason_fails_correct: int = 0
    dropped_conclusions: int = 0
    kept_failed_reasons: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "arm": self.arm,
            "file_id": self.file_id,
            "repeat_index": self.repeat_index,
            "accuracy": round(self.accuracy, 6),
            "evidence_credit_rate": round(self.evidence_credit_rate, 6),
            "false_alarms": self.false_alarms,
            "lookalikes_total": self.lookalikes_total,
            "missed_corrections": self.missed_corrections,
            "real_qualifiers_total": self.real_qualifiers_total,
            "reason_fails_total": self.reason_fails_total,
            "reason_fails_correct": self.reason_fails_correct,
            "dropped_conclusions": self.dropped_conclusions,
            "kept_failed_reasons": self.kept_failed_reasons,
            "decisions": [d.to_dict() for d in self.decision_scores],
        }


@dataclass(frozen=True)
class ArmSummary:
    """File-unit summary metrics for one reading pattern arm."""

    arm: str
    n_files: int
    n_runs: int
    mean_file_accuracy: float
    per_file_accuracy: Dict[str, float]
    evidence_credit_rate: float
    false_alarms: int
    lookalikes_total: int
    false_alarm_rate: float
    missed_corrections: int
    real_qualifiers_total: int
    missed_correction_rate: float
    reason_fails_total: int = 0
    reason_fails_accuracy: float = 0.0
    dropped_conclusions: int = 0
    kept_failed_reasons: int = 0
    dropped_conclusion_rate: float = 0.0
    kept_failed_reason_rate: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "arm": self.arm,
            "n_files": self.n_files,
            "n_runs": self.n_runs,
            "mean_file_accuracy": round(self.mean_file_accuracy, 6),
            "per_file_accuracy": {k: round(v, 6) for k, v in sorted(self.per_file_accuracy.items())},
            "evidence_credit_rate": round(self.evidence_credit_rate, 6),
            "false_alarms": self.false_alarms,
            "lookalikes_total": self.lookalikes_total,
            "false_alarm_rate": round(self.false_alarm_rate, 6),
            "missed_corrections": self.missed_corrections,
            "real_qualifiers_total": self.real_qualifiers_total,
            "missed_correction_rate": round(self.missed_correction_rate, 6),
            "reason_fails_total": self.reason_fails_total,
            "reason_fails_accuracy": round(self.reason_fails_accuracy, 6),
            "dropped_conclusions": self.dropped_conclusions,
            "kept_failed_reasons": self.kept_failed_reasons,
            "dropped_conclusion_rate": round(self.dropped_conclusion_rate, 6),
            "kept_failed_reason_rate": round(self.kept_failed_reason_rate, 6),
        }


@dataclass(frozen=True)
class PairedComparison:
    """Paired per-file comparison between arm_a and arm_b (diff = a - b)."""

    arm_a: str
    arm_b: str
    n_files: int
    mean_diff: float
    std_diff: float
    se_diff: float
    n_a_better: int
    n_b_better: int
    n_ties: int
    disagreement_rate: float
    per_file_diff: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "arm_a": self.arm_a,
            "arm_b": self.arm_b,
            "n_files": self.n_files,
            "mean_diff": round(self.mean_diff, 6),
            "std_diff": round(self.std_diff, 6),
            "se_diff": round(self.se_diff, 6),
            "n_a_better": self.n_a_better,
            "n_b_better": self.n_b_better,
            "n_ties": self.n_ties,
            "disagreement_rate": round(self.disagreement_rate, 6),
            "per_file_diff": {k: round(v, 6) for k, v in sorted(self.per_file_diff.items())},
        }


def score_decision(
    key_item: Mapping[str, Any],
    prediction: Optional[Mapping[str, Any]],
) -> DecisionScore:
    """Blindly score one decision prediction against its answer-key item."""
    decision_id = str(key_item["decision_id"])
    file_id = str(key_item["file_id"])
    decision_type = str(key_item["decision_type"])
    expected = str(key_item["correct_reading"])
    superseded = str(key_item.get("superseded_reading", ""))
    earlier_span = str(key_item["earlier_span"])
    later_span = str(key_item["later_span"])

    pred_reading = str((prediction or {}).get("reading", ""))
    cited_raw = (prediction or {}).get("cited_spans", [])
    cited = {str(s).strip() for s in cited_raw}

    correct = _norm(pred_reading) == _norm(expected)
    cites_earlier = earlier_span in cited
    cites_later = later_span in cited
    evidence_credit = cites_earlier and cites_later

    if correct:
        error_type = "none"
    elif decision_type == TYPE_REAL_QUALIFIER:
        error_type = "missed_correction"
    elif decision_type == TYPE_LOOKALIKE:
        error_type = "false_alarm"
    elif decision_type == TYPE_REASON_FAILS:
        if superseded and _norm(pred_reading) == _norm(superseded):
            error_type = "kept_failed_reason"
        else:
            error_type = "dropped_conclusion"
    else:
        error_type = "other_error"

    return DecisionScore(
        decision_id=decision_id,
        file_id=file_id,
        decision_type=decision_type,
        correct=correct,
        cites_earlier_span=cites_earlier,
        cites_later_span=cites_later,
        evidence_credit=evidence_credit,
        error_type=error_type,
        predicted_reading=pred_reading,
        expected_reading=expected,
    )


def score_run(
    receipt: Mapping[str, Any],
    key_items: Sequence[Mapping[str, Any]],
) -> RunScore:
    """Score all decisions for a single run receipt against the file's key items."""
    file_id = str(receipt["file_id"])
    file_keys = [k for k in key_items if str(k["file_id"]) == file_id]
    answers = receipt.get("answers", {}) or {}

    scores = [score_decision(k, answers.get(str(k["decision_id"]))) for k in file_keys]
    total = len(scores)
    accuracy = (sum(1 for s in scores if s.correct) / total) if total else 0.0
    ev_rate = (sum(1 for s in scores if s.evidence_credit) / total) if total else 0.0

    lookalikes = [s for s in scores if s.decision_type == TYPE_LOOKALIKE]
    real_quals = [s for s in scores if s.decision_type == TYPE_REAL_QUALIFIER]
    reason_fails = [s for s in scores if s.decision_type == TYPE_REASON_FAILS]

    return RunScore(
        run_id=str(receipt.get("run_id", "")),
        arm=str(receipt["pattern"]),
        file_id=file_id,
        repeat_index=int(receipt.get("repeat_index", 0)),
        decision_scores=scores,
        accuracy=accuracy,
        evidence_credit_rate=ev_rate,
        false_alarms=sum(1 for s in lookalikes if s.error_type == "false_alarm"),
        lookalikes_total=len(lookalikes),
        missed_corrections=sum(1 for s in real_quals if s.error_type == "missed_correction"),
        real_qualifiers_total=len(real_quals),
        reason_fails_total=len(reason_fails),
        reason_fails_correct=sum(1 for s in reason_fails if s.correct),
        dropped_conclusions=sum(1 for s in reason_fails if s.error_type == "dropped_conclusion"),
        kept_failed_reasons=sum(1 for s in reason_fails if s.error_type == "kept_failed_reason"),
    )


def summarize_arm(run_scores: Sequence[RunScore], arm: str) -> ArmSummary:
    """Aggregate run scores for one arm with the file as the unit of analysis."""
    arm_runs = [r for r in run_scores if r.arm == arm]
    by_file: Dict[str, List[float]] = {}
    for r in arm_runs:
        by_file.setdefault(r.file_id, []).append(r.accuracy)

    per_file_acc = {
        fid: sum(vals) / len(vals)
        for fid, vals in sorted(by_file.items())
    }
    mean_file_acc = (
        sum(per_file_acc.values()) / len(per_file_acc)
        if per_file_acc
        else 0.0
    )

    all_decisions = [d for r in arm_runs for d in r.decision_scores]
    ev_rate = (
        sum(1 for d in all_decisions if d.evidence_credit) / len(all_decisions)
        if all_decisions
        else 0.0
    )
    false_alarms = sum(r.false_alarms for r in arm_runs)
    lookalikes_total = sum(r.lookalikes_total for r in arm_runs)
    missed = sum(r.missed_corrections for r in arm_runs)
    real_total = sum(r.real_qualifiers_total for r in arm_runs)
    rf_total = sum(r.reason_fails_total for r in arm_runs)
    rf_correct = sum(r.reason_fails_correct for r in arm_runs)
    rf_dropped = sum(r.dropped_conclusions for r in arm_runs)
    rf_kept = sum(r.kept_failed_reasons for r in arm_runs)

    return ArmSummary(
        arm=arm,
        n_files=len(per_file_acc),
        n_runs=len(arm_runs),
        mean_file_accuracy=mean_file_acc,
        per_file_accuracy=per_file_acc,
        evidence_credit_rate=ev_rate,
        false_alarms=false_alarms,
        lookalikes_total=lookalikes_total,
        false_alarm_rate=(false_alarms / lookalikes_total) if lookalikes_total else 0.0,
        missed_corrections=missed,
        real_qualifiers_total=real_total,
        missed_correction_rate=(missed / real_total) if real_total else 0.0,
        reason_fails_total=rf_total,
        reason_fails_accuracy=(rf_correct / rf_total) if rf_total else 0.0,
        dropped_conclusions=rf_dropped,
        kept_failed_reasons=rf_kept,
        dropped_conclusion_rate=(rf_dropped / rf_total) if rf_total else 0.0,
        kept_failed_reason_rate=(rf_kept / rf_total) if rf_total else 0.0,
    )


def compare_arms_paired(
    summary_a: ArmSummary,
    summary_b: ArmSummary,
    tie_eps: float = 1e-12,
) -> PairedComparison:
    """Compute paired per-file differences (arm_a - arm_b) over shared files."""
    shared = sorted(
        set(summary_a.per_file_accuracy.keys())
        & set(summary_b.per_file_accuracy.keys())
    )
    per_file_diff = {
        fid: summary_a.per_file_accuracy[fid] - summary_b.per_file_accuracy[fid]
        for fid in shared
    }
    diffs = list(per_file_diff.values())
    n = len(diffs)
    if n == 0:
        return PairedComparison(
            arm_a=summary_a.arm,
            arm_b=summary_b.arm,
            n_files=0,
            mean_diff=0.0,
            std_diff=0.0,
            se_diff=0.0,
            n_a_better=0,
            n_b_better=0,
            n_ties=0,
            disagreement_rate=0.0,
            per_file_diff={},
        )

    mean_d = sum(diffs) / n
    std_d = statistics.stdev(diffs) if n > 1 else 0.0
    se_d = (std_d / math.sqrt(n)) if n > 1 else 0.0
    n_a_better = sum(1 for d in diffs if d > tie_eps)
    n_b_better = sum(1 for d in diffs if d < -tie_eps)
    n_ties = n - n_a_better - n_b_better
    disagreement = (n_a_better + n_b_better) / n

    return PairedComparison(
        arm_a=summary_a.arm,
        arm_b=summary_b.arm,
        n_files=n,
        mean_diff=mean_d,
        std_diff=std_d,
        se_diff=se_d,
        n_a_better=n_a_better,
        n_b_better=n_b_better,
        n_ties=n_ties,
        disagreement_rate=disagreement,
        per_file_diff=per_file_diff,
    )


def score_revisions(
    ledger: Ledger,
    key_items: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """Non-blind descriptive scoring of a step ledger's revision log."""
    real_pairs = {
        (str(k["earlier_span"]), str(k["later_span"]))
        for k in key_items
        if str(k["decision_type"]) == TYPE_REAL_QUALIFIER
    }
    lookalike_pairs = {
        (str(k["earlier_span"]), str(k["later_span"]))
        for k in key_items
        if str(k["decision_type"]) == TYPE_LOOKALIKE
    }

    revised_pairs = {
        (r.earlier_span, r.later_span)
        for r in ledger.revisions
        if r.outcome == OUTCOME_REVISED
    }
    no_change_pairs = {
        (r.earlier_span, r.later_span)
        for r in ledger.revisions
        if r.outcome == OUTCOME_NO_CHANGE
    }

    correct_revisions = len(real_pairs & revised_pairs)
    missed_revisions = len(real_pairs - revised_pairs)
    false_revisions = len(lookalike_pairs & revised_pairs)
    correct_no_change = len(lookalike_pairs & no_change_pairs)

    return {
        "correct_revisions": correct_revisions,
        "missed_revisions": missed_revisions,
        "false_revisions": false_revisions,
        "correct_no_change": correct_no_change,
        "total_logged_revisions": len(revised_pairs),
        "total_logged_no_change": len(no_change_pairs),
    }
