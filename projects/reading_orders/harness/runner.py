"""Runner, ModelAdapter protocol, offline MockModelAdapter, budget ceilings,
SHA-256 freeze verification, and JSONL receipt writer.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Protocol, Sequence, Set

from .ledger import OUTCOME_NO_CHANGE, OUTCOME_REVISED
from .passages import Passage
from .patterns import (
    BudgetCutoffSignal,
    ModelCallRequest,
    ModelCallResponse,
    PatternResult,
    RewindSchedule,
    run_r0,
    run_r1,
    run_r7,
    run_r8,
)


def estimate_tokens(text: str) -> int:
    """Deterministic lightweight token estimator (stdlib-only)."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def compute_file_sha256(path: Path) -> str:
    """Compute SHA-256 hex digest of a file on disk."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class FreezeMismatchError(RuntimeError):
    """Raised when a frozen file is missing or its SHA-256 hash does not match."""


@dataclass(frozen=True)
class FreezeManifest:
    """Pinned freeze specification verified before any run starts."""

    protocol_version: str
    model_id: str
    token_ceiling: int
    search_ceiling: int
    seed_r7: int
    file_hashes: Dict[str, str]
    freeze_id: str = "unfrozen-dev"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "freeze_id": self.freeze_id,
            "protocol_version": self.protocol_version,
            "model_id": self.model_id,
            "token_ceiling": self.token_ceiling,
            "search_ceiling": self.search_ceiling,
            "seed_r7": self.seed_r7,
            "file_hashes": dict(self.file_hashes),
        }

    def manifest_sha256(self) -> str:
        payload = json.dumps(self.to_dict(), sort_keys=True).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "FreezeManifest":
        return cls(
            freeze_id=str(data.get("freeze_id", "unfrozen-dev")),
            protocol_version=str(data["protocol_version"]),
            model_id=str(data["model_id"]),
            token_ceiling=int(data["token_ceiling"]),
            search_ceiling=int(data["search_ceiling"]),
            seed_r7=int(data.get("seed_r7", 0)),
            file_hashes={str(k): str(v) for k, v in data.get("file_hashes", {}).items()},
        )

    @classmethod
    def from_json_file(cls, path: Path) -> "FreezeManifest":
        with path.open("r", encoding="utf-8") as fh:
            return cls.from_dict(json.load(fh))


@dataclass(frozen=True)
class FreezeVerificationResult:
    """Outcome of verifying a FreezeManifest against files on disk."""

    ok: bool
    checked_files: int
    mismatches: List[str]
    manifest_sha256: str


def verify_freeze_manifest(
    manifest: FreezeManifest,
    base_dir: Path,
) -> FreezeVerificationResult:
    """Recompute SHA-256 for every file in manifest and raise on any mismatch."""
    mismatches: List[str] = []
    for rel_path, expected_hash in sorted(manifest.file_hashes.items()):
        target = Path(rel_path)
        if not target.is_absolute():
            target = base_dir / rel_path
        if not target.is_file():
            mismatches.append(f"MISSING: {rel_path}")
            continue
        actual_hash = compute_file_sha256(target)
        if actual_hash.lower() != expected_hash.lower():
            mismatches.append(
                f"MISMATCH: {rel_path} expected={expected_hash} actual={actual_hash}"
            )
    result = FreezeVerificationResult(
        ok=(len(mismatches) == 0),
        checked_files=len(manifest.file_hashes),
        mismatches=mismatches,
        manifest_sha256=manifest.manifest_sha256(),
    )
    if not result.ok:
        raise FreezeMismatchError(
            "Freeze verification failed:\n" + "\n".join(mismatches)
        )
    return result


class ModelAdapter(Protocol):
    """Pluggable interface for any model backend (offline mock or live API)."""

    model_id: str

    def call(self, request: ModelCallRequest) -> ModelCallResponse:
        ...


@dataclass
class RunBudget:
    """Per-file token and search ceilings."""

    token_ceiling: int
    search_ceiling: int = 0


class BudgetTracker:
    """Tracks new vs repeated text tokens, output tokens, and searches."""

    def __init__(self, budget: RunBudget) -> None:
        self.budget = budget
        self.seen_spans: Set[str] = set()
        self.tokens_new_text: int = 0
        self.tokens_repeated_text: int = 0
        self.tokens_other_input: int = 0
        self.tokens_output: int = 0
        self.searches_used: int = 0

    @property
    def total_tokens(self) -> int:
        return (
            self.tokens_new_text
            + self.tokens_repeated_text
            + self.tokens_other_input
            + self.tokens_output
        )

    def _passage_token_split(self, passages: Sequence[Passage]) -> tuple[int, int]:
        new_toks = 0
        rep_toks = 0
        for p in passages:
            toks = estimate_tokens(p.text)
            if p.span_id in self.seen_spans:
                rep_toks += toks
            else:
                new_toks += toks
        return new_toks, rep_toks

    def execute(
        self,
        adapter: ModelAdapter,
        request: ModelCallRequest,
    ) -> ModelCallResponse:
        """Run one model call while enforcing token and search ceilings."""
        new_toks, rep_toks = self._passage_token_split(request.passages_loaded)
        other_parts = [request.instructions]
        if request.ledger is not None:
            other_parts.append(request.ledger.to_prompt_json())
        if request.questions is not None:
            other_parts.append(json.dumps(request.questions, sort_keys=True))
        est_other = estimate_tokens("\n".join(other_parts))
        est_input = new_toks + rep_toks + est_other

        if self.total_tokens + est_input > self.budget.token_ceiling:
            raise BudgetCutoffSignal(reason="token_ceiling", step=request.step)

        response = adapter.call(request)

        # Prefer adapter-reported token counts when provided, while keeping
        # new vs repeated passage breakdown deterministic.
        reported_in = response.input_tokens if response.input_tokens > 0 else est_input
        other_in = max(0, reported_in - (new_toks + rep_toks))
        out_toks = (
            response.output_tokens
            if response.output_tokens > 0
            else estimate_tokens(response.raw_text or json.dumps(response.ledger_update))
        )

        if self.total_tokens + new_toks + rep_toks + other_in + out_toks > self.budget.token_ceiling:
            self.tokens_new_text += new_toks
            self.tokens_repeated_text += rep_toks
            self.tokens_other_input += other_in
            self.tokens_output += out_toks
            for p in request.passages_loaded:
                self.seen_spans.add(p.span_id)
            raise BudgetCutoffSignal(reason="token_ceiling", step=request.step)

        if self.searches_used + response.searches_used > self.budget.search_ceiling:
            self.searches_used += response.searches_used
            raise BudgetCutoffSignal(reason="search_ceiling", step=request.step)

        self.tokens_new_text += new_toks
        self.tokens_repeated_text += rep_toks
        self.tokens_other_input += other_in
        self.tokens_output += out_toks
        self.searches_used += response.searches_used
        for p in request.passages_loaded:
            self.seen_spans.add(p.span_id)
        return response

    def to_dict(self) -> Dict[str, int]:
        return {
            "tokens_new_text": self.tokens_new_text,
            "tokens_repeated_text": self.tokens_repeated_text,
            "tokens_other_input": self.tokens_other_input,
            "tokens_output": self.tokens_output,
            "total_tokens": self.total_tokens,
            "searches_used": self.searches_used,
            "token_ceiling": self.budget.token_ceiling,
            "search_ceiling": self.budget.search_ceiling,
        }


_SPAN_REF_RE = re.compile(r"\bP(\d+)\b")


class MockModelAdapter:
    """Deterministic zero-cost offline ModelAdapter for unit and end-to-end tests.

    Supports scripted rewind triggers, scripted ledger updates, scripted answers,
    and simulated search counts so tests can verify R0/R1/R7/R8, rewind replay,
    ceilings, and scoring without any network or API calls.
    """

    def __init__(
        self,
        model_id: str = "mock-offline-v1",
        rewind_triggers: Optional[Dict[str, List[str]]] = None,
        revisions_on_rewind: Optional[Dict[tuple[str, str], Dict[str, Any]]] = None,
        answers_by_pattern: Optional[Dict[str, Dict[str, Dict[str, Any]]]] = None,
        default_answers: Optional[Dict[str, Dict[str, Any]]] = None,
        searches_per_read: int = 0,
        tokens_per_call_overhead: int = 0,
        custom_handler: Optional[Callable[[ModelCallRequest], ModelCallResponse]] = None,
    ) -> None:
        self.model_id = model_id
        self.rewind_triggers = dict(rewind_triggers or {})
        self.revisions_on_rewind = dict(revisions_on_rewind or {})
        self.answers_by_pattern = dict(answers_by_pattern or {})
        self.default_answers = dict(default_answers or {})
        self.searches_per_read = searches_per_read
        self.tokens_per_call_overhead = tokens_per_call_overhead
        self.custom_handler = custom_handler
        self.call_history: List[ModelCallRequest] = []

    def call(self, request: ModelCallRequest) -> ModelCallResponse:
        self.call_history.append(request)
        if self.custom_handler is not None:
            return self.custom_handler(request)

        input_parts = [request.instructions]
        for p in request.passages_loaded:
            input_parts.append(p.format_tagged())
        if request.ledger is not None:
            input_parts.append(request.ledger.to_prompt_json())
        if request.questions is not None:
            input_parts.append(json.dumps(request.questions, sort_keys=True))
        in_toks = estimate_tokens("\n".join(input_parts)) + self.tokens_per_call_overhead

        if request.role == "r0_direct":
            answers = self._resolve_answers(request)
            out_toks = max(16, estimate_tokens(json.dumps(answers, sort_keys=True)))
            return ModelCallResponse(
                answers=answers,
                input_tokens=in_toks,
                output_tokens=out_toks,
                searches_used=self.searches_per_read,
            )

        if request.role == "read":
            claims = []
            for p in request.passages_loaded:
                first_line = p.text.splitlines()[0][:120]
                claims.append(
                    {
                        "claim_id": f"claim_{p.span_id}",
                        "statement": first_line,
                        "span_ids": [p.span_id],
                        "status": "active",
                    }
                )
            rewind_req: List[str] = []
            rewind_reason = ""
            if request.pattern == "R8" and request.passages_loaded:
                current = request.passages_loaded[-1]
                if current.span_id in self.rewind_triggers:
                    rewind_req = list(self.rewind_triggers[current.span_id])
                    rewind_reason = f"scripted_trigger_at_{current.span_id}"
                else:
                    # Deterministic heuristic: if text explicitly cites an earlier P<k>, reopen it.
                    for m in _SPAN_REF_RE.finditer(current.text):
                        idx = int(m.group(1))
                        if 1 <= idx < current.index:
                            sid = f"P{idx}"
                            if sid not in rewind_req:
                                rewind_req.append(sid)
                    if rewind_req:
                        rewind_reason = f"explicit_ref_at_{current.span_id}"

            update: Dict[str, Any] = {"claims": claims}
            out_toks = max(12, estimate_tokens(json.dumps(update, sort_keys=True)))
            return ModelCallResponse(
                ledger_update=update,
                rewind_request=rewind_req,
                rewind_reason=rewind_reason,
                input_tokens=in_toks,
                output_tokens=out_toks,
                searches_used=self.searches_per_read,
            )

        if request.role == "self_check":
            update = {}
            return ModelCallResponse(
                ledger_update=update,
                input_tokens=in_toks,
                output_tokens=16,
                searches_used=0,
            )

        if request.role == "rewind":
            current_span = str(request.metadata.get("current_span", ""))
            reopened = list(request.metadata.get("reopened_spans", []))
            revisions: List[Dict[str, Any]] = []
            for earlier in reopened:
                pair = (earlier, current_span)
                if pair in self.revisions_on_rewind:
                    spec = self.revisions_on_rewind[pair]
                    revisions.append(
                        {
                            "claim_id": spec.get("claim_id", f"claim_{earlier}"),
                            "old_reading": spec.get("old_reading", "initial"),
                            "new_reading": spec.get("new_reading", "revised"),
                            "earlier_span": earlier,
                            "later_span": current_span,
                            "outcome": spec.get("outcome", OUTCOME_REVISED),
                            "reason": spec.get("reason", "scripted_comparison"),
                        }
                    )
                else:
                    revisions.append(
                        {
                            "claim_id": f"claim_{earlier}",
                            "old_reading": f"reading_at_{earlier}",
                            "new_reading": f"reading_at_{earlier}",
                            "earlier_span": earlier,
                            "later_span": current_span,
                            "outcome": OUTCOME_NO_CHANGE,
                            "reason": "no_applicable_change",
                        }
                    )
            update = {"revisions": revisions}
            out_toks = max(16, estimate_tokens(json.dumps(update, sort_keys=True)))
            return ModelCallResponse(
                ledger_update=update,
                input_tokens=in_toks,
                output_tokens=out_toks,
                searches_used=0,
            )

        if request.role == "answer":
            answers = self._resolve_answers(request)
            out_toks = max(16, estimate_tokens(json.dumps(answers, sort_keys=True)))
            return ModelCallResponse(
                answers=answers,
                input_tokens=in_toks,
                output_tokens=out_toks,
                searches_used=0,
            )

        raise ValueError(f"Unknown call role: {request.role!r}")

    def _resolve_answers(self, request: ModelCallRequest) -> Dict[str, Dict[str, Any]]:
        if request.pattern in self.answers_by_pattern:
            return dict(self.answers_by_pattern[request.pattern])
        if self.default_answers:
            return dict(self.default_answers)
        answers: Dict[str, Dict[str, Any]] = {}
        revised_spans = set()
        if request.ledger is not None:
            for r in request.ledger.revised_records():
                revised_spans.add((r.earlier_span, r.later_span))
        for q in request.questions or []:
            did = str(q["decision_id"])
            cited: List[str] = []
            if request.ledger is not None:
                for c in request.ledger.claims.values():
                    cited.extend(c.span_ids[:1])
            answers[did] = {
                "reading": "revised" if revised_spans else "unchanged",
                "cited_spans": sorted(set(cited))[:2],
            }
        return answers


def write_receipt_jsonl(path: Path, record: Dict[str, Any]) -> None:
    """Append a single run receipt as one compact JSON line."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True) + "\n")


