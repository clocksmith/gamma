"""Reading order pattern implementations: R0, R1, R7, and R8.

Implements the reading patterns specified in STUDY_PROTOCOL.md:
- R0: Whole file + questions in one call (reference, not ranked).
- R1: Whole file with self-check, then ledger-only answer call.
- R7: Seeded uniform rewind replaying R8's exact rewind count, step positions,
      and span lengths without seeing R8's choices or conclusions.
- R8: Forward reading with reader-chosen rewind, allowance matched to R5
      (1 passage per step on average: n - 1 passages for an n-passage file).
"""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence

from .ledger import Ledger
from .passages import Passage


@dataclass
class ModelCallRequest:
    """Payload for a single model call within a reading pattern."""

    role: str  # "r0_direct", "read", "self_check", "rewind", "answer"
    pattern: str
    step: int
    passages_loaded: List[Passage]
    ledger: Optional[Ledger]
    questions: Optional[List[Dict[str, Any]]]
    instructions: str
    remaining_rewind_budget: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ModelCallResponse:
    """Structured output returned by a ModelAdapter for one call."""

    ledger_update: Dict[str, Any] = field(default_factory=dict)
    rewind_request: List[str] = field(default_factory=list)
    rewind_reason: str = ""
    answers: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    input_tokens: int = 0
    output_tokens: int = 0
    thinking_tokens: int = 0
    cache_read_tokens: int = 0
    searches_used: int = 0
    raw_text: str = ""


class BudgetCutoffSignal(Exception):
    """Raised by the call executor when a token or search ceiling is hit."""

    def __init__(self, reason: str, step: int) -> None:
        super().__init__(reason)
        self.reason = reason
        self.step = step


class ModelRevisionMismatchError(RuntimeError):
    """Raised when a provider returns a different model snapshot than pinned."""


class UnknownBillingTimeoutError(RuntimeError):
    """Raised when a request times out with unknown server-side billing.

    Must NEVER be retried; the full pre-dispatch worst-case reservation stays
    permanently committed against spend_cap_usd.
    """


@dataclass(frozen=True)
class RewindEvent:
    """Record of a single rewind performed during R7 or R8."""

    step: int
    current_span: str
    target_spans: List[str]
    span_count: int
    reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "step": self.step,
            "current_span": self.current_span,
            "target_spans": list(self.target_spans),
            "span_count": self.span_count,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class RewindSlot:
    """Blind rewind schedule slot: step position and span count only.

    Deliberately omits target_spans, reasons, and conclusions so R7 cannot
    see R8's choices.
    """

    step: int
    current_span: str
    span_count: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "step": self.step,
            "current_span": self.current_span,
            "span_count": self.span_count,
        }


@dataclass(frozen=True)
class RewindSchedule:
    """Blind schedule of rewind slots extracted from an R8 run for R7 replay."""

    file_id: str
    repeat_index: int
    slots: List[RewindSlot] = field(default_factory=list)

    @property
    def total_rewinds(self) -> int:
        return len(self.slots)

    @property
    def total_reopened_spans(self) -> int:
        return sum(s.span_count for s in self.slots)

    def slots_at_step(self, step: int) -> List[RewindSlot]:
        return [s for s in self.slots if s.step == step]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "file_id": self.file_id,
            "repeat_index": self.repeat_index,
            "slots": [s.to_dict() for s in self.slots],
        }

    @classmethod
    def from_r8_events(
        cls,
        file_id: str,
        repeat_index: int,
        events: Sequence[RewindEvent],
    ) -> "RewindSchedule":
        """Extract ONLY step positions and span lengths from R8 rewind events."""
        return cls(
            file_id=file_id,
            repeat_index=repeat_index,
            slots=[
                RewindSlot(
                    step=ev.step,
                    current_span=ev.current_span,
                    span_count=ev.span_count,
                )
                for ev in events
            ],
        )


@dataclass
class PatternResult:
    """Output of executing a reading pattern on one file."""

    pattern: str
    ledger: Ledger
    answers: Dict[str, Dict[str, Any]]
    rewinds: List[RewindEvent]
    passages_total: int
    passages_read: int
    stop_passage: Optional[str]
    coverage: float
    cutoff_reached: bool
    cutoff_reason: Optional[str]
    calls_made: int


