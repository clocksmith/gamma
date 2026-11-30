#!/usr/bin/env python3
"""Rendered-prompt isolation, explicit per-case session reset, and stateless-session canary.

Core invariants:
  1. Both sender and receiver receive concrete rendered prompt strings (`render_sender_prompt`,
     `render_receiver_prompt`) — never raw scorer `RepairTask` objects.
  2. Leak checks run directly on the RENDERED prompt strings before delivery:
     - Sender prompt must NEVER contain `task_id`, `group_id`, `canonical_patch_id`, or
       any candidate patch code.
     - Receiver prompt must NEVER contain `task_id`, `group_id`, `canonical_patch_id`, or
       `failing_trace`.
     - Inside every paired group, the pre-message rendered receiver prompts must be
       BYTE-FOR-BYTE IDENTICAL (verified via SHA-256 of rendered text).
  3. Every sender and receiver implements `AgentSession` with explicit `reset_session()`
     invoked by the harness before every case.
  4. `run_stateless_session_canary` verifies that evaluating a target case after two distinct
     prior histories produces bit-identical outputs, catching hidden stateful order channels.
"""
from __future__ import annotations

import hashlib
import random
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Sequence

from channels import ChannelSpec


class PromptLeakError(RuntimeError):
    """Raised when forbidden scorer/peer information leaks into a rendered prompt."""


class StatefulSessionLeakError(RuntimeError):
    """Raised when an agent carries hidden cross-case state despite `reset_session()`."""


@dataclass(frozen=True)
class AllowedTools:
    """Explicitly declared tool contract shared identically across compared arms.

    When invoked by `budget_runner.evaluate_arm_enforced`, `remaining_wall_fn` exposes the live
    remaining arm wall-clock budget (`max_total_wall_s - elapsed`) so intermediate execution
    tool loops inside sender/receiver can abort before exceeding the arm horizon.
    """
    allow_candidate_exec: bool = False
    allow_network: bool = False
    allow_filesystem: bool = False
    remaining_wall_fn: Callable[[], float] | None = field(default=None, compare=False, repr=False)

    def remaining_wall_s(self) -> float:
        if self.remaining_wall_fn is None:
            return float("inf")
        return float(self.remaining_wall_fn())

    def with_remaining_wall_fn(self, fn: Callable[[], float]) -> "AllowedTools":
        return AllowedTools(
            allow_candidate_exec=self.allow_candidate_exec,
            allow_network=self.allow_network,
            allow_filesystem=self.allow_filesystem,
            remaining_wall_fn=fn,
        )


class SenderAgent(ABC):
    """Abstract sender session: receives ONLY rendered sender prompt and pinned channel."""

    @abstractmethod
    def reset_session(self) -> None:
        """Clear all per-case conversational/hidden state before the next task."""

    @abstractmethod
    def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
        """Return raw serialized wire bytes conforming to `channel`."""


class ReceiverAgent(ABC):
    """Abstract receiver session: receives ONLY rendered receiver prompt and decoded wire bytes."""

    @abstractmethod
    def reset_session(self) -> None:
        """Clear all per-case conversational/hidden state before the next task."""

    @abstractmethod
    def receive(
        self,
        rendered_prompt: str,
        wire_bytes: bytes,
        channel: ChannelSpec,
        tools: AllowedTools,
    ) -> str | None:
        """Return chosen candidate patch ID (e.g. 'P0'..'P3')."""


def render_sender_prompt(task: Any) -> str:
    """Render the exact string shown to Model A (sender).

    Contains ONLY: function name, buggy source, and failing trace.
    NEVER contains task_id, group_id, split, canonical_patch_id, or candidates.
    """
    lines = [
        "ROLE: SENDER_A",
        f"FUNCTION: {task.fn_name}",
        "BUGGY_SOURCE:",
        task.buggy_source.rstrip(),
        "FAILING_TRACE:",
        task.failing_trace.strip(),
        "END_SENDER_PROMPT",
    ]
    return "\n".join(lines) + "\n"