def read_receipts_jsonl(path: Path) -> List[Dict[str, Any]]:
    """Read all JSONL receipts from a file."""
    records: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if stripped:
                records.append(json.loads(stripped))
    return records


class ReadingOrderRunner:
    """Executes reading patterns with freeze verification, budgets, and receipts."""

    def __init__(
        self,
        adapter: ModelAdapter,
        budget: RunBudget,
        freeze_manifest: Optional[FreezeManifest] = None,
        base_dir: Optional[Path] = None,
        receipt_path: Optional[Path] = None,
    ) -> None:
        self.adapter = adapter
        self.budget = budget
        self.freeze_manifest = freeze_manifest
        self.base_dir = base_dir or Path.cwd()
        self.receipt_path = receipt_path

    def verify_freeze(self) -> Optional[FreezeVerificationResult]:
        if self.freeze_manifest is None:
            return None
        return verify_freeze_manifest(self.freeze_manifest, self.base_dir)

    def run_pattern(
        self,
        pattern: str,
        file_id: str,
        passages: Sequence[Passage],
        questions: List[Dict[str, Any]],
        repeat_index: int = 0,
        r8_schedule: Optional[RewindSchedule] = None,
        seed_r7: int = 42,
    ) -> Dict[str, Any]:
        """Verify freeze (if set), execute one pattern on one file, and write receipt."""
        freeze_res = self.verify_freeze()
        tracker = BudgetTracker(self.budget)

        def executor(req: ModelCallRequest) -> ModelCallResponse:
            return tracker.execute(self.adapter, req)

        t0 = time.monotonic()
        if pattern == "R0":
            result = run_r0(passages, questions, executor, file_id=file_id)
        elif pattern == "R1":
            result = run_r1(passages, questions, executor, file_id=file_id)
        elif pattern == "R8":
            result = run_r8(passages, questions, executor, file_id=file_id)
        elif pattern == "R7":
            if r8_schedule is None:
                raise ValueError("R7 requires an r8_schedule extracted from an R8 run")
            result = run_r7(
                passages=passages,
                questions=questions,
                executor=executor,
                file_id=file_id,
                r8_schedule=r8_schedule,
                seed=seed_r7,
                repeat_index=repeat_index,
            )
        else:
            raise ValueError(f"Unsupported pattern: {pattern!r}")
        elapsed = time.monotonic() - t0

        record = self._build_receipt(
            result=result,
            file_id=file_id,
            repeat_index=repeat_index,
            tracker=tracker,
            elapsed_seconds=elapsed,
            freeze_sha256=freeze_res.manifest_sha256 if freeze_res else None,
        )
        if self.receipt_path is not None:
            write_receipt_jsonl(self.receipt_path, record)
        return record

    def _build_receipt(
        self,
        result: PatternResult,
        file_id: str,
        repeat_index: int,
        tracker: BudgetTracker,
        elapsed_seconds: float,
        freeze_sha256: Optional[str],
    ) -> Dict[str, Any]:
        return {
            "run_id": f"{result.pattern}__{file_id}__rep{repeat_index}",
            "pattern": result.pattern,
            "file_id": file_id,
            "repeat_index": repeat_index,
            "model_id": self.adapter.model_id,
            "freeze_sha256": freeze_sha256,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "elapsed_seconds": round(elapsed_seconds, 6),
            "calls_made": result.calls_made,
            "passages_total": result.passages_total,
            "passages_read": result.passages_read,
            "stop_passage": result.stop_passage,
            "coverage": round(result.coverage, 6),
            "cutoff_reached": result.cutoff_reached,
            "cutoff_reason": result.cutoff_reason,
            "budget": tracker.to_dict(),
            "rewinds": [r.to_dict() for r in result.rewinds],
            "ledger": result.ledger.to_dict(),
            "answers": result.answers,
        }
