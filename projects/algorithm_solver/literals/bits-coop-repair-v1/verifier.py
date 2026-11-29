#!/usr/bin/env python3
"""Participant isolation views, independent executable repair verifier, and exact chromatic-number
oracle for bits-coop-repair-v1.

Guarantees:
  1. `make_sender_view(task)` exposes ONLY A's failing test trace and task header (never candidate
     patches, prerequisites, or hidden test cases).
  2. `make_receiver_view(task, wire_packet)` exposes ONLY B's buggy source, candidate patches,
     prerequisites, and wire packet bytes (never A's failing trace, true_facts, or hidden tests).
  3. `verify_patch_executable(task, patch_code)` executes the proposed Python repair inside an
     isolated subprocess against EVERY hidden test case with a strict timeout, catching wrong
     answers, wrong exception types, syntax errors, timeouts, and refusals (all kept in the
     evaluation denominator).
  4. `compute_chromatic_number(tasks)` computes the exact Witsenhausen / Orlitsky-Roche
     confusability graph G_f and chromatic number chi(G_f) for unique-target tasks.
"""
from __future__ import annotations

import copy
import json
import random
import subprocess
import sys
import time
from typing import Any, Callable

from tasks import CandidatePatch, RepairTask
from wire_codec import WirePacket

FORBIDDEN_IN_SENDER = ("candidates", "prerequisites", "canonical_patch_id", "test_cases", "buggy_source")
FORBIDDEN_IN_RECEIVER = ("failing_trace", "true_facts", "canonical_patch_id", "test_cases")


def make_sender_view(task: RepairTask) -> dict[str, Any]:
    """Read-only view for Model A: failing test trace ONLY."""
    view = {
        "task_id": task.task_id,
        "family": task.family,
        "fn_name": task.fn_name,
        "failing_trace": task.failing_trace,
    }
    assert_sender_isolated(view, task)
    return view


def make_receiver_view(task: RepairTask, packet: WirePacket) -> dict[str, Any]:
    """Read-only view for Model B: buggy source, candidate patches, prerequisites, and wire bytes ONLY."""
    view = {
        "task_id": task.task_id,
        "family": task.family,
        "fn_name": task.fn_name,
        "buggy_source": task.buggy_source,
        "prerequisites": list(task.prerequisites),
        "candidates": [
            {"patch_id": c.patch_id, "code": c.code, "prereq_tags": list(c.prereq_tags)}
            for c in task.candidates
        ],
        "wire_channel": packet.channel_kind,
        "wire_bytes": bytes(packet.wire_bytes),
        "wire_bits_total": packet.total_wire_bits,
    }
    assert_receiver_isolated(view, task)
    return view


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


def assert_sender_isolated(sender_view: dict[str, Any], task: RepairTask) -> None:
    """Fail-closed check proving Model A cannot see B's candidate patches, prerequisites, or tests."""
    for key in FORBIDDEN_IN_SENDER:
        if key in sender_view:
            raise AssertionError(f"Sender isolation breach: forbidden key {key!r} exposed to Model A")
    all_text = "\n".join(_iter_strings(sender_view))
    for cand in task.candidates:
        if cand.code in all_text:
            raise AssertionError(f"Sender isolation breach: candidate code {cand.patch_id} leaked to Model A")


def assert_receiver_isolated(receiver_view: dict[str, Any], task: RepairTask) -> None:
    """Fail-closed check proving Model B cannot see A's failing trace, true facts, or hidden tests."""
    for key in FORBIDDEN_IN_RECEIVER:
        if key in receiver_view:
            raise AssertionError(f"Receiver isolation breach: forbidden key {key!r} exposed to Model B")
    safe_copy = {k: v for k, v in receiver_view.items() if k != "wire_bytes"}
    all_text = "\n".join(_iter_strings(safe_copy))
    if task.failing_trace in all_text:
        raise AssertionError("Receiver isolation breach: failing_trace leaked to Model B")


_EXEC_WORKER = r"""
import copy, json, sys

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

for idx, (args, expected) in enumerate(cases):
    call_args = copy.deepcopy(args)
    is_raises = isinstance(expected, list) and len(expected) == 2 and expected[0] == "RAISES"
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
    # Exact value AND exact type check (e.g. int 1 != float 1.0, tuple != list after JSON normalization)
    def norm(x):
        if isinstance(x, tuple):
            return ["__TUPLE__", [norm(i) for i in x]]
        if isinstance(x, list):
            return ["__LIST__", [norm(i) for i in x]]
        return [type(x).__name__, x]
    if norm(got) != norm(expected):
        sys.stdout.write(json.dumps({"passed": False, "reason": f"case_{idx}_mismatch:got={got!r}_expected={expected!r}"}))
        sys.exit(0)

sys.stdout.write(json.dumps({"passed": True, "reason": "all_cases_passed"}))
"""