CallExecutor = Callable[[ModelCallRequest], ModelCallResponse]


def rewind_allowance(n_passages: int) -> int:
    """Total rewind span budget matched to R5 (n - 1 reread passages for n passages)."""
    return max(0, n_passages - 1)


def derive_r7_rng(seed: int, file_id: str, repeat_index: int) -> random.Random:
    """Derive a deterministic RNG for R7 from the frozen seed, file_id, and repeat."""
    material = f"R7:{seed}:{file_id}:{repeat_index}".encode("utf-8")
    digest = hashlib.sha256(material).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def sample_uniform_earlier_spans(
    step: int,
    span_count: int,
    rng: random.Random,
) -> List[str]:
    """Uniformly sample distinct earlier span IDs from P1..P_{step-1}."""
    available = step - 1
    if available <= 0 or span_count <= 0:
        return []
    k = min(span_count, available)
    chosen_indices = sorted(rng.sample(range(1, step), k))
    return [f"P{idx}" for idx in chosen_indices]


def _run_answer_call(
    pattern: str,
    ledger: Ledger,
    questions: List[Dict[str, Any]],
    executor: CallExecutor,
    step: int,
    file_id: str,
) -> Dict[str, Dict[str, Any]]:
    req = ModelCallRequest(
        role="answer",
        pattern=pattern,
        step=step,
        passages_loaded=[],
        ledger=ledger.copy(),
        questions=questions,
        instructions=(
            "Answer each question using only the final reading ledger. "
            "Cite the supporting span IDs for every decision."
        ),
        metadata={"file_id": file_id},
    )
    resp = executor(req)
    return dict(resp.answers)


def run_r0(
    passages: Sequence[Passage],
    questions: List[Dict[str, Any]],
    executor: CallExecutor,
    file_id: str,
) -> PatternResult:
    """R0: Whole file + questions in one single call (reference arm)."""
    ledger = Ledger()
    n = len(passages)
    calls = 0
    cutoff_reached = False
    cutoff_reason: Optional[str] = None
    answers: Dict[str, Dict[str, Any]] = {}
    passages_read = 0

    try:
        req = ModelCallRequest(
            role="r0_direct",
            pattern="R0",
            step=1,
            passages_loaded=list(passages),
            ledger=None,
            questions=questions,
            instructions=(
                "Read the entire file and answer all questions in one call. "
                "Cite supporting span IDs for every answer."
            ),
            metadata={"file_id": file_id},
        )
        calls += 1
        resp = executor(req)
        passages_read = n
        ledger.apply_step_update(resp.ledger_update, step=1)
        answers = dict(resp.answers)
    except BudgetCutoffSignal as exc:
        cutoff_reached = True
        cutoff_reason = exc.reason

    stop_passage = f"P{passages_read}" if passages_read > 0 else None
    coverage = (passages_read / n) if n > 0 else 1.0
    return PatternResult(
        pattern="R0",
        ledger=ledger,
        answers=answers,
        rewinds=[],
        passages_total=n,
        passages_read=passages_read,
        stop_passage=stop_passage,
        coverage=coverage,
        cutoff_reached=cutoff_reached,
        cutoff_reason=cutoff_reason,
        calls_made=calls,
    )


