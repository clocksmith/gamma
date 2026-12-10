"""Structured claim and revision ledger for reading-order runs.

Per STUDY_PROTOCOL.md, after each step a reader updates a ledger holding:
- active claims about the file, each with span IDs;
- a revision log naming claim_id, old_reading, new_reading, earlier_span,
  and later_span, plus explicit "considered, no change" records.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

OUTCOME_REVISED = "revised"
OUTCOME_NO_CHANGE = "considered, no change"
VALID_OUTCOMES = (OUTCOME_REVISED, OUTCOME_NO_CHANGE)


@dataclass
class Claim:
    """A single claim held by the reader about the file."""

    claim_id: str
    statement: str
    span_ids: List[str] = field(default_factory=list)
    status: str = "active"
    confidence: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "claim_id": self.claim_id,
            "statement": self.statement,
            "span_ids": list(self.span_ids),
            "status": self.status,
        }
        if self.confidence is not None:
            data["confidence"] = self.confidence
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Claim":
        return cls(
            claim_id=str(data["claim_id"]),
            statement=str(data["statement"]),
            span_ids=[str(s) for s in data.get("span_ids", [])],
            status=str(data.get("status", "active")),
            confidence=data.get("confidence"),
        )


@dataclass
class RevisionRecord:
    """A logged revision or explicit 'considered, no change' evaluation."""

    claim_id: str
    old_reading: str
    new_reading: str
    earlier_span: str
    later_span: str
    step: int
    outcome: str = OUTCOME_REVISED
    reason: str = ""

    def __post_init__(self) -> None:
        if self.outcome not in VALID_OUTCOMES:
            raise ValueError(
                f"Invalid revision outcome {self.outcome!r}; "
                f"expected one of {VALID_OUTCOMES}"
            )
        if not self.claim_id:
            raise ValueError("claim_id must be non-empty")
        if not self.earlier_span or not self.later_span:
            raise ValueError("earlier_span and later_span must be non-empty")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "old_reading": self.old_reading,
            "new_reading": self.new_reading,
            "earlier_span": self.earlier_span,
            "later_span": self.later_span,
            "step": self.step,
            "outcome": self.outcome,
            "reason": self.reason,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RevisionRecord":
        return cls(
            claim_id=str(data["claim_id"]),
            old_reading=str(data["old_reading"]),
            new_reading=str(data["new_reading"]),
            earlier_span=str(data["earlier_span"]),
            later_span=str(data["later_span"]),
            step=int(data.get("step", 0)),
            outcome=str(data.get("outcome", OUTCOME_REVISED)),
            reason=str(data.get("reason", "")),
        )


class Ledger:
    """Structured reading ledger tracking claims and revisions across steps."""

    def __init__(
        self,
        claims: Optional[Dict[str, Claim]] = None,
        revisions: Optional[List[RevisionRecord]] = None,
    ) -> None:
        self.claims: Dict[str, Claim] = dict(claims) if claims else {}
        self.revisions: List[RevisionRecord] = list(revisions) if revisions else []

    def upsert_claim(
        self,
        claim_id: str,
        statement: str,
        span_ids: Sequence[str],
        status: str = "active",
        confidence: Optional[str] = None,
    ) -> Claim:
        """Insert or update a claim in the ledger."""
        existing = self.claims.get(claim_id)
        merged_spans: List[str] = []
        if existing is not None:
            for s in existing.span_ids:
                if s not in merged_spans:
                    merged_spans.append(s)
        for s in span_ids:
            s_str = str(s)
            if s_str not in merged_spans:
                merged_spans.append(s_str)
        claim = Claim(
            claim_id=claim_id,
            statement=statement,
            span_ids=merged_spans,
            status=status,
            confidence=confidence,
        )
        self.claims[claim_id] = claim
        return claim

    def record_revision(
        self,
        claim_id: str,
        old_reading: str,
        new_reading: str,
        earlier_span: str,
        later_span: str,
        step: int,
        reason: str = "",
    ) -> RevisionRecord:
        """Record a substantive revision to an earlier reading and update the claim."""
        rec = RevisionRecord(
            claim_id=claim_id,
            old_reading=old_reading,
            new_reading=new_reading,
            earlier_span=earlier_span,
            later_span=later_span,
            step=step,
            outcome=OUTCOME_REVISED,
            reason=reason,
        )
        self.revisions.append(rec)
        self.upsert_claim(
            claim_id=claim_id,
            statement=new_reading,
            span_ids=[earlier_span, later_span],
            status="revised",
        )
        return rec

    def record_no_change(
        self,
        claim_id: str,
        current_reading: str,
        earlier_span: str,
        later_span: str,
        step: int,
        reason: str = "",
    ) -> RevisionRecord:
        """Record an explicit 'considered, no change' evaluation."""
        rec = RevisionRecord(
            claim_id=claim_id,
            old_reading=current_reading,
            new_reading=current_reading,
            earlier_span=earlier_span,
            later_span=later_span,
            step=step,
            outcome=OUTCOME_NO_CHANGE,
            reason=reason,
        )
        self.revisions.append(rec)
        if claim_id in self.claims:
            for s in (earlier_span, later_span):
                if s not in self.claims[claim_id].span_ids:
                    self.claims[claim_id].span_ids.append(s)
        return rec

    def apply_step_update(self, update: Optional[Dict[str, Any]], step: int) -> None:
        """Apply a model call's structured ledger update dictionary."""
        if not update:
            return
        for c in update.get("claims", []):
            self.upsert_claim(
                claim_id=str(c["claim_id"]),
                statement=str(c["statement"]),
                span_ids=c.get("span_ids", []),
                status=str(c.get("status", "active")),
                confidence=c.get("confidence"),
            )
        for r in update.get("revisions", []):
            outcome = str(r.get("outcome", OUTCOME_REVISED))
            if outcome == OUTCOME_NO_CHANGE:
                self.record_no_change(
                    claim_id=str(r["claim_id"]),
                    current_reading=str(r.get("old_reading", r.get("new_reading", ""))),
                    earlier_span=str(r["earlier_span"]),
                    later_span=str(r["later_span"]),
                    step=step,
                    reason=str(r.get("reason", "")),
                )
            else:
                self.record_revision(
                    claim_id=str(r["claim_id"]),
                    old_reading=str(r["old_reading"]),
                    new_reading=str(r["new_reading"]),
                    earlier_span=str(r["earlier_span"]),
                    later_span=str(r["later_span"]),
                    step=step,
                    reason=str(r.get("reason", "")),
                )
        for nc in update.get("no_change", []):
            self.record_no_change(
                claim_id=str(nc["claim_id"]),
                current_reading=str(nc.get("current_reading", nc.get("old_reading", ""))),
                earlier_span=str(nc["earlier_span"]),
                later_span=str(nc["later_span"]),
                step=step,
                reason=str(nc.get("reason", "")),
            )

    def revised_records(self) -> List[RevisionRecord]:
        return [r for r in self.revisions if r.outcome == OUTCOME_REVISED]

    def no_change_records(self) -> List[RevisionRecord]:
        return [r for r in self.revisions if r.outcome == OUTCOME_NO_CHANGE]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "claims": [c.to_dict() for c in self.claims.values()],
            "revisions": [r.to_dict() for r in self.revisions],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Ledger":
        claims: Dict[str, Claim] = {}
        for c in data.get("claims", []):
            claim = Claim.from_dict(c)
            claims[claim.claim_id] = claim
        revisions = [RevisionRecord.from_dict(r) for r in data.get("revisions", [])]
        return cls(claims=claims, revisions=revisions)

    def to_prompt_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, sort_keys=True)

    def copy(self) -> "Ledger":
        return Ledger.from_dict(self.to_dict())
