#!/usr/bin/env python3
"""Executable cooperative-repair benchmark tasks for bits-coop-repair-v1.

Design guarantees:
  1. Every task has an EXECUTABLE buggy Python function and 4 EXECUTABLE candidate patches.
  2. Every task has a CANONICAL UNIQUE valid patch f(x, y) passing the hidden executable test
     suite (verified programmatically), so the Witsenhausen / Orlitsky-Roche chromatic-number
     bound M_min = chi(G_f) is exact on this benchmark.
  3. Asymmetric clue split:
       - Model A receives ONLY the failing test trace (x) and task family header (NEVER candidate
         patches or prerequisites).
       - Model B receives ONLY the buggy source, 4 candidate patches, and static prerequisites (y)
         (NEVER the failing test trace or hidden test cases).
  4. Includes BOTH `b_unaided_solvable` cases (prerequisites alone determine the unique valid patch)
     and `trace_disambiguated` cases (2-3 candidate patches pass B's static prerequisites, and
     only A's failing test trace distinguishes the unique executable repair).
  5. Explicit split hygiene:
       - `dev` families (4): `range_clamp`, `parser_delim`, `rate_bucket`, `interval_merge`
       - `compositional_holdout`: unseen `(fault_class, operand_regime)` combinations inside familiar families
       - `family_holdout` (2 strictly held-out families): `retry_backoff`, `cache_evict`
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class CandidatePatch:
    patch_id: str
    code: str
    prereq_tags: tuple[str, ...]  # Static tags visible to B alongside prerequisites


@dataclass(frozen=True)
class RepairTask:
    task_id: str
    family: str
    split: str  # "dev" | "compositional_holdout" | "family_holdout"
    mode: str   # "trace_disambiguated" | "b_unaided_solvable"
    # Sender A's private clues (NEVER shown to B)
    failing_trace: str
    true_facts: dict[str, str]
    # Receiver B's private clues (NEVER shown to A)
    buggy_source: str
    fn_name: str
    prerequisites: tuple[str, ...]
    candidates: tuple[CandidatePatch, ...]
    # Hidden independent executable verifier suite (NEVER shown to A or B)
    test_cases: tuple[tuple[tuple[Any, ...], Any], ...]
    canonical_patch_id: str


def build_benchmark_tasks() -> list[RepairTask]:
    """Build deterministic, executable CPU benchmark covering 4 dev families, compositional
    holdout, and 2 strictly held-out families."""
    tasks: list[RepairTask] = []

    # =====================================================================
    # Family 1 (dev): range_clamp — clamp_step(x, lo, hi, step)
    # =====================================================================
    buggy_clamp = (
        "def clamp_step(x, lo, hi, step):\n"
        "    if step <= 0:\n"
        "        return lo\n"
        "    if x < lo:\n"
        "        return lo\n"
        "    if x > hi:\n"
        "        return hi\n"
        "    return lo + ((x - lo) // step) * step\n"
    )
    clamp_patches = (
        CandidatePatch(
            "P0",
            (
                "def clamp_step(x, lo, hi, step):\n"
                "    if step <= 0:\n"
                "        raise ValueError('step must be positive')\n"
                "    if x <= lo:\n"
                "        return lo\n"
                "    if x >= hi:\n"
                "        return hi\n"
                "    return lo + ((x - lo) // step) * step\n"
            ),
            ("preserves_int_return", "strict_step_guard"),
        ),
        CandidatePatch(
            "P1",
            (
                "def clamp_step(x, lo, hi, step):\n"
                "    if step <= 0:\n"
                "        return lo\n"
                "    if lo > hi:\n"
                "        lo, hi = hi, lo\n"
                "    if x < lo:\n"
                "        return lo\n"
                "    if x > hi:\n"
                "        return hi\n"
                "    return lo + ((x - lo) // step) * step\n"
            ),
            ("preserves_int_return", "handles_swapped_bounds"),
        ),
        CandidatePatch(
            "P2",
            (
                "def clamp_step(x, lo, hi, step):\n"
                "    if step <= 0:\n"
                "        return lo\n"
                "    if x < lo:\n"
                "        return lo\n"
                "    if x > hi:\n"
                "        return hi\n"
                "    rem = (x - lo) % step\n"
                "    up = x + (step - rem) if rem else x\n"
                "    return min(hi, up)\n"
            ),
            ("preserves_int_return", "ceil_grid_alignment"),
        ),
        CandidatePatch(
            "P3",
            (
                "def clamp_step(x, lo, hi, step):\n"
                "    return float(max(lo, min(hi, x)))\n"
            ),
            ("returns_float",),
        ),
    )

    tasks.append(
        RepairTask(
            task_id="dev_clamp_01",
            family="range_clamp",
            split="dev",
            mode="trace_disambiguated",
            failing_trace="FAIL clamp_step(5, 0, 10, 0): expected ValueError, got 0",
            true_facts={
                "fault_class": "EMPTY_OR_NONE_GUARD",
                "arg_domain": "ZERO_OR_EMPTY",
                "error_kind": "EXCEPTION_RAISED",
                "witness_bucket": "LOW_EDGE",
            },
            buggy_source=buggy_clamp,
            fn_name="clamp_step",
            prerequisites=("preserves_int_return",),
            candidates=clamp_patches,
            test_cases=(
                ((5, 0, 10, 0), ("RAISES", "ValueError")),
                ((7, 0, 10, 3), 6),
                ((-2, 0, 10, 3), 0),
                ((15, 0, 10, 3), 10),
            ),
            canonical_patch_id="P0",
        )
    )
    tasks.append(
        RepairTask(
            task_id="dev_clamp_02",
            family="range_clamp",
            split="dev",
            mode="trace_disambiguated",
            failing_trace="FAIL clamp_step(5, 10, 0, 2): expected 4 (swapped bounds), got 10",
            true_facts={
                "fault_class": "SIGN_OR_DIRECTION",
                "arg_domain": "NEGATIVE",
                "error_kind": "WRONG_VALUE",
                "witness_bucket": "INTERIOR",
            },
            buggy_source=buggy_clamp,
            fn_name="clamp_step",
            prerequisites=("preserves_int_return",),
            candidates=clamp_patches,
            test_cases=(
                ((5, 10, 0, 2), 4),
                ((7, 0, 10, 3), 6),
                ((5, 0, 10, 0), 0),
            ),
            canonical_patch_id="P1",
        )
    )
    tasks.append(
        RepairTask(
            task_id="dev_clamp_03",
            family="range_clamp",
            split="dev",
            mode="b_unaided_solvable",
            failing_trace="FAIL clamp_step(7, 0, 10, 3): expected 9 (ceil step), got 6",
            true_facts={
                "fault_class": "ROUNDING_OR_PRECISION",
                "arg_domain": "MIXED_NORMAL",
                "error_kind": "WRONG_VALUE",
                "witness_bucket": "INTERIOR",
            },
            buggy_source=buggy_clamp,
            fn_name="clamp_step",
            prerequisites=("preserves_int_return", "ceil_grid_alignment"),
            candidates=clamp_patches,
            test_cases=(
                ((7, 0, 10, 3), 9),
                ((9, 0, 10, 3), 9),
                ((10, 0, 10, 3), 10),
                ((5, 0, 10, 0), 0),
            ),
            canonical_patch_id="P2",
        )
    )

    # =====================================================================
    # Family 2 (dev): parser_delim — split_kv(line, sep)
    # =====================================================================
    buggy_split = (
        "def split_kv(line, sep):\n"
        "    parts = line.split(sep)\n"
        "    return (parts[0], parts[1])\n"
    )
    split_patches = (
        CandidatePatch(
            "P0",
            (
                "def split_kv(line, sep):\n"
                "    if sep not in line:\n"
                "        return (line, '')\n"
                "    k, v = line.split(sep, 1)\n"
                "    return (k, v)\n"
            ),
            ("returns_2tuple", "split_first_sep"),
        ),
        CandidatePatch(
            "P1",
            (
                "def split_kv(line, sep):\n"
                "    if sep not in line:\n"
                "        return (line, '')\n"
                "    k, v = line.rsplit(sep, 1)\n"
                "    return (k, v)\n"
            ),
            ("returns_2tuple", "split_last_sep"),
        ),
        CandidatePatch(
            "P2",
            (
                "def split_kv(line, sep):\n"
                "    if not line or sep not in line:\n"
                "        raise ValueError('missing separator')\n"
                "    k, v = line.split(sep, 1)\n"
                "    return (k.strip(), v.strip())\n"
            ),
            ("returns_2tuple", "strict_missing_sep"),
        ),
        CandidatePatch(
            "P3",
            (
                "def split_kv(line, sep):\n"
                "    return line.split(sep)\n"
            ),
            ("returns_list",),
        ),
    )

    tasks.append(
        RepairTask(
            task_id="dev_split_01",
            family="parser_delim",
            split="dev",
            mode="trace_disambiguated",
            failing_trace="FAIL split_kv('a=b=c', '='): expected ('a', 'b=c'), got ('a', 'b')",
            true_facts={
                "fault_class": "ORDER_OR_STABILITY",
                "arg_domain": "MULTI_SEGMENT",
                "error_kind": "WRONG_VALUE",
                "witness_bucket": "LOW_EDGE",
            },
            buggy_source=buggy_split,
            fn_name="split_kv",
            prerequisites=("returns_2tuple",),
            candidates=split_patches,
            test_cases=(
                (("a=b=c", "="), ("a", "b=c")),
                (("bare", "="), ("bare", "")),
                (("k=v", "="), ("k", "v")),
            ),
            canonical_patch_id="P0",
        )
    )
    tasks.append(
        RepairTask(
            task_id="dev_split_02",
            family="parser_delim",
            split="dev",
            mode="trace_disambiguated",
            failing_trace="FAIL split_kv('a:b:c', ':'): expected ('a:b', 'c'), got ('a', 'b')",
            true_facts={
                "fault_class": "SIGN_OR_DIRECTION",
                "arg_domain": "MULTI_SEGMENT",
                "error_kind": "WRONG_VALUE",
                "witness_bucket": "HIGH_EDGE",
            },
            buggy_source=buggy_split,
            fn_name="split_kv",
            prerequisites=("returns_2tuple",),
            candidates=split_patches,
            test_cases=(
                (("a:b:c", ":"), ("a:b", "c")),
                (("bare", ":"), ("bare", "")),
            ),
            canonical_patch_id="P1",
        )
    )
    tasks.append(
        RepairTask(
            task_id="dev_split_03",
            family="parser_delim",
            split="dev",
            mode="trace_disambiguated",
            failing_trace="FAIL split_kv('nosep', '='): expected ValueError, got IndexError",
            true_facts={
                "fault_class": "EMPTY_OR_NONE_GUARD",
                "arg_domain": "ZERO_OR_EMPTY",
                "error_kind": "EXCEPTION_RAISED",
                "witness_bucket": "EMPTY_INPUT",
            },
            buggy_source=buggy_split,
            fn_name="split_kv",
            prerequisites=("returns_2tuple",),
            candidates=split_patches,
            test_cases=(
                (("nosep", "="), ("RAISES", "ValueError")),
                ((" k = v=2 ", "="), ("k", "v=2")),
            ),
            canonical_patch_id="P2",
        )
    )

    # =====================================================================
    # Family 3 (dev): rate_bucket — refill_take(tokens, cap, add, take)
    # =====================================================================
    buggy_bucket = (
        "def refill_take(tokens, cap, add, take):\n"
        "    avail = tokens + add\n"
        "    if avail >= take:\n"
        "        return (True, avail - take)\n"
        "    return (False, avail)\n"
    )
    bucket_patches = (
        CandidatePatch(
            "P0",
            (
                "def refill_take(tokens, cap, add, take):\n"
                "    avail = min(cap, tokens + max(0, add))\n"
                "    if avail >= take:\n"
                "        return (True, avail - take)\n"
                "    return (False, avail)\n"
            ),
            ("returns_bool_int", "cap_before_take"),
        ),
        CandidatePatch(
            "P1",
            (
                "def refill_take(tokens, cap, add, take):\n"
                "    avail = tokens + max(0, add)\n"
                "    if avail >= take:\n"
                "        return (True, min(cap, avail - take))\n"
                "    return (False, min(cap, avail))\n"
            ),
            ("returns_bool_int", "cap_after_take"),
        ),
        CandidatePatch(
            "P2",
            (
                "def refill_take(tokens, cap, add, take):\n"
                "    avail = min(cap, tokens + max(0, add))\n"
                "    if avail > take:\n"
                "        return (True, avail - take)\n"
                "    return (False, avail)\n"
            ),
            ("returns_bool_int", "strict_reserve_gt"),
        ),
        CandidatePatch(
            "P3",
            (
                "def refill_take(tokens, cap, add, take):\n"
                "    return max(0, tokens + add - take)\n"
            ),
            ("returns_int_only",),
        ),
    )

    tasks.append(
        RepairTask(
            task_id="dev_bucket_01",
            family="rate_bucket",
            split="dev",
            mode="trace_disambiguated",
            failing_trace="FAIL refill_take(8, 10, 5, 11): expected (False, 10) [cap before take], got (True, 2)",
            true_facts={
                "fault_class": "OVERFLOW_OR_CAP",
                "arg_domain": "ABOVE_CAP",
                "error_kind": "INVARIANT_BROKEN",
                "witness_bucket": "HIGH_EDGE",
            },
            buggy_source=buggy_bucket,
            fn_name="refill_take",
            prerequisites=("returns_bool_int",),
            candidates=bucket_patches,
            test_cases=(
                ((8, 10, 5, 11), (False, 10)),
                ((5, 10, 5, 10), (True, 0)),
                ((3, 10, -2, 3), (True, 0)),
            ),
            canonical_patch_id="P0",
        )
    )
    tasks.append(
        RepairTask(
            task_id="dev_bucket_02",
            family="rate_bucket",
            split="dev",
            mode="trace_disambiguated",
            failing_trace="FAIL refill_take(8, 10, 5, 11): expected (True, 2) AND refill_take(8, 10, 5, 1): expected (True, 10)",
            true_facts={
                "fault_class": "STATE_MUTATION",
                "arg_domain": "ABOVE_CAP",
                "error_kind": "STATE_DRIFT",
                "witness_bucket": "HIGH_EDGE",
            },
            buggy_source=buggy_bucket,
            fn_name="refill_take",
            prerequisites=("returns_bool_int",),
            candidates=bucket_patches,
            test_cases=(
                ((8, 10, 5, 11), (True, 2)),
                ((8, 10, 5, 1), (True, 10)),
            ),
            canonical_patch_id="P1",
        )
    )
    tasks.append(
        RepairTask(
            task_id="dev_bucket_03",
            family="rate_bucket",
            split="dev",
            mode="trace_disambiguated",
            failing_trace="FAIL refill_take(5, 10, 5, 10): expected (False, 10) [strict > reserve], got (True, 0)",
            true_facts={
                "fault_class": "BOUNDARY_OFF_BY_ONE",
                "arg_domain": "EXACT_BOUNDARY",
                "error_kind": "INVARIANT_BROKEN",
                "witness_bucket": "HIGH_EDGE",
            },
            buggy_source=buggy_bucket,
            fn_name="refill_take",
            prerequisites=("returns_bool_int",),
            candidates=bucket_patches,
            test_cases=(
                ((5, 10, 5, 10), (False, 10)),
                ((5, 10, 5, 9), (True, 1)),
            ),
            canonical_patch_id="P2",
        )
    )

    # =====================================================================
    # Family 4 (dev + compositional_holdout): interval_merge — merge_spans(spans)
    # =====================================================================
    buggy_merge = (
        "def merge_spans(spans):\n"
        "    out = []\n"
        "    for a, b in spans:\n"
        "        if out and a < out[-1][1]:\n"
        "            out[-1] = (out[-1][0], max(out[-1][1], b))\n"
        "        else:\n"
        "            out.append((a, b))\n"
        "    return out\n"
    )
    merge_patches = (
        CandidatePatch(
            "P0",
            (
                "def merge_spans(spans):\n"
                "    out = []\n"
                "    for a, b in sorted(spans):\n"
                "        if out and a <= out[-1][1]:\n"
                "            out[-1] = (out[-1][0], max(out[-1][1], b))\n"
                "        else:\n"
                "            out.append((a, b))\n"
                "    return out\n"
            ),
            ("pure_no_mutate", "merges_touching"),
        ),
        CandidatePatch(
            "P1",
            (
                "def merge_spans(spans):\n"
                "    out = []\n"
                "    for a, b in sorted(spans):\n"
                "        if out and a < out[-1][1]:\n"
                "            out[-1] = (out[-1][0], max(out[-1][1], b))\n"
                "        else:\n"
                "            out.append((a, b))\n"
                "    return out\n"
            ),
            ("pure_no_mutate", "keeps_touching_separate"),
        ),
        CandidatePatch(
            "P2",
            (
                "def merge_spans(spans):\n"
                "    cleaned = [(min(a, b), max(a, b)) for a, b in spans if a != b]\n"
                "    out = []\n"
                "    for a, b in sorted(cleaned):\n"
                "        if out and a <= out[-1][1]:\n"
                "            out[-1] = (out[-1][0], max(out[-1][1], b))\n"
                "        else:\n"
                "            out.append((a, b))\n"
                "    return out\n"
            ),
            ("pure_no_mutate", "drops_empty_and_normalizes"),
        ),
        CandidatePatch(
            "P3",
            (
                "def merge_spans(spans):\n"
                "    spans.sort()\n"
                "    return spans\n"
            ),
            ("mutates_input",),
        ),
    )

    tasks.append(
        RepairTask(
            task_id="dev_merge_01",
            family="interval_merge",
            split="dev",
            mode="trace_disambiguated",
            failing_trace="FAIL merge_spans([(3, 5), (1, 3)]): expected [(1, 5)] (touching merged), got [(3, 5), (1, 3)]",
            true_facts={
                "fault_class": "BOUNDARY_OFF_BY_ONE",
                "arg_domain": "EXACT_BOUNDARY",
                "error_kind": "WRONG_VALUE",
                "witness_bucket": "INTERIOR",
            },
            buggy_source=buggy_merge,
            fn_name="merge_spans",
            prerequisites=("pure_no_mutate",),
            candidates=merge_patches,
            test_cases=(
                (([(3, 5), (1, 3)],), [(1, 5)]),
                (([(2, 2), (1, 4)],), [(1, 4)]),
                (([(5, 5)],), [(5, 5)]),
            ),
            canonical_patch_id="P0",
        )
    )
    tasks.append(
        RepairTask(
            task_id="comp_merge_02",
            family="interval_merge",
            split="compositional_holdout",
            mode="trace_disambiguated",
            failing_trace="FAIL merge_spans([(3, 5), (1, 3)]): expected [(1, 3), (3, 5)] (sorted, touching NOT merged)",
            true_facts={
                "fault_class": "ORDER_OR_STABILITY",
                "arg_domain": "EXACT_BOUNDARY",
                "error_kind": "WRONG_VALUE",
                "witness_bucket": "LOW_EDGE",
            },
            buggy_source=buggy_merge,
            fn_name="merge_spans",
            prerequisites=("pure_no_mutate",),
            candidates=merge_patches,
            test_cases=(
                (([(3, 5), (1, 3)],), [(1, 3), (3, 5)]),
                (([(3, 6), (1, 4)],), [(1, 6)]),
            ),
            canonical_patch_id="P1",
        )
    )
    tasks.append(
        RepairTask(
            task_id="comp_merge_03",
            family="interval_merge",
            split="compositional_holdout",
            mode="trace_disambiguated",
            failing_trace="FAIL merge_spans([(5, 5), (4, 1)]): expected [(1, 4)] (empty dropped, reversed normalized)",
            true_facts={
                "fault_class": "EMPTY_OR_NONE_GUARD",
                "arg_domain": "NEGATIVE",
                "error_kind": "INVARIANT_BROKEN",
                "witness_bucket": "EMPTY_INPUT",
            },
            buggy_source=buggy_merge,
            fn_name="merge_spans",
            prerequisites=("pure_no_mutate",),
            candidates=merge_patches,
            test_cases=(
                (([(5, 5), (4, 1)],), [(1, 4)]),
                (([(5, 5)],), []),
            ),
            canonical_patch_id="P2",
        )
    )

    # =====================================================================
    # Family 5 (STRICT FAMILY HOLDOUT): retry_backoff — next_delay(attempt, base, cap)
    # =====================================================================
    buggy_retry = (
        "def next_delay(attempt, base, cap):\n"
        "    return base * (2 ** attempt)\n"
    )
    retry_patches = (
        CandidatePatch(
            "P0",
            (
                "def next_delay(attempt, base, cap):\n"
                "    if attempt < 0:\n"
                "        return 0\n"
                "    return min(cap, base * (2 ** attempt))\n"
            ),
            ("deterministic_int", "zero_on_negative"),
        ),
        CandidatePatch(
            "P1",
            (
                "def next_delay(attempt, base, cap):\n"
                "    if attempt <= 0:\n"
                "        return min(cap, base)\n"
                "    return min(cap, base * (2 ** (attempt - 1)))\n"
            ),
            ("deterministic_int", "one_indexed_attempt"),
        ),
        CandidatePatch(
            "P2",
            (
                "def next_delay(attempt, base, cap):\n"
                "    if attempt < 0:\n"
                "        raise ValueError('negative attempt')\n"
                "    return min(cap, base * (2 ** attempt))\n"
            ),
            ("deterministic_int", "raises_on_negative"),
        ),
        CandidatePatch(
            "P3",
            (
                "def next_delay(attempt, base, cap):\n"
                "    return float(min(cap, base * (attempt + 1)))\n"
            ),
            ("returns_float",),
        ),
    )

    tasks.append(
        RepairTask(
            task_id="holdout_retry_01",
            family="retry_backoff",
            split="family_holdout",
            mode="trace_disambiguated",
            failing_trace="FAIL next_delay(-1, 10, 100): expected 0; next_delay(5, 10, 100): expected 100, got 320",
            true_facts={
                "fault_class": "OVERFLOW_OR_CAP",
                "arg_domain": "NEGATIVE",
                "error_kind": "WRONG_VALUE",
                "witness_bucket": "LOW_EDGE",
            },
            buggy_source=buggy_retry,
            fn_name="next_delay",
            prerequisites=("deterministic_int",),
            candidates=retry_patches,
            test_cases=(
                ((-1, 10, 100), 0),
                ((0, 10, 100), 10),
                ((2, 10, 100), 40),
                ((5, 10, 100), 100),
            ),
            canonical_patch_id="P0",
        )
    )
    tasks.append(
        RepairTask(
            task_id="holdout_retry_02",
            family="retry_backoff",
            split="family_holdout",
            mode="trace_disambiguated",
            failing_trace="FAIL next_delay(1, 10, 100): expected 10 (1-indexed attempt), got 20",
            true_facts={
                "fault_class": "BOUNDARY_OFF_BY_ONE",
                "arg_domain": "EXACT_BOUNDARY",
                "error_kind": "WRONG_VALUE",
                "witness_bucket": "LOW_EDGE",
            },
            buggy_source=buggy_retry,
            fn_name="next_delay",
            prerequisites=("deterministic_int",),
            candidates=retry_patches,
            test_cases=(
                ((1, 10, 100), 10),
                ((2, 10, 100), 20),
                ((6, 10, 100), 100),
            ),
            canonical_patch_id="P1",
        )
    )
    tasks.append(
        RepairTask(
            task_id="holdout_retry_03",
            family="retry_backoff",
            split="family_holdout",
            mode="b_unaided_solvable",
            failing_trace="FAIL next_delay(-1, 10, 100): expected ValueError, got 5.0",
            true_facts={
                "fault_class": "EMPTY_OR_NONE_GUARD",
                "arg_domain": "NEGATIVE",
                "error_kind": "EXCEPTION_RAISED",
                "witness_bucket": "LOW_EDGE",
            },
            buggy_source=buggy_retry,
            fn_name="next_delay",
            prerequisites=("deterministic_int", "raises_on_negative"),
            candidates=retry_patches,
            test_cases=(
                ((-1, 10, 100), ("RAISES", "ValueError")),
                ((0, 10, 100), 10),
                ((5, 10, 100), 100),
            ),
            canonical_patch_id="P2",
        )
    )

    # =====================================================================
    # Family 6 (STRICT FAMILY HOLDOUT): cache_evict — cache_state(ops, cap)
    # =====================================================================
    buggy_cache = (
        "def cache_state(ops, cap):\n"
        "    keys = []\n"
        "    for k in ops:\n"
        "        if k not in keys:\n"
        "            keys.append(k)\n"
        "        if len(keys) > cap:\n"
        "            keys.pop(0)\n"
        "    return keys\n"
    )
    cache_patches = (
        CandidatePatch(
            "P0",
            (
                "def cache_state(ops, cap):\n"
                "    if cap <= 0:\n"
                "        return []\n"
                "    keys = []\n"
                "    for k in ops:\n"
                "        if k in keys:\n"
                "            keys.remove(k)\n"
                "        keys.append(k)\n"
                "        if len(keys) > cap:\n"
                "            keys.pop(0)\n"
                "    return keys\n"
            ),
            ("preserves_list_order", "lru_eviction"),
        ),
        CandidatePatch(
            "P1",
            (
                "def cache_state(ops, cap):\n"
                "    if cap <= 0:\n"
                "        return []\n"
                "    keys = []\n"
                "    for k in ops:\n"
                "        if k not in keys:\n"
                "            if len(keys) >= cap:\n"
                "                keys.pop()\n"
                "            keys.append(k)\n"
                "    return keys\n"
            ),
            ("preserves_list_order", "lifo_eviction"),
        ),
        CandidatePatch(
            "P2",
            (
                "def cache_state(ops, cap):\n"
                "    if cap <= 0:\n"
                "        return []\n"
                "    keys = []\n"
                "    for k in ops:\n"
                "        if k not in keys:\n"
                "            if len(keys) < cap:\n"
                "                keys.append(k)\n"
                "    return keys\n"
            ),
            ("preserves_list_order", "no_evict_reject_new"),
        ),
        CandidatePatch(
            "P3",
            (
                "def cache_state(ops, cap):\n"
                "    return sorted(set(ops))[:cap]\n"
            ),
            ("sorts_alphabetically",),
        ),
    )

    tasks.append(
        RepairTask(
            task_id="holdout_cache_01",
            family="cache_evict",
            split="family_holdout",
            mode="trace_disambiguated",
            failing_trace="FAIL cache_state(['a', 'b', 'a', 'c'], 2): expected ['a', 'c'] (LRU refresh on hit), got ['b', 'c']",
            true_facts={
                "fault_class": "DELETION_OR_EVICTION",
                "arg_domain": "DUPLICATE_KEY",
                "error_kind": "STATE_DRIFT",
                "witness_bucket": "INTERIOR",
            },
            buggy_source=buggy_cache,
            fn_name="cache_state",
            prerequisites=("preserves_list_order",),
            candidates=cache_patches,
            test_cases=(
                ((["a", "b", "a", "c"], 2), ["a", "c"]),
                ((["x", "y", "z"], 2), ["y", "z"]),
                ((["a", "b"], 0), []),
            ),
            canonical_patch_id="P0",
        )
    )
    tasks.append(
        RepairTask(
            task_id="holdout_cache_02",
            family="cache_evict",
            split="family_holdout",
            mode="trace_disambiguated",
            failing_trace="FAIL cache_state(['a', 'b', 'c'], 2): expected ['a', 'c'] (LIFO evicts newest), got ['b', 'c']",
            true_facts={
                "fault_class": "SIGN_OR_DIRECTION",
                "arg_domain": "MONOTONE_SEQ",
                "error_kind": "STATE_DRIFT",
                "witness_bucket": "HIGH_EDGE",
            },
            buggy_source=buggy_cache,
            fn_name="cache_state",
            prerequisites=("preserves_list_order",),
            candidates=cache_patches,
            test_cases=(
                ((["a", "b", "c"], 2), ["a", "c"]),
                ((["a", "b", "a", "c"], 2), ["a", "c"]),
                ((["x", "y", "z"], 2), ["x", "z"]),
            ),
            canonical_patch_id="P1",
        )
    )
    tasks.append(
        RepairTask(
            task_id="holdout_cache_03",
            family="cache_evict",
            split="family_holdout",
            mode="trace_disambiguated",
            failing_trace="FAIL cache_state(['a', 'b', 'c'], 2): expected ['a', 'b'] (admit-once, reject when full), got ['b', 'c']",
            true_facts={
                "fault_class": "OVERFLOW_OR_CAP",
                "arg_domain": "ABOVE_CAP",
                "error_kind": "INVARIANT_BROKEN",
                "witness_bucket": "HIGH_EDGE",
            },
            buggy_source=buggy_cache,
            fn_name="cache_state",
            prerequisites=("preserves_list_order",),
            candidates=cache_patches,
            test_cases=(
                ((["a", "b", "c"], 2), ["a", "b"]),
                ((["z", "a", "b"], 2), ["z", "a"]),
                ((["a", "b"], 0), []),
            ),
            canonical_patch_id="P2",
        )
    )

    return tasks
