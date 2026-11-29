#!/usr/bin/env python3
"""Leak-free participant isolation, paired receiver-identity verifier, executable patch runner,
exact schema Bayes-ceiling oracle, and matched context-and-shape shuffle for bits-coop-repair-v2.

Hard v2 guarantees (fixing both v1 defects):
  1. `task_id` and `group_id` remain STRICTLY with the scorer and NEVER enter `sender_view` or
     `receiver_view` (fail-closed `assert_sender_isolated` / `assert_receiver_isolated`).
  2. `make_receiver_pre_message_view(task)` contains ONLY `{family, fn_name, buggy_source,
     prerequisites, candidates: [{patch_id, code}]}` — zero `task_id`, zero spoiler tags.
  3. `verify_paired_receiver_identity(tasks)` proves every 4-way `trace_disambiguated` group
     presents BYTE-FOR-BYTE IDENTICAL pre-message receiver inputs across 4 tasks requiring 4
     distinct canonical candidate patches (`{P0, P1, P2, P3}` bijection), making it
     information-theoretically impossible for ANY receiver-only silence model to exceed 25.0%.
  4. `compute_exact_schema_bayes_ceilings(tasks)` proves exact mathematical accuracy ceilings
     for silence (25.0%), coarse 4-field typed schemas (50.0%), and extended 6-field typed
     schemas (62.5%) on untouched `family_holdout` `trace_disambiguated` tasks.
"""
from __future__ import annotations

import hashlib
import json
import random
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from tasks_v2 import RepairTask
from wire_codec import WirePacket

FORBIDDEN_IN_SENDER = (
    "task_id",
    "group_id",
    "candidates",
    "prerequisites",
    "canonical_patch_id",
    "test_cases",
    "buggy_source",
    "coarse_facts",
    "extended_facts",
)
FORBIDDEN_IN_RECEIVER = (
    "task_id",
    "group_id",
    "failing_trace",
    "coarse_facts",
    "extended_facts",
    "canonical_patch_id",
    "test_cases",
)


def _iter_strings(obj: Any):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str):
                yield k
            yield from _iter_strings(v)
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            yield from _iter_strings(item)


def make_sender_view(task: RepairTask) -> dict[str, Any]:
    """Scorer-stripped Model A view: ONLY family, fn_name, and failing_trace (NO task_id!)."""
    view = {
        "family": task.family,
        "fn_name": task.fn_name,
        "failing_trace": task.failing_trace,
    }
    assert_sender_isolated(view, task)
    return view


def make_receiver_pre_message_view(task: RepairTask) -> dict[str, Any]:
    """Scorer-stripped Model B pre-message input (BYTE-IDENTICAL across every paired 4-way group!)."""
    return {
        "family": task.family,
        "fn_name": task.fn_name,
        "buggy_source": task.buggy_source,
        "prerequisites": list(task.prerequisites),
        "candidates": [{"patch_id": c.patch_id, "code": c.code} for c in task.candidates],
    }