def run_r1(
    passages: Sequence[Passage],
    questions: List[Dict[str, Any]],
    executor: CallExecutor,
    file_id: str,
) -> PatternResult:
    """R1: Whole file with self-check, then ledger-only answer call."""
    ledger = Ledger()
    n = len(passages)
    calls = 0
    cutoff_reached = False
    cutoff_reason: Optional[str] = None
    passages_read = 0
    answers: Dict[str, Dict[str, Any]] = {}

    try:
        read_req = ModelCallRequest(
            role="read",
            pattern="R1",
            step=1,
            passages_loaded=list(passages),
            ledger=ledger.copy(),
            questions=None,
            instructions=(
                "Read the full file in order from P1 to Pn. Record claims with "
                "span IDs, revisit earlier passages in light of later ones, and "
                "log revisions or 'considered, no change' records."
            ),
            metadata={"file_id": file_id},
        )
        calls += 1
        read_resp = executor(read_req)
        passages_read = n
        ledger.apply_step_update(read_resp.ledger_update, step=1)

        check_req = ModelCallRequest(
            role="self_check",
            pattern="R1",
            step=2,
            passages_loaded=[],
            ledger=ledger.copy(),
            questions=None,
            instructions=(
                "Self-check your ledger before finishing. Verify that every real "
                "late qualifier is reflected and that lookalikes did not trigger "
                "false revisions."
            ),
            metadata={"file_id": file_id},
        )
        calls += 1
        check_resp = executor(check_req)
        ledger.apply_step_update(check_resp.ledger_update, step=2)

        calls += 1
        answers = _run_answer_call(
            pattern="R1",
            ledger=ledger,
            questions=questions,
            executor=executor,
            step=3,
            file_id=file_id,
        )
    except BudgetCutoffSignal as exc:
        cutoff_reached = True
        cutoff_reason = exc.reason

    stop_passage = f"P{passages_read}" if passages_read > 0 else None
    coverage = (passages_read / n) if n > 0 else 1.0
    return PatternResult(
        pattern="R1",
        ledger=ledger,
        answers=answers,
        rewinds=[],
        passages_total=n,
        passages_read=passages_read,
        stop_passage=stop_passage,
        coverage=coverage,
        cutoff_reached=cutoff_reached,
        cutoff_reason=cutoff_reason,
        calls_made=calls,
    )


def run_r8(
    passages: Sequence[Passage],
    questions: List[Dict[str, Any]],
    executor: CallExecutor,
    file_id: str,
) -> PatternResult:
    """R8: Forward reading with reader-chosen rewind (allowance matched to R5)."""
    ledger = Ledger()
    n = len(passages)
    by_span = {p.span_id: p for p in passages}
    remaining_budget = rewind_allowance(n)
    rewinds: List[RewindEvent] = []
    calls = 0
    passages_read = 0
    cutoff_reached = False
    cutoff_reason: Optional[str] = None
    answers: Dict[str, Dict[str, Any]] = {}

    try:
        for passage in passages:
            step = passage.index
            read_req = ModelCallRequest(
                role="read",
                pattern="R8",
                step=step,
                passages_loaded=[passage],
                ledger=ledger.copy(),
                questions=None,
                instructions=(
                    f"Read {passage.span_id}. Update your ledger. If this passage "
                    f"may qualify an earlier passage, you may request earlier span "
                    f"IDs to reopen (remaining rewind budget: {remaining_budget})."
                ),
                remaining_rewind_budget=remaining_budget,
                metadata={"file_id": file_id, "current_span": passage.span_id},
            )
            calls += 1
            read_resp = executor(read_req)
            passages_read = step
            ledger.apply_step_update(read_resp.ledger_update, step=step)

            if read_resp.rewind_request and remaining_budget > 0 and step > 1:
                valid_targets: List[str] = []
                for sid in read_resp.rewind_request:
                    if sid in by_span and by_span[sid].index < step and sid not in valid_targets:
                        valid_targets.append(sid)
                    if len(valid_targets) >= remaining_budget:
                        break

                if valid_targets:
                    reopened = [by_span[sid] for sid in valid_targets]
                    rewind_req = ModelCallRequest(
                        role="rewind",
                        pattern="R8",
                        step=step,
                        passages_loaded=[*reopened, passage],
                        ledger=ledger.copy(),
                        questions=None,
                        instructions=(
                            f"Compare reopened earlier span(s) {valid_targets} with "
                            f"{passage.span_id}. Record a revision if the earlier "
                            f"reading changes, or 'considered, no change' if it stands."
                        ),
                        remaining_rewind_budget=remaining_budget - len(valid_targets),
                        metadata={
                            "file_id": file_id,
                            "current_span": passage.span_id,
                            "reopened_spans": list(valid_targets),
                        },
                    )
                    calls += 1
                    rewind_resp = executor(rewind_req)
                    ledger.apply_step_update(rewind_resp.ledger_update, step=step)
                    remaining_budget -= len(valid_targets)
                    rewinds.append(
                        RewindEvent(
                            step=step,
                            current_span=passage.span_id,
                            target_spans=valid_targets,
                            span_count=len(valid_targets),
                            reason=read_resp.rewind_reason or "reader_chosen",
                        )
                    )

        calls += 1
        answers = _run_answer_call(
            pattern="R8",
            ledger=ledger,
            questions=questions,
            executor=executor,
            step=n + 1,
            file_id=file_id,
        )
    except BudgetCutoffSignal as exc:
        cutoff_reached = True
        cutoff_reason = exc.reason

    stop_passage = f"P{passages_read}" if passages_read > 0 else None
    coverage = (passages_read / n) if n > 0 else 1.0
    return PatternResult(
        pattern="R8",
        ledger=ledger,
        answers=answers,
        rewinds=rewinds,
        passages_total=n,
        passages_read=passages_read,
        stop_passage=stop_passage,
        coverage=coverage,
        cutoff_reached=cutoff_reached,
        cutoff_reason=cutoff_reason,
        calls_made=calls,
    )