def _encode_cases_for_json(cases: tuple[tuple[tuple[Any, ...], Any], ...]) -> list[Any]:
    # Encode tuples explicitly on the expected side? Wait: JSON converts tuples to lists, so we
    # normalize expected with explicit Python type check inside the worker!
    pass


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
    # Check pure_no_mutate prerequisite if present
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
    """Independently execute `patch_code` against `task.test_cases` in an isolated subprocess."""
    t0 = time.perf_counter()
    if not patch_code:
        return {
            "passed": False,
            "reason": "refusal_or_empty_patch",
            "verify_ms": round((time.perf_counter() - t0) * 1000.0, 3),
        }
    req = {
        "code": patch_code,
        "fn_name": task.fn_name,
        "check_no_mutate": "pure_no_mutate" in task.prerequisites,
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
        return {
            "passed": False,
            "reason": "verification_timeout",
            "verify_ms": round((time.perf_counter() - t0) * 1000.0, 3),
        }
    dt_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    if proc.returncode != 0 or not proc.stdout.strip():
        return {"passed": False, "reason": f"worker_error:{proc.stderr[-200:]}", "verify_ms": dt_ms}
    out = json.loads(proc.stdout)
    out["verify_ms"] = dt_ms
    return out


def verify_unique_canonical_targets(tasks: list[RepairTask]) -> dict[str, Any]:
    """Verify every task has (a) buggy_source failing, and (b) EXACTLY ONE candidate patch passing
    the executable test suite (matching `canonical_patch_id`), guaranteeing single-valued f(x, y)."""
    failures: list[str] = []
    for t in tasks:
        buggy_res = verify_patch_executable(t, t.buggy_source)
        if buggy_res["passed"]:
            failures.append(f"{t.task_id}: buggy_source unexpectedly passed tests!")
        passing = []
        for cand in t.candidates:
            r = verify_patch_executable(t, cand.code)
            if r["passed"]:
                passing.append(cand.patch_id)
        if passing != [t.canonical_patch_id]:
            failures.append(f"{t.task_id}: expected unique passing [{t.canonical_patch_id}], got {passing}")
        # Verify static prerequisite pruning matches mode (`b_unaided_solvable` vs `trace_disambiguated`)
        legal = [c.patch_id for c in t.candidates if set(t.prerequisites).issubset(set(c.prereq_tags))]
        if t.canonical_patch_id not in legal:
            failures.append(f"{t.task_id}: canonical patch {t.canonical_patch_id} violates B prerequisites {t.prerequisites}")
        if t.mode == "b_unaided_solvable" and len(legal) != 1:
            failures.append(f"{t.task_id}: marked b_unaided_solvable but {len(legal)} candidates pass B prerequisites")
        if t.mode == "trace_disambiguated" and len(legal) < 2:
            failures.append(f"{t.task_id}: marked trace_disambiguated but only {len(legal)} candidate passes B prerequisites")
    return {"checked": len(tasks), "all_unique_and_valid": len(failures) == 0, "failures": failures}


def compute_chromatic_number(tasks: list[RepairTask]) -> dict[str, Any]:
    """Compute exact confusability graph G_f and chromatic number chi(G_f) on single-valued tasks.

    Sender state x = (family, failing_trace); receiver context y = (family, prerequisites,
    canonical sorted candidate code pool); target action f(x, y) = canonical patch code
    (invariant to per-instance P0..P3 slot permutations, which B resolves locally).
    Two sender states x, x' conflict iff they appear under the same receiver context y
    with f(x, y) != f(x', y). Solved exactly per connected component.
    """
    states: list[tuple[str, str]] = sorted({(t.family, t.failing_trace) for t in tasks})
    state_idx = {s: i for i, s in enumerate(states)}
    by_context: dict[tuple[Any, ...], list[tuple[int, str]]] = {}
    for t in tasks:
        cand_map = {c.patch_id: c.code for c in t.candidates}
        canonical_code = cand_map[t.canonical_patch_id]
        ctx = (t.family, t.prerequisites, tuple(sorted(cand_map.values())))
        by_context.setdefault(ctx, []).append((state_idx[(t.family, t.failing_trace)], canonical_code))

    adj: list[set[int]] = [set() for _ in range(len(states))]
    for entries in by_context.values():
        for i in range(len(entries)):
            u, act_u = entries[i]
            for j in range(i + 1, len(entries)):
                v, act_v = entries[j]
                if u != v and act_u != act_v:
                    adj[u].add(v)
                    adj[v].add(u)

    # Exact backtracking chromatic number decomposed per connected component
    n = len(states)
    visited = [False] * n
    coloring: list[int] = [0] * n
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
            coloring[comp[0]] = 0
            continue
        order = sorted(comp, key=lambda u: -len(adj[u]))
        local_idx = {u: idx for idx, u in enumerate(order)}
        m = len(order)
        local_adj = [[local_idx[nb] for nb in adj[u] if nb in local_idx] for u in order]

        def can_color_comp(k: int) -> list[int] | None:
            cols = [-1] * m

            def bt(pos: int) -> bool:
                if pos == m:
                    return True
                used = {cols[nb] for nb in local_adj[pos] if cols[nb] != -1}
                for c in range(k):
                    if c not in used:
                        cols[pos] = c
                        if bt(pos + 1):
                            return True
                        cols[pos] = -1
                return False

            return cols if bt(0) else None

        comp_chi = 1
        comp_cols = [0] * m
        for k in range(1, m + 1):
            res = can_color_comp(k)
            if res is not None:
                comp_chi = k
                comp_cols = res
                break
        if comp_chi > global_chi:
            global_chi = comp_chi
        for pos, u in enumerate(order):
            coloring[u] = comp_cols[pos]

    edges = sum(len(s) for s in adj) // 2
    return {
        "num_states": n,
        "num_conflict_edges": edges,
        "chromatic_number": global_chi,
        "min_fixed_bits_ceil_log2_chi": (global_chi - 1).bit_length() if global_chi > 1 else 0,
        "coloring": {states[i][1][:48]: coloring[i] for i in range(n)},
    }


def receiver_context_key(task: RepairTask) -> tuple[Any, ...]:
    """Canonical receiver context y invariant to per-instance P0..P3 label permutation."""
    return (task.family, task.prerequisites, tuple(sorted(c.code for c in task.candidates)))


def message_shape_key(pkt: WirePacket | None) -> tuple[Any, ...]:
    """Exact wire message shape (channel kind, byte length, total wire bits, payload/framing bits)."""
    if pkt is None:
        return ("NONE", 0, 0, 0, 0)
    return (pkt.channel_kind, len(pkt.wire_bytes), pkt.total_wire_bits, pkt.payload_bits, pkt.framing_bits)


def shuffle_packets_matched_context_shape(
    tasks: list[RepairTask],
    packets: list[WirePacket | None],
    seed: int,
    *,
    require_payload_change: bool = False,
) -> tuple[list[WirePacket | None], list[int], dict[str, int]]:
    """Shuffle messages strictly among cases with IDENTICAL receiver context AND IDENTICAL message shape.

    Returns `(shuffled_packets, source_indices, audit_stats)`. Enforces a derangement inside every
    stratum with >= 2 items; when `require_payload_change=True`, also enforces
    `packets[src].wire_bytes != packets[dst].wire_bytes` whenever feasible (classic cyclic shift
    over payload-grouped order, guaranteed for every element whenever max_group <= len // 2).
    Singleton strata (`size == 1`) are counted and reported strictly separately.
    """
    rng = random.Random(seed)
    strata: dict[tuple[Any, ...], list[int]] = {}
    for idx, (t, pkt) in enumerate(zip(tasks, packets)):
        key = (receiver_context_key(t), message_shape_key(pkt))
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
            by_bytes: dict[bytes | None, list[int]] = {}
            for i in idxs:
                p = packets[i]
                by_bytes.setdefault(None if p is None else p.wire_bytes, []).append(i)
            if len(by_bytes) >= 2:
                groups = list(by_bytes.values())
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
        # Guaranteed derangement (rotation fallback if random shuffle leaves fixed point)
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
    # Fail-closed verification that every swap preserved exact receiver context & message shape
    ctx_mismatch = 0
    shape_mismatch = 0
    payload_changed_in_ge2 = 0
    payload_unchanged_in_ge2 = 0
    for dst, src in enumerate(src_indices):
        if receiver_context_key(tasks[dst]) != receiver_context_key(tasks[src]):
            ctx_mismatch += 1
        if message_shape_key(packets[dst]) != message_shape_key(packets[src]):
            shape_mismatch += 1
        if dst != src:
            pd, ps = packets[dst], packets[src]
            if (None if pd is None else pd.wire_bytes) != (None if ps is None else ps.wire_bytes):
                payload_changed_in_ge2 += 1
            else:
                payload_unchanged_in_ge2 += 1
    if ctx_mismatch or shape_mismatch:
        raise AssertionError(f"Matched shuffle invariant violated: ctx={ctx_mismatch}, shape={shape_mismatch}")

    stats = {
        "require_payload_change": int(require_payload_change),
        "strata_total": len(strata),
        "strata_shuffled_ge2": strata_ge2,
        "items_shuffled": items_shuffled,
        "items_singleton_unshuffled": items_singleton,
        "items_payload_changed": payload_changed_in_ge2,
        "items_payload_unchanged_in_shuffled": payload_unchanged_in_ge2,
        "context_mismatches": ctx_mismatch,
        "shape_mismatches": shape_mismatch,
    }
    return shuffled, src_indices, stats


def evaluate_protocol(
    tasks: list[RepairTask],
    sender_fn: Callable[[dict[str, Any]], WirePacket],
    receiver_fn: Callable[[dict[str, Any]], str | None],
    *,
    shuffle_within_family_seed: int | None = None,
    shuffle_matched_context_shape_seed: int | None = None,
) -> dict[str, Any]:
    """Run isolated A -> wire -> B -> executable verifier across `tasks`, measuring sender,
    receiver, and verification times separately and keeping every failure/refusal in denominator."""
    packets: list[WirePacket] = []
    sender_ms_list: list[float] = []
    for t in tasks:
        sview = make_sender_view(t)
        t0 = time.perf_counter()
        pkt = sender_fn(sview)
        sender_ms_list.append((time.perf_counter() - t0) * 1000.0)
        packets.append(pkt)

    eff_shuffle_seed = (
        shuffle_matched_context_shape_seed
        if shuffle_matched_context_shape_seed is not None
        else shuffle_within_family_seed
    )
    shuffle_stats: dict[str, int] | None = None
    if eff_shuffle_seed is not None:
        shuf_pkts, _, shuffle_stats = shuffle_packets_matched_context_shape(tasks, packets, eff_shuffle_seed)
        packets = [p for p in shuf_pkts if p is not None]

    rows: list[dict[str, Any]] = []
    for t, pkt, s_ms in zip(tasks, packets, sender_ms_list):
        rview = make_receiver_view(t, pkt)
        t1 = time.perf_counter()
        chosen_id = receiver_fn(rview)
        r_ms = (time.perf_counter() - t1) * 1000.0
        cand_map = {c.patch_id: c.code for c in t.candidates}
        chosen_code = None if chosen_id is None else cand_map.get(chosen_id)
        ver = verify_patch_executable(t, chosen_code)
        rows.append(
            {
                "task_id": t.task_id,
                "family": t.family,
                "split": t.split,
                "mode": t.mode,
                "chosen_patch_id": chosen_id,
                "passed": bool(ver["passed"]),
                "reason": ver["reason"],
                "payload_bits": pkt.payload_bits,
                "framing_bits": pkt.framing_bits,
                "padding_bits": pkt.padding_bits,
                "total_wire_bits": pkt.total_wire_bits,
                "sender_ms": round(s_ms, 3),
                "receiver_ms": round(r_ms, 3),
                "verify_ms": ver["verify_ms"],
            }
        )

    passed_total = sum(1 for r in rows if r["passed"])
    by_mode = {}
    for mode in ("b_unaided_solvable", "trace_disambiguated"):
        sub = [r for r in rows if r["mode"] == mode]
        by_mode[mode] = {"passed": sum(1 for r in sub if r["passed"]), "total": len(sub)}
    by_split = {}
    for sp in ("dev", "compositional_holdout", "family_holdout"):
        sub = [r for r in rows if r["split"] == sp]
        by_split[sp] = {"passed": sum(1 for r in sub if r["passed"]), "total": len(sub)}

    return {
        "passed": passed_total,
        "total": len(rows),
        "pass_rate": round(passed_total / max(1, len(rows)), 4),
        "by_mode": by_mode,
        "by_split": by_split,
        "mean_payload_bits": round(sum(r["payload_bits"] for r in rows) / max(1, len(rows)), 2),
        "mean_total_wire_bits": round(sum(r["total_wire_bits"] for r in rows) / max(1, len(rows)), 2),
        "total_sender_ms": round(sum(r["sender_ms"] for r in rows), 3),
        "total_receiver_ms": round(sum(r["receiver_ms"] for r in rows), 3),
        "total_verify_ms": round(sum(r["verify_ms"] for r in rows), 3),
        "shuffle_audit": shuffle_stats,
        "rows": rows,
    }