def canonical_pre_message_receiver_hash(task: RepairTask) -> str:
    raw = json.dumps(make_receiver_pre_message_view(task), sort_keys=True, ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def make_receiver_view(task: RepairTask, packet: WirePacket) -> dict[str, Any]:
    """Model B view: pre-message view + wire packet ONLY (NO task_id, NO group_id, NO trace!)."""
    view = make_receiver_pre_message_view(task)
    view["wire_channel"] = packet.channel_kind
    view["wire_bytes"] = bytes(packet.wire_bytes)
    view["wire_bits_total"] = packet.total_wire_bits
    assert_receiver_isolated(view, task)
    return view


def assert_sender_isolated(sender_view: dict[str, Any], task: RepairTask) -> None:
    for key in FORBIDDEN_IN_SENDER:
        if key in sender_view:
            raise AssertionError(f"Sender isolation breach: forbidden key {key!r}")
    all_text = "\n".join(_iter_strings(sender_view))
    if task.task_id in all_text or task.group_id in all_text:
        raise AssertionError("Sender isolation breach: scorer task_id/group_id leaked to Model A")
    for cand in task.candidates:
        if cand.code in all_text:
            raise AssertionError(f"Sender isolation breach: candidate code {cand.patch_id} leaked")


def assert_receiver_isolated(receiver_view: dict[str, Any], task: RepairTask) -> None:
    for key in FORBIDDEN_IN_RECEIVER:
        if key in receiver_view:
            raise AssertionError(f"Receiver isolation breach: forbidden key {key!r}")
    safe_copy = {k: v for k, v in receiver_view.items() if k != "wire_bytes"}
    all_text = "\n".join(_iter_strings(safe_copy))
    if task.task_id in all_text or task.group_id in all_text:
        raise AssertionError("Receiver isolation breach: scorer task_id/group_id leaked to Model B")
    if task.failing_trace in all_text:
        raise AssertionError("Receiver isolation breach: failing_trace leaked to Model B")


_EXEC_WORKER_TYPED = r"""
import copy, json, sys

def decode_typed(obj):
    if isinstance(obj, dict) and "__type__" in obj:
        t = obj["__type__"]
        if t == "tuple":
            return tuple(decode_typed(x) for x in obj["v"])
        if t == "list":
            return [decode_typed(x) for x in obj["v"]]
    return obj

def same_exact(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(same_exact(x, y) for x, y in zip(a, b))
    return a == b

payload = json.loads(sys.stdin.read())
code = payload["code"]
fn_name = payload["fn_name"]
cases = payload["test_cases"]

ns = {"__builtins__": {
    "abs": abs, "all": all, "any": any, "bool": bool, "dict": dict, "enumerate": enumerate,
    "float": float, "int": int, "isinstance": isinstance, "len": len, "list": list,
    "max": max, "min": min, "range": range, "round": round, "set": set, "sorted": sorted,
    "str": str, "sum": sum, "tuple": tuple, "zip": zip,
    "ValueError": ValueError, "TypeError": TypeError, "IndexError": IndexError, "KeyError": KeyError,
}}
try:
    exec(compile(code, "<candidate_patch>", "exec"), ns, ns)
except Exception as exc:
    sys.stdout.write(json.dumps({"passed": False, "reason": f"compile_or_exec_error:{type(exc).__name__}:{exc}"}))
    sys.exit(0)

fn = ns.get(fn_name)
if not callable(fn):
    sys.stdout.write(json.dumps({"passed": False, "reason": f"missing_callable:{fn_name}"}))
    sys.exit(0)

for idx, (raw_args, raw_expected) in enumerate(cases):
    call_args = [decode_typed(x) for x in raw_args]
    orig_args = copy.deepcopy(call_args)
    expected = decode_typed(raw_expected)
    is_raises = isinstance(expected, tuple) and len(expected) == 2 and expected[0] == "RAISES"
    try:
        got = fn(*call_args)
    except Exception as exc:
        if is_raises and type(exc).__name__ == expected[1]:
            continue
        sys.stdout.write(json.dumps({"passed": False, "reason": f"case_{idx}_unexpected_exception:{type(exc).__name__}:{exc}"}))
        sys.exit(0)
    if is_raises:
        sys.stdout.write(json.dumps({"passed": False, "reason": f"case_{idx}_expected_exception:{expected[1]}_got:{got!r}"}))
        sys.exit(0)
    if not same_exact(got, expected):
        sys.stdout.write(json.dumps({"passed": False, "reason": f"case_{idx}_mismatch:got={got!r}_expected={expected!r}"}))
        sys.exit(0)
    if payload.get("check_no_mutate") and not same_exact(call_args, orig_args):
        sys.stdout.write(json.dumps({"passed": False, "reason": f"case_{idx}_input_mutated"}))
        sys.exit(0)

sys.stdout.write(json.dumps({"passed": True, "reason": "all_cases_passed"}))
"""


def _encode_typed(obj: Any) -> Any:
    if isinstance(obj, tuple):
        return {"__type__": "tuple", "v": [_encode_typed(x) for x in obj]}
    if isinstance(obj, list):
        return {"__type__": "list", "v": [_encode_typed(x) for x in obj]}
    return obj


def verify_patch_executable(
    task: RepairTask,
    patch_code: str | None,
    *,
    timeout_s: float = 2.0,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    if not patch_code:
        return {"passed": False, "reason": "refusal_or_empty_patch", "verify_ms": round((time.perf_counter() - t0) * 1000.0, 3)}
    req = {
        "code": patch_code,
        "fn_name": task.fn_name,
        "check_no_mutate": any("mutate" in p.lower() for p in task.prerequisites),
        "test_cases": [[[_encode_typed(a) for a in args], _encode_typed(exp)] for args, exp in task.test_cases],
    }
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-c", _EXEC_WORKER_TYPED],
            input=json.dumps(req),
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"passed": False, "reason": "verification_timeout", "verify_ms": round((time.perf_counter() - t0) * 1000.0, 3)}
    dt_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    if proc.returncode != 0 or not proc.stdout.strip():
        return {"passed": False, "reason": f"worker_error:{proc.stderr[-200:]}", "verify_ms": dt_ms}
    out = json.loads(proc.stdout)
    out["verify_ms"] = dt_ms
    return out


def verify_unique_canonical_targets(tasks: list[RepairTask]) -> dict[str, Any]:
    """Confirm every task has failing buggy_source and EXACTLY ONE candidate passing executable tests."""
    failures: list[str] = []
    for t in tasks:
        if verify_patch_executable(t, t.buggy_source)["passed"]:
            failures.append(f"{t.task_id}: buggy_source unexpectedly passed")
        passing = [c.patch_id for c in t.candidates if verify_patch_executable(t, c.code)["passed"]]
        if passing != [t.canonical_patch_id]:
            failures.append(f"{t.task_id}: expected unique passing [{t.canonical_patch_id}], got {passing}")
    return {"checked": len(tasks), "all_unique_and_valid": len(failures) == 0, "failures": failures}


def verify_paired_receiver_identity(tasks: list[RepairTask]) -> dict[str, Any]:
    """Prove every `trace_disambiguated` paired group has BYTE-IDENTICAL pre-message receiver
    input across 4 tasks whose canonical targets form a bijection onto {P0, P1, P2, P3}."""
    by_group: dict[str, list[RepairTask]] = {}
    for t in tasks:
        if t.mode == "trace_disambiguated":
            by_group.setdefault(t.group_id, []).append(t)

    failures: list[str] = []
    by_family_orders: dict[str, set[tuple[str, ...]]] = {}
    for gid, grp in sorted(by_group.items()):
        if len(grp) != 4:
            failures.append(f"{gid}: expected 4 paired tasks, got {len(grp)}")
            continue
        hashes = {canonical_pre_message_receiver_hash(t) for t in grp}
        if len(hashes) != 1:
            failures.append(f"{gid}: pre-message receiver view NOT byte-identical across group ({len(hashes)} hashes)")
        pids = {t.canonical_patch_id for t in grp}
        if pids != {"P0", "P1", "P2", "P3"}:
            failures.append(f"{gid}: canonical targets do not form bijection onto P0..P3: {pids}")
        traces = {t.failing_trace for t in grp}
        if len(traces) != 4:
            failures.append(f"{gid}: duplicate failing traces inside paired group")
        by_family_orders.setdefault(grp[0].family, set()).add(tuple(c.code for c in grp[0].candidates))

    # Confirm candidate ordering actually varies across groups within each family (prevents slot-index cheating)
    for fam, orders in sorted(by_family_orders.items()):
        if len(orders) < 2:
            failures.append(f"{fam}: candidate permutation never varied across paired groups")

    return {
        "paired_groups_checked": len(by_group),
        "trace_disambiguated_tasks": sum(len(g) for g in by_group.values()),
        "all_byte_identical_and_balanced": len(failures) == 0,
        "failures": failures,
    }


def compute_exact_schema_bayes_ceilings(
    tasks: list[RepairTask], *, split_filter: str | None = None
) -> dict[str, Any]:
    """Compute exact information-theoretic Bayes-optimal accuracy ceiling of ANY receiver function
    R(receiver_pre_message_view, message_key) on `trace_disambiguated` tasks.

    For any schema mapping each task `t` to discrete key `k(t)`, a deterministic receiver observing
    `(pre_message_hash(t), k(t))` can pick at most ONE candidate patch per `(pre_hash, k)` bucket,
    so the maximum achievable count of verified repairs is strictly:
        sum_{(pre_hash, k)} max_patch count(canonical_patch == patch in bucket).
    """
    sub = [
        t for t in tasks
        if t.mode == "trace_disambiguated" and (split_filter is None or t.split == split_filter)
    ]
    n = len(sub)

    def _ceiling(key_fn) -> dict[str, Any]:
        buckets: dict[tuple[Any, ...], Counter[str]] = {}
        for t in sub:
            bkey = (canonical_pre_message_receiver_hash(t), key_fn(t))
            buckets.setdefault(bkey, Counter())[t.canonical_patch_id] += 1
        max_correct = sum(max(cnt.values()) for cnt in buckets.values())
        return {
            "max_correct": max_correct,
            "total": n,
            "bayes_ceiling": round(max_correct / max(1, n), 4),
            "headroom_to_100pct": round(1.0 - (max_correct / max(1, n)), 4),
        }

    return {
        "split": split_filter or "all",
        "trace_disambiguated_total": n,
        "silence_0b": _ceiling(lambda _t: ()),
        "typed_record_10b_or_fact_set": _ceiling(lambda t: tuple(sorted(t.coarse_facts.items()))),
        "typed_extended_16b": _ceiling(lambda t: tuple(sorted(t.extended_facts.items()))),
        "full_trace_20b_oracle": _ceiling(lambda t: t.failing_trace),
    }


def compute_chromatic_number(tasks: list[RepairTask]) -> dict[str, Any]:
    """Exact connected-component chromatic number chi(G_f) on single-valued tasks."""
    states = sorted({(t.family, t.failing_trace) for t in tasks})
    state_idx = {s: i for i, s in enumerate(states)}
    by_ctx: dict[tuple[Any, ...], list[tuple[int, str]]] = {}
    for t in tasks:
        cand_map = {c.patch_id: c.code for c in t.candidates}
        ctx = (t.family, t.prerequisites, tuple(sorted(cand_map.values())))
        by_ctx.setdefault(ctx, []).append((state_idx[(t.family, t.failing_trace)], cand_map[t.canonical_patch_id]))

    adj: list[set[int]] = [set() for _ in range(len(states))]
    for entries in by_ctx.values():
        for i in range(len(entries)):
            u, au = entries[i]
            for j in range(i + 1, len(entries)):
                v, av = entries[j]
                if u != v and au != av:
                    adj[u].add(v)
                    adj[v].add(u)

    n = len(states)
    visited = [False] * n
    global_chi = 1
    for start in range(n):
        if visited[start]:
            continue
        comp: list[int] = []
        stack = [start]
        visited[start] = True
        while stack:
            u = stack.pop()
            comp.append(u)
            for nb in adj[u]:
                if not visited[nb]:
                    visited[nb] = True
                    stack.append(nb)
        if len(comp) == 1:
            continue
        order = sorted(comp, key=lambda u: -len(adj[u]))
        loc = {u: i for i, u in enumerate(order)}
        m = len(order)
        ladj = [[loc[nb] for nb in adj[u] if nb in loc] for u in order]

        def can_color(k: int) -> bool:
            cols = [-1] * m

            def bt(pos: int) -> bool:
                if pos == m:
                    return True
                used = {cols[nb] for nb in ladj[pos] if cols[nb] != -1}
                for c in range(k):
                    if c not in used:
                        cols[pos] = c
                        if bt(pos + 1):
                            return True
                        cols[pos] = -1
                return False

            return bt(0)

        for k in range(1, m + 1):
            if can_color(k):
                if k > global_chi:
                    global_chi = k
                break

    return {
        "num_states": n,
        "num_conflict_edges": sum(len(s) for s in adj) // 2,
        "chromatic_number": global_chi,
        "min_fixed_bits_ceil_log2_chi": (global_chi - 1).bit_length() if global_chi > 1 else 0,
    }


def message_shape_key(pkt: WirePacket | None) -> tuple[Any, ...]:
    if pkt is None:
        return ("NONE", 0, 0, 0, 0)
    return (pkt.channel_kind, len(pkt.wire_bytes), pkt.total_wire_bits, pkt.payload_bits, pkt.framing_bits)


def shuffle_packets_matched_pre_message(
    tasks: list[RepairTask],
    packets: list[WirePacket | None],
    seed: int,
    *,
    require_payload_change: bool = False,
) -> tuple[list[WirePacket | None], list[int], dict[str, int]]:
    """Shuffle packets strictly among tasks sharing BYTE-IDENTICAL `receiver_pre_message_view`
    AND identical `message_shape_key`. Reports singleton strata strictly separately."""
    rng = random.Random(seed)
    strata: dict[tuple[Any, ...], list[int]] = {}
    for idx, (t, pkt) in enumerate(zip(tasks, packets)):
        key = (canonical_pre_message_receiver_hash(t), message_shape_key(pkt))
        strata.setdefault(key, []).append(idx)

    src_indices = list(range(len(tasks)))
    strata_ge2 = 0
    items_shuffled = 0
    items_singleton = 0
    for idxs in strata.values():
        if len(idxs) < 2:
            items_singleton += len(idxs)
            continue
        strata_ge2 += 1
        items_shuffled += len(idxs)
        if require_payload_change:
            by_b: dict[bytes | None, list[int]] = {}
            for i in idxs:
                p = packets[i]
                by_b.setdefault(None if p is None else p.wire_bytes, []).append(i)
            if len(by_b) >= 2:
                groups = list(by_b.values())
                rng.shuffle(groups)
                for g in groups:
                    rng.shuffle(g)
                groups.sort(key=len, reverse=True)
                flat = [i for g in groups for i in g]
                shift = len(groups[0])
                shifted = flat[shift:] + flat[:shift]
                for dst, src in zip(flat, shifted):
                    src_indices[dst] = src
                continue
        perm = list(idxs)
        deranged = False
        for _ in range(16):
            rng.shuffle(perm)
            if all(a != b for a, b in zip(idxs, perm)):
                deranged = True
                break
        if not deranged:
            shift = rng.randrange(1, len(idxs))
            perm = idxs[shift:] + idxs[:shift]
        for dst, src in zip(idxs, perm):
            src_indices[dst] = src

    shuffled = [packets[src] for src in src_indices]
    payload_changed = 0
    payload_unchanged = 0
    for dst, src in enumerate(src_indices):
        if canonical_pre_message_receiver_hash(tasks[dst]) != canonical_pre_message_receiver_hash(tasks[src]):
            raise AssertionError("Pre-message receiver mismatch in matched shuffle")
        if message_shape_key(packets[dst]) != message_shape_key(packets[src]):
            raise AssertionError("Message shape mismatch in matched shuffle")
        if dst != src:
            pd, ps = packets[dst], packets[src]
            if (None if pd is None else pd.wire_bytes) != (None if ps is None else ps.wire_bytes):
                payload_changed += 1
            else:
                payload_unchanged += 1

    return shuffled, src_indices, {
        "require_payload_change": int(require_payload_change),
        "strata_total": len(strata),
        "strata_shuffled_ge2": strata_ge2,
        "items_shuffled": items_shuffled,
        "items_singleton_unshuffled": items_singleton,
        "items_payload_changed": payload_changed,
        "items_payload_unchanged_in_shuffled": payload_unchanged,
        "pre_message_mismatches": 0,
        "shape_mismatches": 0,
    }