def run_r7(
    passages: Sequence[Passage],
    questions: List[Dict[str, Any]],
    executor: CallExecutor,
    file_id: str,
    r8_schedule: RewindSchedule,
    seed: int,
    repeat_index: int = 0,
) -> PatternResult:
    """R7: Seeded uniform rewind replaying R8's count, step positions, and span lengths."""
    ledger = Ledger()
    n = len(passages)
    by_span = {p.span_id: p for p in passages}
    rng = derive_r7_rng(seed=seed, file_id=file_id, repeat_index=repeat_index)
    rewinds: List[RewindEvent] = []
    calls = 0
    passages_read = 0
    cutoff_reached = False
    cutoff_reason: Optional[str] = None
    answers: Dict[str, Dict[str, Any]] = {}

    try:
        for passage in passages:
            step = passage.index
            read_req = ModelCallRequest(
                role="read",
                pattern="R7",
                step=step,
                passages_loaded=[passage],
                ledger=ledger.copy(),
                questions=None,
                instructions=(
                    f"Read {passage.span_id} and update your ledger. Do not request "
                    "rewinds; scheduled rewinds are supplied automatically."
                ),
                remaining_rewind_budget=0,
                metadata={"file_id": file_id, "current_span": passage.span_id},
            )
            calls += 1
            read_resp = executor(read_req)
            passages_read = step
            ledger.apply_step_update(read_resp.ledger_update, step=step)

            for slot in r8_schedule.slots_at_step(step):
                drawn_spans = sample_uniform_earlier_spans(
                    step=step,
                    span_count=slot.span_count,
                    rng=rng,
                )
                if not drawn_spans:
                    continue
                reopened = [by_span[sid] for sid in drawn_spans]
                rewind_req = ModelCallRequest(
                    role="rewind",
                    pattern="R7",
                    step=step,
                    passages_loaded=[*reopened, passage],
                    ledger=ledger.copy(),
                    questions=None,
                    instructions=(
                        f"Compare scheduled earlier span(s) {drawn_spans} with "
                        f"{passage.span_id}. Record a revision if the earlier "
                        "reading changes, or 'considered, no change' if it stands."
                    ),
                    remaining_rewind_budget=0,
                    metadata={
                        "file_id": file_id,
                        "current_span": passage.span_id,
                        "reopened_spans": list(drawn_spans),
                    },
                )
                calls += 1
                rewind_resp = executor(rewind_req)
                ledger.apply_step_update(rewind_resp.ledger_update, step=step)
                rewinds.append(
                    RewindEvent(
                        step=step,
                        current_span=passage.span_id,
                        target_spans=drawn_spans,
                        span_count=len(drawn_spans),
                        reason="scheduled_uniform",
                    )
                )

        calls += 1
        answers = _run_answer_call(
            pattern="R7",
            ledger=ledger,
            questions=questions,
            executor=executor,
            step=n + 1,
            file_id=file_id,
        )
    except BudgetCutoffSignal as exc:
        cutoff_reached = True
        cutoff_reason = exc.reason

    stop_passage = f"P{passages_read}" if passages_read > 0 else None
    coverage = (passages_read / n) if n > 0 else 1.0
    return PatternResult(
        pattern="R7",
        ledger=ledger,
        answers=answers,
        rewinds=rewinds,
        passages_total=n,
        passages_read=passages_read,
        stop_passage=stop_passage,
        coverage=coverage,
        cutoff_reached=cutoff_reached,
        cutoff_reason=cutoff_reason,
        calls_made=calls,
    )