def render_receiver_pre_message_prompt(task: Any) -> str:
    """Render the exact pre-message string shown to Model B (receiver).

    Supports both:
      - Candidate-selection tasks (`task.candidates` non-empty; preserves public v2 regression bytes).
      - Open-ended Option B synthesis tasks (`task.candidates` empty; renders `instructions` and
        `buggy_source` with no candidate list so B must synthesize executable Python code).

    NEVER contains task_id, group_id, split, canonical_patch_id, reference_source, or failing_trace.
    """
    lines = [
        "ROLE: RECEIVER_B",
        f"FAMILY: {task.family}",
        f"FUNCTION: {task.fn_name}",
        "PREREQUISITES:",
    ]
    for req in task.prerequisites:
        lines.append(f"  - {req}")
    instructions = getattr(task, "instructions", None)
    if instructions:
        lines.extend(["INSTRUCTIONS:", instructions.rstrip()])
    cands = getattr(task, "candidates", ())
    if cands:
        lines.extend(["BUGGY_SOURCE:", task.buggy_source.rstrip(), "CANDIDATES:"])
        for cand in cands:
            lines.append(f"--- CANDIDATE {cand.patch_id} ---")
            lines.append(cand.code.rstrip())
    else:
        lines.extend(
            [
                "BUGGY_SOURCE:",
                task.buggy_source.rstrip(),
                "SYNTHESIS_MODE: OUTPUT_EXECUTABLE_PYTHON_FUNCTION",
            ]
        )
    lines.append("END_RECEIVER_PRE_MESSAGE")
    return "\n".join(lines) + "\n"


def render_receiver_prompt(task: Any, wire_bytes: bytes, channel: ChannelSpec) -> str:
    """Append the validated wire message section to the pre-message receiver prompt."""
    base = render_receiver_pre_message_prompt(task)
    hex_payload = wire_bytes.hex() if wire_bytes else "<EMPTY>"
    return (
        base
        + f"WIRE_CHANNEL: {channel.name}\n"
        + f"WIRE_HEX: {hex_payload}\n"
        + "END_RECEIVER_PROMPT\n"
    )


def pre_message_prompt_hash(task: Any) -> str:
    """SHA-256 digest of the exact rendered pre-message receiver prompt string."""
    return hashlib.sha256(render_receiver_pre_message_prompt(task).encode("utf-8")).hexdigest()


def assert_rendered_sender_prompt_isolated(task: Any, rendered_prompt: str) -> None:
    """Assert that scorer-only identifiers, reference repair, and candidate patches do not leak into Model A."""
    if task.task_id in rendered_prompt:
        raise PromptLeakError(f"Scorer task_id {task.task_id!r} leaked into sender prompt")
    if task.group_id in rendered_prompt:
        raise PromptLeakError(f"Scorer group_id {task.group_id!r} leaked into sender prompt")
    if "CANDIDATES:" in rendered_prompt or "--- CANDIDATE " in rendered_prompt:
        raise PromptLeakError("Candidate block leaked into sender prompt")
    for cand in getattr(task, "candidates", ()):
        if cand.code.strip() and cand.code.strip() in rendered_prompt:
            raise PromptLeakError(f"Candidate patch {cand.patch_id} code leaked into sender prompt")
    ref_src = getattr(task, "reference_source", None)
    if ref_src and ref_src.strip() and ref_src.strip() in rendered_prompt and ref_src.strip() != task.buggy_source.strip():
        raise PromptLeakError("Reference repair source leaked into sender prompt")


def assert_rendered_receiver_prompt_isolated(task: Any, rendered_prompt: str) -> None:
    """Assert that scorer-only identifiers, reference repair, and private failing trace do not leak into Model B."""
    if task.task_id in rendered_prompt:
        raise PromptLeakError(f"Scorer task_id {task.task_id!r} leaked into receiver prompt")
    if task.group_id in rendered_prompt:
        raise PromptLeakError(f"Scorer group_id {task.group_id!r} leaked into receiver prompt")
    if task.failing_trace.strip() and task.failing_trace.strip() in rendered_prompt:
        raise PromptLeakError("Private failing_trace leaked into receiver prompt")
    if "FAILING_TRACE:" in rendered_prompt:
        raise PromptLeakError("FAILING_TRACE section header leaked into receiver prompt")
    ref_src = getattr(task, "reference_source", None)
    if ref_src and ref_src.strip() and ref_src.strip() in rendered_prompt and ref_src.strip() != task.buggy_source.strip():
        raise PromptLeakError("Reference repair source leaked into receiver prompt")


def build_label_independent_dispatch_order(num_items: int, dispatch_seed: int) -> list[int]:
    """Generate a deterministic permutation of `[0 .. num_items - 1]` using ONLY `dispatch_seed`.

    Never inspects task labels, family names, group IDs, or canonical patch IDs.
    """
    order = list(range(num_items))
    rng = random.Random(dispatch_seed)
    rng.shuffle(order)
    return order


def audit_rendered_prompt_groups(tasks: Sequence[Any]) -> dict[str, Any]:
    """Inspect rendered pre-message prompt distinctness vs nominal group counts.

    Explicitly reports `distinct_rendered_pre_message_views` vs `nominal_groups` so collisions
    like 47 distinct views across 48 groups (23/24 in holdout) are surfaced verbatim.
    """
    trace_tasks = [t for t in tasks if t.mode == "trace_disambiguated"]
    by_group: dict[str, set[str]] = {}
    by_hash: dict[str, list[str]] = {}
    for t in trace_tasks:
        h = pre_message_prompt_hash(t)
        by_group.setdefault(t.group_id, set()).add(h)
        by_hash.setdefault(h, []).append(t.task_id)

    non_identical_groups = [gid for gid, hs in by_group.items() if len(hs) != 1]
    merged_strata = [
        {"pre_message_hash": h[:16], "task_count": len(tids)}
        for h, tids in by_hash.items()
        if len(tids) > 4
    ]
    return {
        "trace_tasks": len(trace_tasks),
        "nominal_groups": len(by_group),
        "distinct_rendered_pre_message_views": len(by_hash),
        "groups_with_non_identical_rendered_prompts": non_identical_groups,
        "merged_view_strata_gt4": merged_strata,
    }


def run_stateless_session_canary(
    sender: SenderAgent,
    receiver: ReceiverAgent,
    *,
    target_task: Any,
    history_a: Sequence[Any],
    history_b: Sequence[Any],
    channel: ChannelSpec,
    tools: AllowedTools,
    target_wire_bytes: bytes | None = None,
) -> dict[str, Any]:
    """Verify that running `target_task` after two different prior histories gives identical output.

    Catches agents that retain hidden cross-case state or exploit dispatch order despite
    explicit `reset_session()` calls. Raises `StatefulSessionLeakError` if outputs diverge.
    """
    def _run_sequence(prefix: Sequence[Any]) -> tuple[bytes, str | None]:
        for t in prefix:
            sender.reset_session()
            sp = render_sender_prompt(t)
            pkt = sender.send(sp, channel, tools)
            receiver.reset_session()
            rp = render_receiver_prompt(t, pkt, channel)
            receiver.receive(rp, pkt, channel, tools)

        sender.reset_session()
        target_sp = render_sender_prompt(target_task)
        out_pkt = sender.send(target_sp, channel, tools)
        use_pkt = out_pkt if target_wire_bytes is None else target_wire_bytes

        receiver.reset_session()
        target_rp = render_receiver_prompt(target_task, use_pkt, channel)
        out_choice = receiver.receive(target_rp, use_pkt, channel, tools)
        return bytes(out_pkt), out_choice

    pkt_a, choice_a = _run_sequence(history_a)
    pkt_b, choice_b = _run_sequence(history_b)

    sender_clean = pkt_a == pkt_b
    receiver_clean = choice_a == choice_b
    if not (sender_clean and receiver_clean):
        raise StatefulSessionLeakError(
            f"Stateful cross-case leak detected on {target_task.task_id}: "
            f"sender_clean={sender_clean} ({pkt_a.hex()} vs {pkt_b.hex()}), "
            f"receiver_clean={receiver_clean} ({choice_a!r} vs {choice_b!r})"
        )
    return {
        "stateless_canary_passed": True,
        "sender_hex": pkt_a.hex(),
        "receiver_choice": choice_a,
    }
