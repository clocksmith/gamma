#!/usr/bin/env python3
"""Deterministic parameterized generator for bits-coop-repair-v1 (12 executable Python families).

Scales the 18-task smoke fixture to 180 executable tasks across 12 distinct families:
  - 6 `dev` families (`range_clamp`, `parser_delim`, `rate_bucket`, `interval_merge`,
    `ring_window`, `version_cmp`), each supplying both `dev` tasks and `compositional_holdout`
    tasks (unseen fault-class x operand-regime combinations inside familiar families);
  - 6 strictly held-out `family_holdout` families (`retry_backoff`, `cache_evict`, `url_query`,
    `ledger_batch`, `text_wrap`, `cron_step`).

Key integrity properties:
  1. Per-instance seeded permutation of candidate patch slots (`P0..P3`) prevents Model A / B
     from cheating via fixed slot-index memorization; Model A must transmit semantic fault clues
     that Model B matches against candidate patch behavior.
  2. Parameterized numeric/string witness values generate distinct failing test traces per
     instance (never repeating identical trace strings across instances).
  3. Every generated task is executable Python with a failing `buggy_source` and a CANONICAL
     UNIQUE passing candidate patch f(x, y) (verifiable via `verifier.verify_unique_canonical_targets`).
"""
from __future__ import annotations

import hashlib
import json
import random
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from tasks import CandidatePatch, RepairTask

BENCHMARK_SEED = "bits-coop-repair-v1/scale-180/2026-11-29"

DEV_FAMILIES: tuple[str, ...] = (
    "range_clamp",
    "parser_delim",
    "rate_bucket",
    "interval_merge",
    "ring_window",
    "version_cmp",
)
HOLDOUT_FAMILIES: tuple[str, ...] = (
    "retry_backoff",
    "cache_evict",
    "url_query",
    "ledger_batch",
    "text_wrap",
    "cron_step",
)


def _permute_candidates(
    rng: random.Random,
    raw_candidates: tuple[tuple[str, tuple[str, ...]], ...],
    canonical_orig_idx: int,
) -> tuple[tuple[CandidatePatch, ...], str]:
    """Shuffle candidate patch order deterministically and assign fresh P0..P3 IDs."""
    order = list(range(len(raw_candidates)))
    rng.shuffle(order)
    patches: list[CandidatePatch] = []
    canonical_id = ""
    for new_idx, orig_idx in enumerate(order):
        pid = f"P{new_idx}"
        code, tags = raw_candidates[orig_idx]
        patches.append(CandidatePatch(patch_id=pid, code=code, prereq_tags=tags))
        if orig_idx == canonical_orig_idx:
            canonical_id = pid
    return tuple(patches), canonical_id


def _family_range_clamp(rng: random.Random) -> list[RepairTask]:
    buggy = (
        "def clamp_step(x, lo, hi, step):\n"
        "    if step <= 0:\n"
        "        return lo\n"
        "    if x < lo:\n"
        "        return lo\n"
        "    if x > hi:\n"
        "        return hi\n"
        "    return lo + ((x - lo) // step) * step\n"
    )
    raw = (
        (
            "def clamp_step(x, lo, hi, step):\n"
            "    if step <= 0:\n"
            "        raise ValueError('step must be positive')\n"
            "    if x <= lo:\n"
            "        return lo\n"
            "    if x >= hi:\n"
            "        return hi\n"
            "    return lo + ((x - lo) // step) * step\n",
            ("preserves_int_return", "strict_step_guard"),
        ),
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
            "    return lo + ((x - lo) // step) * step\n",
            ("preserves_int_return", "handles_swapped_bounds"),
        ),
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
            "    return min(hi, up)\n",
            ("preserves_int_return", "ceil_grid_alignment"),
        ),
        (
            "def clamp_step(x, lo, hi, step):\n"
            "    return float(max(lo, min(hi, x)))\n",
            ("returns_float",),
        ),
    )
    out: list[RepairTask] = []
    params = [(0, 10, 3, 7), (2, 20, 4, 11), (5, 35, 6, 19), (1, 17, 5, 8), (10, 50, 7, 25)]
    for i, (lo, hi, step, x) in enumerate(params):
        floor_v = lo + ((x - lo) // step) * step
        rem = (x - lo) % step
        ceil_v = min(hi, x + (step - rem) if rem else x)
        # Bug 0: strict step <= 0 raises ValueError
        cands, cid = _permute_candidates(rng, raw, 0)
        out.append(
            RepairTask(
                task_id=f"range_clamp_step_{i:02d}",
                family="range_clamp",
                split="dev",
                mode="trace_disambiguated",
                failing_trace=f"FAIL clamp_step({x}, {lo}, {hi}, 0): expected ValueError, got {lo}",
                true_facts={
                    "fault_class": "EMPTY_OR_NONE_GUARD",
                    "arg_domain": "ZERO_OR_EMPTY",
                    "error_kind": "EXCEPTION_RAISED",
                    "witness_bucket": "LOW_EDGE",
                },
                buggy_source=buggy,
                fn_name="clamp_step",
                prerequisites=("preserves_int_return",),
                candidates=cands,
                test_cases=(
                    ((x, lo, hi, 0), ("RAISES", "ValueError")),
                    ((x, lo, hi, step), floor_v),
                    ((lo - 3, lo, hi, step), lo),
                    ((hi + 5, lo, hi, step), hi),
                ),
                canonical_patch_id=cid,
            )
        )
        # Bug 1: swapped bounds
        cands, cid = _permute_candidates(rng, raw, 1)
        out.append(
            RepairTask(
                task_id=f"range_clamp_swap_{i:02d}",
                family="range_clamp",
                split="dev" if i < 4 else "compositional_holdout",
                mode="trace_disambiguated",
                failing_trace=f"FAIL clamp_step({x}, {hi}, {lo}, {step}): expected {floor_v} (swapped bounds), got {hi}",
                true_facts={
                    "fault_class": "SIGN_OR_DIRECTION",
                    "arg_domain": "NEGATIVE",
                    "error_kind": "WRONG_VALUE",
                    "witness_bucket": "INTERIOR",
                },
                buggy_source=buggy,
                fn_name="clamp_step",
                prerequisites=("preserves_int_return",),
                candidates=cands,
                test_cases=(
                    ((x, hi, lo, step), floor_v),
                    ((x, lo, hi, step), floor_v),
                    ((x, lo, hi, 0), lo),
                ),
                canonical_patch_id=cid,
            )
        )
        # Bug 2: ceil alignment (i==4 is b_unaided_solvable, i==3 is compositional_holdout)
        is_unaided = i == 4
        cands, cid = _permute_candidates(rng, raw, 2)
        out.append(
            RepairTask(
                task_id=f"range_clamp_ceil_{i:02d}",
                family="range_clamp",
                split="compositional_holdout" if i == 3 else "dev",
                mode="b_unaided_solvable" if is_unaided else "trace_disambiguated",
                failing_trace=f"FAIL clamp_step({x}, {lo}, {hi}, {step}): expected {ceil_v} (ceil step), got {floor_v}",
                true_facts={
                    "fault_class": "ROUNDING_OR_PRECISION",
                    "arg_domain": "MIXED_NORMAL",
                    "error_kind": "WRONG_VALUE",
                    "witness_bucket": "INTERIOR",
                },
                buggy_source=buggy,
                fn_name="clamp_step",
                prerequisites=("preserves_int_return", "ceil_grid_alignment") if is_unaided else ("preserves_int_return",),
                candidates=cands,
                test_cases=(
                    ((x, lo, hi, step), ceil_v),
                    ((lo + step, lo, hi, step), lo + step),
                    ((hi, lo, hi, step), hi),
                    ((x, lo, hi, 0), lo),
                ),
                canonical_patch_id=cid,
            )
        )
    return out


def _family_parser_delim(rng: random.Random) -> list[RepairTask]:
    buggy = (
        "def split_kv(line, sep):\n"
        "    parts = line.split(sep)\n"
        "    return (parts[0], parts[1])\n"
    )
    raw = (
        (
            "def split_kv(line, sep):\n"
            "    if sep not in line:\n"
            "        return (line, '')\n"
            "    k, v = line.split(sep, 1)\n"
            "    return (k, v)\n",
            ("returns_2tuple", "split_first_sep"),
        ),
        (
            "def split_kv(line, sep):\n"
            "    if sep not in line:\n"
            "        return (line, '')\n"
            "    k, v = line.rsplit(sep, 1)\n"
            "    return (k, v)\n",
            ("returns_2tuple", "split_last_sep"),
        ),
        (
            "def split_kv(line, sep):\n"
            "    if not line or sep not in line:\n"
            "        raise ValueError('missing separator')\n"
            "    k, v = line.split(sep, 1)\n"
            "    return (k.strip(), v.strip())\n",
            ("returns_2tuple", "strict_missing_sep"),
        ),
        (
            "def split_kv(line, sep):\n"
            "    return line.split(sep)\n",
            ("returns_list",),
        ),
    )
    out: list[RepairTask] = []
    params = [("=", "a", "b", "c"), (":", "host", "port", "path"), ("/", "usr", "local", "bin"), ("|", "x1", "y2", "z3"), (",", "k0", "v1", "v2")]
    for i, (sep, a, b, c) in enumerate(params):
        s3 = f"{a}{sep}{b}{sep}{c}"
        # Bug 0: split first
        cands, cid = _permute_candidates(rng, raw, 0)
        out.append(
            RepairTask(
                task_id=f"parser_delim_first_{i:02d}",
                family="parser_delim",
                split="dev",
                mode="trace_disambiguated",
                failing_trace=f"FAIL split_kv({s3!r}, {sep!r}): expected ({a!r}, {f'{b}{sep}{c}'!r}), got ({a!r}, {b!r})",
                true_facts={
                    "fault_class": "ORDER_OR_STABILITY",
                    "arg_domain": "MULTI_SEGMENT",
                    "error_kind": "WRONG_VALUE",
                    "witness_bucket": "LOW_EDGE",
                },
                buggy_source=buggy,
                fn_name="split_kv",
                prerequisites=("returns_2tuple",),
                candidates=cands,
                test_cases=(
                    ((s3, sep), (a, f"{b}{sep}{c}")),
                    ((f"bare{i}", sep), (f"bare{i}", "")),
                    ((f"{a}{sep}{b}", sep), (a, b)),
                ),
                canonical_patch_id=cid,
            )
        )
        # Bug 1: split last
        is_unaided = i == 4
        cands, cid = _permute_candidates(rng, raw, 1)
        out.append(
            RepairTask(
                task_id=f"parser_delim_last_{i:02d}",
                family="parser_delim",
                split="compositional_holdout" if i == 3 else "dev",
                mode="b_unaided_solvable" if is_unaided else "trace_disambiguated",
                failing_trace=f"FAIL split_kv({s3!r}, {sep!r}): expected ({f'{a}{sep}{b}'!r}, {c!r}), got ({a!r}, {b!r})",
                true_facts={
                    "fault_class": "SIGN_OR_DIRECTION",
                    "arg_domain": "MULTI_SEGMENT",
                    "error_kind": "WRONG_VALUE",
                    "witness_bucket": "HIGH_EDGE",
                },
                buggy_source=buggy,
                fn_name="split_kv",
                prerequisites=("returns_2tuple", "split_last_sep") if is_unaided else ("returns_2tuple",),
                candidates=cands,
                test_cases=(
                    ((s3, sep), (f"{a}{sep}{b}", c)),
                    ((f"bare{i}", sep), (f"bare{i}", "")),
                ),
                canonical_patch_id=cid,
            )
        )
        # Bug 2: strict missing sep raises ValueError
        cands, cid = _permute_candidates(rng, raw, 2)
        out.append(
            RepairTask(
                task_id=f"parser_delim_strict_{i:02d}",
                family="parser_delim",
                split="compositional_holdout" if i == 4 else "dev",
                mode="trace_disambiguated",
                failing_trace=f"FAIL split_kv('nosep_{i}', {sep!r}): expected ValueError, got IndexError",
                true_facts={
                    "fault_class": "EMPTY_OR_NONE_GUARD",
                    "arg_domain": "ZERO_OR_EMPTY",
                    "error_kind": "EXCEPTION_RAISED",
                    "witness_bucket": "EMPTY_INPUT",
                },
                buggy_source=buggy,
                fn_name="split_kv",
                prerequisites=("returns_2tuple",),
                candidates=cands,
                test_cases=(
                    ((f"nosep_{i}", sep), ("RAISES", "ValueError")),
                    ((f" {a} {sep} {b}{sep}{c} ", sep), (a, f"{b}{sep}{c}")),
                ),
                canonical_patch_id=cid,
            )
        )
    return out


def _family_rate_bucket(rng: random.Random) -> list[RepairTask]:
    buggy = (
        "def refill_take(tokens, cap, add, take):\n"
        "    avail = tokens + add\n"
        "    if avail >= take:\n"
        "        return (True, avail - take)\n"
        "    return (False, avail)\n"
    )
    raw = (
        (
            "def refill_take(tokens, cap, add, take):\n"
            "    avail = min(cap, tokens + max(0, add))\n"
            "    if avail >= take:\n"
            "        return (True, avail - take)\n"
            "    return (False, avail)\n",
            ("returns_bool_int", "cap_before_take"),
        ),
        (
            "def refill_take(tokens, cap, add, take):\n"
            "    avail = tokens + max(0, add)\n"
            "    if avail >= take:\n"
            "        return (True, min(cap, avail - take))\n"
            "    return (False, min(cap, avail))\n",
            ("returns_bool_int", "cap_after_take"),
        ),
        (
            "def refill_take(tokens, cap, add, take):\n"
            "    avail = min(cap, tokens + max(0, add))\n"
            "    if avail > take:\n"
            "        return (True, avail - take)\n"
            "    return (False, avail)\n",
            ("returns_bool_int", "strict_reserve_gt"),
        ),
        (
            "def refill_take(tokens, cap, add, take):\n"
            "    return max(0, tokens + add - take)\n",
            ("returns_int_only",),
        ),
    )
    out: list[RepairTask] = []
    params = [(8, 10, 5), (12, 15, 6), (20, 25, 10), (7, 12, 8), (15, 20, 9)]
    for i, (tok, cap, add) in enumerate(params):
        over_take = cap + 1
        # Bug 0: cap before take
        cands, cid = _permute_candidates(rng, raw, 0)
        out.append(
            RepairTask(
                task_id=f"rate_bucket_capbefore_{i:02d}",
                family="rate_bucket",
                split="dev",
                mode="trace_disambiguated",
                failing_trace=f"FAIL refill_take({tok}, {cap}, {add}, {over_take}): expected (False, {cap}) [cap before take], got (True, {tok + add - over_take})",
                true_facts={
                    "fault_class": "OVERFLOW_OR_CAP",
                    "arg_domain": "ABOVE_CAP",
                    "error_kind": "INVARIANT_BROKEN",
                    "witness_bucket": "HIGH_EDGE",
                },
                buggy_source=buggy,
                fn_name="refill_take",
                prerequisites=("returns_bool_int",),
                candidates=cands,
                test_cases=(
                    ((tok, cap, add, over_take), (False, cap)),
                    ((cap - add, cap, add, cap), (True, 0)),
                    ((3, cap, -2, 3), (True, 0)),
                ),
                canonical_patch_id=cid,
            )
        )
        # Bug 1: cap after take
        is_unaided = i == 4
        cands, cid = _permute_candidates(rng, raw, 1)
        out.append(
            RepairTask(
                task_id=f"rate_bucket_capafter_{i:02d}",
                family="rate_bucket",
                split="compositional_holdout" if i == 3 else "dev",
                mode="b_unaided_solvable" if is_unaided else "trace_disambiguated",
                failing_trace=f"FAIL refill_take({tok}, {cap}, {add}, 1): expected (True, {cap}) [cap after take], got (True, {tok + add - 1})",
                true_facts={
                    "fault_class": "STATE_MUTATION",
                    "arg_domain": "ABOVE_CAP",
                    "error_kind": "STATE_DRIFT",
                    "witness_bucket": "HIGH_EDGE",
                },
                buggy_source=buggy,
                fn_name="refill_take",
                prerequisites=("returns_bool_int", "cap_after_take") if is_unaided else ("returns_bool_int",),
                candidates=cands,
                test_cases=(
                    ((tok, cap, add, over_take), (True, tok + add - over_take)),
                    ((tok, cap, add, 1), (True, cap)),
                ),
                canonical_patch_id=cid,
            )
        )
        # Bug 2: strict > reserve
        cands, cid = _permute_candidates(rng, raw, 2)
        out.append(
            RepairTask(
                task_id=f"rate_bucket_strictgt_{i:02d}",
                family="rate_bucket",
                split="compositional_holdout" if i == 4 else "dev",
                mode="trace_disambiguated",
                failing_trace=f"FAIL refill_take({cap - add}, {cap}, {add}, {cap}): expected (False, {cap}) [strict > reserve], got (True, 0)",
                true_facts={
                    "fault_class": "BOUNDARY_OFF_BY_ONE",
                    "arg_domain": "EXACT_BOUNDARY",
                    "error_kind": "INVARIANT_BROKEN",
                    "witness_bucket": "HIGH_EDGE",
                },
                buggy_source=buggy,
                fn_name="refill_take",
                prerequisites=("returns_bool_int",),
                candidates=cands,
                test_cases=(
                    ((cap - add, cap, add, cap), (False, cap)),
                    ((cap - add, cap, add, cap - 1), (True, 1)),
                ),
                canonical_patch_id=cid,
            )
        )
    return out


def _family_interval_merge(rng: random.Random) -> list[RepairTask]:
    buggy = (
        "def merge_spans(spans):\n"
        "    out = []\n"
        "    for a, b in spans:\n"
        "        if out and a < out[-1][1]:\n"
        "            out[-1] = (out[-1][0], max(out[-1][1], b))\n"
        "        else:\n"
        "            out.append((a, b))\n"
        "    return out\n"
    )
    raw = (
        (
            "def merge_spans(spans):\n"
            "    out = []\n"
            "    for a, b in sorted(spans):\n"
            "        if out and a <= out[-1][1]:\n"
            "            out[-1] = (out[-1][0], max(out[-1][1], b))\n"
            "        else:\n"
            "            out.append((a, b))\n"
            "    return out\n",
            ("pure_no_mutate", "merges_touching"),
        ),
        (
            "def merge_spans(spans):\n"
            "    out = []\n"
            "    for a, b in sorted(spans):\n"
            "        if out and a < out[-1][1]:\n"
            "            out[-1] = (out[-1][0], max(out[-1][1], b))\n"
            "        else:\n"
            "            out.append((a, b))\n"
            "    return out\n",
            ("pure_no_mutate", "keeps_touching_separate"),
        ),
        (
            "def merge_spans(spans):\n"
            "    cleaned = [(min(a, b), max(a, b)) for a, b in spans if a != b]\n"
            "    out = []\n"
            "    for a, b in sorted(cleaned):\n"
            "        if out and a <= out[-1][1]:\n"
            "            out[-1] = (out[-1][0], max(out[-1][1], b))\n"
            "        else:\n"
            "            out.append((a, b))\n"
            "    return out\n",
            ("pure_no_mutate", "drops_empty_and_normalizes"),
        ),
        (
            "def merge_spans(spans):\n"
            "    spans.sort()\n"
            "    return spans\n",
            ("mutates_input",),
        ),
    )
    out: list[RepairTask] = []
    params = [(1, 3, 5), (2, 6, 9), (0, 4, 8), (5, 10, 14), (3, 7, 12)]
    for i, (a, m, b) in enumerate(params):
        # Bug 0: merges touching
        cands, cid = _permute_candidates(rng, raw, 0)
        out.append(
            RepairTask(
                task_id=f"interval_merge_touch_{i:02d}",
                family="interval_merge",
                split="dev",
                mode="trace_disambiguated",
                failing_trace=f"FAIL merge_spans([({m}, {b}), ({a}, {m})]): expected [({a}, {b})] (touching merged), got [({m}, {b}), ({a}, {m})]",
                true_facts={
                    "fault_class": "BOUNDARY_OFF_BY_ONE",
                    "arg_domain": "EXACT_BOUNDARY",
                    "error_kind": "WRONG_VALUE",
                    "witness_bucket": "INTERIOR",
                },
                buggy_source=buggy,
                fn_name="merge_spans",
                prerequisites=("pure_no_mutate",),
                candidates=cands,
                test_cases=(
                    (([(m, b), (a, m)],), [(a, b)]),
                    (([(b, b)],), [(b, b)]),
                ),
                canonical_patch_id=cid,
            )
        )
        # Bug 1: keeps touching separate
        cands, cid = _permute_candidates(rng, raw, 1)
        out.append(
            RepairTask(
                task_id=f"interval_merge_sep_{i:02d}",
                family="interval_merge",
                split="compositional_holdout" if i >= 3 else "dev",
                mode="trace_disambiguated",
                failing_trace=f"FAIL merge_spans([({m}, {b}), ({a}, {m})]): expected [({a}, {m}), ({m}, {b})] (sorted, touching NOT merged)",
                true_facts={
                    "fault_class": "ORDER_OR_STABILITY",
                    "arg_domain": "EXACT_BOUNDARY",
                    "error_kind": "WRONG_VALUE",
                    "witness_bucket": "LOW_EDGE",
                },
                buggy_source=buggy,
                fn_name="merge_spans",
                prerequisites=("pure_no_mutate",),
                candidates=cands,
                test_cases=(
                    (([(m, b), (a, m)],), [(a, m), (m, b)]),
                    (([(m, b), (a, m + 1)],), [(a, b)]),
                ),
                canonical_patch_id=cid,
            )
        )
        # Bug 2: drops empty and normalizes reversed
        is_unaided = i == 4
        cands, cid = _permute_candidates(rng, raw, 2)
        out.append(
            RepairTask(
                task_id=f"interval_merge_norm_{i:02d}",
                family="interval_merge",
                split="compositional_holdout" if i == 3 else "dev",
                mode="b_unaided_solvable" if is_unaided else "trace_disambiguated",
                failing_trace=f"FAIL merge_spans([({b}, {b}), ({m}, {a})]): expected [({a}, {m})] (empty dropped, reversed normalized)",
                true_facts={
                    "fault_class": "EMPTY_OR_NONE_GUARD",
                    "arg_domain": "NEGATIVE",
                    "error_kind": "INVARIANT_BROKEN",
                    "witness_bucket": "EMPTY_INPUT",
                },
                buggy_source=buggy,
                fn_name="merge_spans",
                prerequisites=("pure_no_mutate", "drops_empty_and_normalizes") if is_unaided else ("pure_no_mutate",),
                candidates=cands,
                test_cases=(
                    (([(b, b), (m, a)],), [(a, m)]),
                    (([(b, b)],), []),
                ),
                canonical_patch_id=cid,
            )
        )
    return out


def _family_ring_window(rng: random.Random) -> list[RepairTask]:
    """Dev family 5: sliding_avg(vals, k) — moving window mean."""
    buggy = (
        "def sliding_avg(vals, k):\n"
        "    return [sum(vals[i:i+k]) // k for i in range(len(vals) - k)]\n"
    )
    raw = (
        (
            "def sliding_avg(vals, k):\n"
            "    if k <= 0:\n"
            "        raise ValueError('k must be positive')\n"
            "    if len(vals) < k:\n"
            "        return []\n"
            "    return [sum(vals[i:i+k]) // k for i in range(len(vals) - k + 1)]\n",
            ("pure_no_mutate", "inclusive_last_window_floor"),
        ),
        (
            "def sliding_avg(vals, k):\n"
            "    if k <= 0:\n"
            "        raise ValueError('k must be positive')\n"
            "    if len(vals) < k:\n"
            "        return []\n"
            "    return [round(sum(vals[i:i+k]) / k, 2) for i in range(len(vals) - k + 1)]\n",
            ("pure_no_mutate", "rounded_float_window"),
        ),
        (
            "def sliding_avg(vals, k):\n"
            "    if k <= 0 or not vals:\n"
            "        return []\n"
            "    out = []\n"
            "    for i in range(len(vals)):\n"
            "        w = vals[max(0, i - k + 1):i + 1]\n"
            "        out.append(sum(w) // len(w))\n"
            "    return out\n",
            ("pure_no_mutate", "warmup_prefix_floor"),
        ),
        (
            "def sliding_avg(vals, k):\n"
            "    vals.sort()\n"
            "    return [vals[0]] if vals else []\n",
            ("mutates_input",),
        ),
    )
    out: list[RepairTask] = []
    params = [([2, 5, 8, 11], 2), ([1, 4, 7, 10, 13], 3), ([3, 6, 9, 12], 2), ([5, 8, 14, 17], 3), ([4, 9, 15, 20], 2)]
    for i, (vals, k) in enumerate(params):
        inc_floor = [sum(vals[j : j + k]) // k for j in range(len(vals) - k + 1)]
        inc_float = [round(sum(vals[j : j + k]) / k, 2) for j in range(len(vals) - k + 1)]
        warmup = [sum(vals[max(0, j - k + 1) : j + 1]) // len(vals[max(0, j - k + 1) : j + 1]) for j in range(len(vals))]
        buggy_out = [sum(vals[j : j + k]) // k for j in range(len(vals) - k)]
        # Bug 0: off-by-one missing final window (floor int)
        cands, cid = _permute_candidates(rng, raw, 0)
        out.append(
            RepairTask(
                task_id=f"ring_window_inc_{i:02d}",
                family="ring_window",
                split="dev",
                mode="trace_disambiguated",
                failing_trace=f"FAIL sliding_avg({vals}, {k}): expected {inc_floor} (include final window), got {buggy_out}",
                true_facts={
                    "fault_class": "BOUNDARY_OFF_BY_ONE",
                    "arg_domain": "EXACT_BOUNDARY",
                    "error_kind": "WRONG_VALUE",
                    "witness_bucket": "HIGH_EDGE",
                },
                buggy_source=buggy,
                fn_name="sliding_avg",
                prerequisites=("pure_no_mutate",),
                candidates=cands,
                test_cases=(
                    ((vals, k), inc_floor),
                    ((vals[:1], k), []),
                    ((vals, 0), ("RAISES", "ValueError")),
                ),
                canonical_patch_id=cid,
            )
        )
        # Bug 1: rounded float division
        is_unaided = i == 4
        cands, cid = _permute_candidates(rng, raw, 1)
        out.append(
            RepairTask(
                task_id=f"ring_window_float_{i:02d}",
                family="ring_window",
                split="compositional_holdout" if i == 3 else "dev",
                mode="b_unaided_solvable" if is_unaided else "trace_disambiguated",
                failing_trace=f"FAIL sliding_avg({vals}, {k}): expected {inc_float} (2dp float mean), got {buggy_out}",
                true_facts={
                    "fault_class": "ROUNDING_OR_PRECISION",
                    "arg_domain": "MIXED_NORMAL",
                    "error_kind": "WRONG_VALUE",
                    "witness_bucket": "INTERIOR",
                },
                buggy_source=buggy,
                fn_name="sliding_avg",
                prerequisites=("pure_no_mutate", "rounded_float_window") if is_unaided else ("pure_no_mutate",),
                candidates=cands,
                test_cases=(
                    ((vals, k), inc_float),
                    ((vals[:1], k), []),
                    ((vals, 0), ("RAISES", "ValueError")),
                ),
                canonical_patch_id=cid,
            )
        )
        # Bug 2: warmup prefix + empty/k<=0 returns []
        cands, cid = _permute_candidates(rng, raw, 2)
        out.append(
            RepairTask(
                task_id=f"ring_window_warmup_{i:02d}",
                family="ring_window",
                split="compositional_holdout" if i == 4 else "dev",
                mode="trace_disambiguated",
                failing_trace=f"FAIL sliding_avg({vals}, {k}): expected {warmup} (prefix warmup, [] on k<=0), got {buggy_out}",
                true_facts={
                    "fault_class": "EMPTY_OR_NONE_GUARD",
                    "arg_domain": "ZERO_OR_EMPTY",
                    "error_kind": "WRONG_VALUE",
                    "witness_bucket": "LOW_EDGE",
                },
                buggy_source=buggy,
                fn_name="sliding_avg",
                prerequisites=("pure_no_mutate",),
                candidates=cands,
                test_cases=(
                    ((vals, k), warmup),
                    ((vals, 0), []),
                    (([], k), []),
                ),
                canonical_patch_id=cid,
            )
        )
    return out


def _family_version_cmp(rng: random.Random) -> list[RepairTask]:
    """Dev family 6: cmp_semver(a, b) -> -1 | 0 | 1."""
    buggy = (
        "def cmp_semver(a, b):\n"
        "    if a < b:\n"
        "        return -1\n"
        "    if a > b:\n"
        "        return 1\n"
        "    return 0\n"
    )
    raw = (
        (
            "def cmp_semver(a, b):\n"
            "    pa = [int(x) for x in a.split('.')]\n"
            "    pb = [int(x) for x in b.split('.')]\n"
            "    n = max(len(pa), len(pb))\n"
            "    pa += [0] * (n - len(pa))\n"
            "    pb += [0] * (n - len(pb))\n"
            "    return -1 if pa < pb else (1 if pa > pb else 0)\n",
            ("returns_sign_int", "numeric_zero_pad"),
        ),
        (
            "def cmp_semver(a, b):\n"
            "    def parse(s):\n"
            "        core, _, pre = s.partition('-')\n"
            "        nums = [int(x) for x in core.split('.')]\n"
            "        return (nums, 0 if pre else 1, pre)\n"
            "    pa, pb = parse(a), parse(b)\n"
            "    return -1 if pa < pb else (1 if pa > pb else 0)\n",
            ("returns_sign_int", "prerelease_lower"),
        ),
        (
            "def cmp_semver(a, b):\n"
            "    if not a or not b:\n"
            "        raise ValueError('empty version')\n"
            "    pa = [int(x) for x in a.split('.')]\n"
            "    pb = [int(x) for x in b.split('.')]\n"
            "    if len(pa) != len(pb):\n"
            "        raise ValueError('segment count mismatch')\n"
            "    return -1 if pa < pb else (1 if pa > pb else 0)\n",
            ("returns_sign_int", "strict_equal_segments"),
        ),
        (
            "def cmp_semver(a, b):\n"
            "    return a == b\n",
            ("returns_bool",),
        ),
    )
    out: list[RepairTask] = []
    params = [("1.2", "1.10"), ("2.9", "2.11"), ("0.3", "0.12"), ("3.4", "3.20"), ("4.8", "4.15")]
    for i, (v1, v2) in enumerate(params):
        # Bug 0: numeric comparison + zero-pad missing patch
        cands, cid = _permute_candidates(rng, raw, 0)
        out.append(
            RepairTask(
                task_id=f"version_cmp_pad_{i:02d}",
                family="version_cmp",
                split="dev",
                mode="trace_disambiguated",
                failing_trace=f"FAIL cmp_semver({v1!r}, {v2!r}): expected -1 (numeric) and cmp_semver({v1!r}, '{v1}.0') == 0, got 1",
                true_facts={
                    "fault_class": "ORDER_OR_STABILITY",
                    "arg_domain": "MULTI_SEGMENT",
                    "error_kind": "WRONG_VALUE",
                    "witness_bucket": "INTERIOR",
                },
                buggy_source=buggy,
                fn_name="cmp_semver",
                prerequisites=("returns_sign_int",),
                candidates=cands,
                test_cases=(
                    ((v1, v2), -1),
                    ((v1, f"{v1}.0"), 0),
                    ((v2, v1), 1),
                ),
                canonical_patch_id=cid,
            )
        )
        # Bug 1: prerelease sorts below release
        is_unaided = i == 4
        cands, cid = _permute_candidates(rng, raw, 1)
        out.append(
            RepairTask(
                task_id=f"version_cmp_pre_{i:02d}",
                family="version_cmp",
                split="compositional_holdout" if i == 3 else "dev",
                mode="b_unaided_solvable" if is_unaided else "trace_disambiguated",
                failing_trace=f"FAIL cmp_semver('{v1}.0-alpha', '{v1}.0'): expected -1 (prerelease < release), got 1",
                true_facts={
                    "fault_class": "SIGN_OR_DIRECTION",
                    "arg_domain": "MULTI_SEGMENT",
                    "error_kind": "WRONG_VALUE",
                    "witness_bucket": "LOW_EDGE",
                },
                buggy_source=buggy,
                fn_name="cmp_semver",
                prerequisites=("returns_sign_int", "prerelease_lower") if is_unaided else ("returns_sign_int",),
                candidates=cands,
                test_cases=(
                    ((f"{v1}.0-alpha", f"{v1}.0"), -1),
                    ((f"{v1}.0", f"{v1}.0-beta"), 1),
                    ((f"{v1}.0", f"{v2}.0"), -1),
                ),
                canonical_patch_id=cid,
            )
        )
        # Bug 2: strict equal segments / empty raises ValueError
        cands, cid = _permute_candidates(rng, raw, 2)
        out.append(
            RepairTask(
                task_id=f"version_cmp_strict_{i:02d}",
                family="version_cmp",
                split="compositional_holdout" if i == 4 else "dev",
                mode="trace_disambiguated",
                failing_trace=f"FAIL cmp_semver({v1!r}, '{v1}.0'): expected ValueError (segment mismatch), got -1",
                true_facts={
                    "fault_class": "EMPTY_OR_NONE_GUARD",
                    "arg_domain": "ZERO_OR_EMPTY",
                    "error_kind": "EXCEPTION_RAISED",
                    "witness_bucket": "EMPTY_INPUT",
                },
                buggy_source=buggy,
                fn_name="cmp_semver",
                prerequisites=("returns_sign_int",),
                candidates=cands,
                test_cases=(
                    ((v1, f"{v1}.0"), ("RAISES", "ValueError")),
                    (("", v1), ("RAISES", "ValueError")),
                    ((v1, v2), -1),
                ),
                canonical_patch_id=cid,
            )
        )
    return out


# =========================================================================
# 6 STRICTLY HELD-OUT FAMILIES (`family_holdout`)
# =========================================================================


def _family_retry_backoff(rng: random.Random) -> list[RepairTask]:
    buggy = (
        "def next_delay(attempt, base, cap):\n"
        "    return base * (2 ** attempt)\n"
    )
    raw = (
        (
            "def next_delay(attempt, base, cap):\n"
            "    if attempt < 0:\n"
            "        return 0\n"
            "    return min(cap, base * (2 ** attempt))\n",
            ("deterministic_int", "zero_on_negative"),
        ),
        (
            "def next_delay(attempt, base, cap):\n"
            "    if attempt <= 0:\n"
            "        return min(cap, base)\n"
            "    return min(cap, base * (2 ** (attempt - 1)))\n",
            ("deterministic_int", "one_indexed_attempt"),
        ),
        (
            "def next_delay(attempt, base, cap):\n"
            "    if attempt < 0:\n"
            "        raise ValueError('negative attempt')\n"
            "    return min(cap, base * (2 ** attempt))\n",
            ("deterministic_int", "raises_on_negative"),
        ),
        (
            "def next_delay(attempt, base, cap):\n"
            "    return float(min(cap, base * (attempt + 1)))\n",
            ("returns_float",),
        ),
    )
    out: list[RepairTask] = []
    params = [(10, 100), (5, 60), (25, 250), (15, 180), (8, 90)]
    for i, (base, cap) in enumerate(params):
        cands, cid = _permute_candidates(rng, raw, 0)
        out.append(
            RepairTask(
                task_id=f"holdout_retry_cap_{i:02d}",
                family="retry_backoff",
                split="family_holdout",
                mode="trace_disambiguated",
                failing_trace=f"FAIL next_delay(-1, {base}, {cap}): expected 0; next_delay(5, {base}, {cap}): expected {cap}, got {base * 32}",
                true_facts={
                    "fault_class": "OVERFLOW_OR_CAP",
                    "arg_domain": "NEGATIVE",
                    "error_kind": "WRONG_VALUE",
                    "witness_bucket": "LOW_EDGE",
                },
                buggy_source=buggy,
                fn_name="next_delay",
                prerequisites=("deterministic_int",),
                candidates=cands,
                test_cases=(
                    ((-1, base, cap), 0),
                    ((0, base, cap), base),
                    ((2, base, cap), min(cap, base * 4)),
                    ((5, base, cap), cap),
                ),
                canonical_patch_id=cid,
            )
        )
        cands, cid = _permute_candidates(rng, raw, 1)
        out.append(
            RepairTask(
                task_id=f"holdout_retry_oneidx_{i:02d}",
                family="retry_backoff",
                split="family_holdout",
                mode="trace_disambiguated",
                failing_trace=f"FAIL next_delay(1, {base}, {cap}): expected {base} (1-indexed attempt), got {base * 2}",
                true_facts={
                    "fault_class": "BOUNDARY_OFF_BY_ONE",
                    "arg_domain": "EXACT_BOUNDARY",
                    "error_kind": "WRONG_VALUE",
                    "witness_bucket": "LOW_EDGE",
                },
                buggy_source=buggy,
                fn_name="next_delay",
                prerequisites=("deterministic_int",),
                candidates=cands,
                test_cases=(
                    ((1, base, cap), base),
                    ((2, base, cap), min(cap, base * 2)),
                    ((6, base, cap), cap),
                ),
                canonical_patch_id=cid,
            )
        )
        is_unaided = i == 4
        cands, cid = _permute_candidates(rng, raw, 2)
        out.append(
            RepairTask(
                task_id=f"holdout_retry_raise_{i:02d}",
                family="retry_backoff",
                split="family_holdout",
                mode="b_unaided_solvable" if is_unaided else "trace_disambiguated",
                failing_trace=f"FAIL next_delay(-1, {base}, {cap}): expected ValueError, got {base / 2}",
                true_facts={
                    "fault_class": "EMPTY_OR_NONE_GUARD",
                    "arg_domain": "NEGATIVE",
                    "error_kind": "EXCEPTION_RAISED",
                    "witness_bucket": "LOW_EDGE",
                },
                buggy_source=buggy,
                fn_name="next_delay",
                prerequisites=("deterministic_int", "raises_on_negative") if is_unaided else ("deterministic_int",),
                candidates=cands,
                test_cases=(
                    ((-1, base, cap), ("RAISES", "ValueError")),
                    ((0, base, cap), base),
                    ((5, base, cap), cap),
                ),
                canonical_patch_id=cid,
            )
        )
    return out


def _family_cache_evict(rng: random.Random) -> list[RepairTask]:
    buggy = (
        "def cache_state(ops, cap):\n"
        "    keys = []\n"
        "    for k in ops:\n"
        "        if k not in keys:\n"
        "            keys.append(k)\n"
        "        if len(keys) > cap:\n"
        "            keys.pop(0)\n"
        "    return keys\n"
    )
    raw = (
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
            "    return keys\n",
            ("preserves_list_order", "lru_eviction"),
        ),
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
            "    return keys\n",
            ("preserves_list_order", "lifo_eviction"),
        ),
        (
            "def cache_state(ops, cap):\n"
            "    if cap <= 0:\n"
            "        return []\n"
            "    keys = []\n"
            "    for k in ops:\n"
            "        if k not in keys:\n"
            "            if len(keys) < cap:\n"
            "                keys.append(k)\n"
            "    return keys\n",
            ("preserves_list_order", "no_evict_reject_new"),
        ),
        (
            "def cache_state(ops, cap):\n"
            "    return sorted(set(ops))[:cap]\n",
            ("sorts_alphabetically",),
        ),
    )
    out: list[RepairTask] = []
    params = [("a", "b", "c"), ("k1", "k2", "k3"), ("x", "y", "z"), ("m", "n", "p"), ("u", "v", "w")]
    for i, (a, b, c) in enumerate(params):
        seq = [a, b, a, c]
        cands, cid = _permute_candidates(rng, raw, 0)
        out.append(
            RepairTask(
                task_id=f"holdout_cache_lru_{i:02d}",
                family="cache_evict",
                split="family_holdout",
                mode="trace_disambiguated",
                failing_trace=f"FAIL cache_state({seq}, 2): expected [{a!r}, {c!r}] (LRU refresh), got [{b!r}, {c!r}]",
                true_facts={
                    "fault_class": "DELETION_OR_EVICTION",
                    "arg_domain": "DUPLICATE_KEY",
                    "error_kind": "STATE_DRIFT",
                    "witness_bucket": "INTERIOR",
                },
                buggy_source=buggy,
                fn_name="cache_state",
                prerequisites=("preserves_list_order",),
                candidates=cands,
                test_cases=(
                    ((seq, 2), [a, c]),
                    (([a, b, c], 2), [b, c]),
                    (([a, b], 0), []),
                ),
                canonical_patch_id=cid,
            )
        )
        cands, cid = _permute_candidates(rng, raw, 1)
        out.append(
            RepairTask(
                task_id=f"holdout_cache_lifo_{i:02d}",
                family="cache_evict",
                split="family_holdout",
                mode="trace_disambiguated",
                failing_trace=f"FAIL cache_state({[a, b, c]}, 2): expected [{a!r}, {c!r}] (LIFO evict tail), got [{b!r}, {c!r}]",
                true_facts={
                    "fault_class": "DELETION_OR_EVICTION",
                    "arg_domain": "ABOVE_CAP",
                    "error_kind": "WRONG_VALUE",
                    "witness_bucket": "HIGH_EDGE",
                },
                buggy_source=buggy,
                fn_name="cache_state",
                prerequisites=("preserves_list_order",),
                candidates=cands,
                test_cases=(
                    (([a, b, c], 2), [a, c]),
                    ((seq, 2), [a, c]),
                    (([a], 0), []),
                ),
                canonical_patch_id=cid,
            )
        )
        is_unaided = i == 4
        cands, cid = _permute_candidates(rng, raw, 2)
        out.append(
            RepairTask(
                task_id=f"holdout_cache_noevict_{i:02d}",
                family="cache_evict",
                split="family_holdout",
                mode="b_unaided_solvable" if is_unaided else "trace_disambiguated",
                failing_trace=f"FAIL cache_state({[a, b, c]}, 2): expected [{a!r}, {b!r}] (reject new when full), got [{b!r}, {c!r}]",
                true_facts={
                    "fault_class": "OVERFLOW_OR_CAP",
                    "arg_domain": "ABOVE_CAP",
                    "error_kind": "INVARIANT_BROKEN",
                    "witness_bucket": "HIGH_EDGE",
                },
                buggy_source=buggy,
                fn_name="cache_state",
                prerequisites=("preserves_list_order", "no_evict_reject_new") if is_unaided else ("preserves_list_order",),
                candidates=cands,
                test_cases=(
                    (([a, b, c], 2), [a, b]),
                    (([b, a, c], 2), [b, a]),
                    (([a], 0), []),
                ),
                canonical_patch_id=cid,
            )
        )
    return out


def _family_url_query(rng: random.Random) -> list[RepairTask]:
    """Holdout family 3: parse_query(qs) -> dict."""
    buggy = (
        "def parse_query(qs):\n"
        "    out = {}\n"
        "    for part in qs.split('&'):\n"
        "        k, v = part.split('=')\n"
        "        out[k] = v\n"
        "    return out\n"
    )
    raw = (
        (
            "def parse_query(qs):\n"
            "    out = {}\n"
            "    if not qs:\n"
            "        return out\n"
            "    for part in qs.split('&'):\n"
            "        if not part:\n"
            "            continue\n"
            "        k, _, v = part.partition('=')\n"
            "        if k not in out:\n"
            "            out[k] = v\n"
            "    return out\n",
            ("returns_dict", "keep_first_duplicate"),
        ),
        (
            "def parse_query(qs):\n"
            "    out = {}\n"
            "    if not qs:\n"
            "        return out\n"
            "    for part in qs.split('&'):\n"
            "        if not part:\n"
            "            continue\n"
            "        k, _, v = part.partition('=')\n"
            "        out[k] = v\n"
            "    return out\n",
            ("returns_dict", "keep_last_duplicate"),
        ),
        (
            "def parse_query(qs):\n"
            "    out = {}\n"
            "    if not qs:\n"
            "        return out\n"
            "    for part in qs.split('&'):\n"
            "        if '=' not in part:\n"
            "            raise ValueError('missing equals')\n"
            "        k, v = part.split('=', 1)\n"
            "        out[k] = v\n"
            "    return out\n",
            ("returns_dict", "strict_equals_required"),
        ),
        (
            "def parse_query(qs):\n"
            "    return qs.split('&')\n",
            ("returns_list",),
        ),
    )
    out: list[RepairTask] = []
    params = [("a", "1", "2"), ("k", "x", "y"), ("id", "10", "20"), ("mode", "fast", "safe"), ("tag", "v1", "v2")]
    for i, (k, v1, v2) in enumerate(params):
        dup_qs = f"{k}={v1}&{k}={v2}"
        eq_qs = f"{k}={v1}={v2}&flag"
        cands, cid = _permute_candidates(rng, raw, 0)
        out.append(
            RepairTask(
                task_id=f"holdout_url_first_{i:02d}",
                family="url_query",
                split="family_holdout",
                mode="trace_disambiguated",
                failing_trace=f"FAIL parse_query({dup_qs!r}): expected {{{k!r}: {v1!r}}} (keep first dup), got {{{k!r}: {v2!r}}}",
                true_facts={
                    "fault_class": "ORDER_OR_STABILITY",
                    "arg_domain": "DUPLICATE_KEY",
                    "error_kind": "WRONG_VALUE",
                    "witness_bucket": "LOW_EDGE",
                },
                buggy_source=buggy,
                fn_name="parse_query",
                prerequisites=("returns_dict",),
                candidates=cands,
                test_cases=(
                    ((dup_qs,), {k: v1}),
                    ((eq_qs,), {k: f"{v1}={v2}", "flag": ""}),
                    (("",), {}),
                ),
                canonical_patch_id=cid,
            )
        )
        cands, cid = _permute_candidates(rng, raw, 1)
        out.append(
            RepairTask(
                task_id=f"holdout_url_last_{i:02d}",
                family="url_query",
                split="family_holdout",
                mode="trace_disambiguated",
                failing_trace=f"FAIL parse_query({eq_qs!r}): expected {{{k!r}: {f'{v1}={v2}'!r}, 'flag': ''}} (keep last dup), got ValueError",
                true_facts={
                    "fault_class": "STATE_MUTATION",
                    "arg_domain": "MULTI_SEGMENT",
                    "error_kind": "EXCEPTION_RAISED",
                    "witness_bucket": "HIGH_EDGE",
                },
                buggy_source=buggy,
                fn_name="parse_query",
                prerequisites=("returns_dict",),
                candidates=cands,
                test_cases=(
                    ((eq_qs,), {k: f"{v1}={v2}", "flag": ""}),
                    ((dup_qs,), {k: v2}),
                    (("",), {}),
                ),
                canonical_patch_id=cid,
            )
        )
        is_unaided = i == 4
        cands, cid = _permute_candidates(rng, raw, 2)
        out.append(
            RepairTask(
                task_id=f"holdout_url_strict_{i:02d}",
                family="url_query",
                split="family_holdout",
                mode="b_unaided_solvable" if is_unaided else "trace_disambiguated",
                failing_trace=f"FAIL parse_query('{k}={v1}={v2}'): expected {{{k!r}: {f'{v1}={v2}'!r}}} and 'bare' raises ValueError",
                true_facts={
                    "fault_class": "EMPTY_OR_NONE_GUARD",
                    "arg_domain": "ZERO_OR_EMPTY",
                    "error_kind": "EXCEPTION_RAISED",
                    "witness_bucket": "EMPTY_INPUT",
                },
                buggy_source=buggy,
                fn_name="parse_query",
                prerequisites=("returns_dict", "strict_equals_required") if is_unaided else ("returns_dict",),
                candidates=cands,
                test_cases=(
                    ((f"{k}={v1}={v2}",), {k: f"{v1}={v2}"}),
                    (("bare",), ("RAISES", "ValueError")),
                    (("",), {}),
                ),
                canonical_patch_id=cid,
            )
        )
    return out


def _family_ledger_batch(rng: random.Random) -> list[RepairTask]:
    """Holdout family 4: apply_txns(balance, txns, floor) -> int."""
    buggy = (
        "def apply_txns(balance, txns, floor):\n"
        "    for d in txns:\n"
        "        balance += d\n"
        "    return balance\n"
    )
    raw = (
        (
            "def apply_txns(balance, txns, floor):\n"
            "    cur = balance\n"
            "    for d in txns:\n"
            "        if cur + d >= floor:\n"
            "            cur += d\n"
            "    return cur\n",
            ("returns_int", "skip_overdraft"),
        ),
        (
            "def apply_txns(balance, txns, floor):\n"
            "    cur = balance\n"
            "    for d in txns:\n"
            "        cur = max(floor, cur + d)\n"
            "    return cur\n",
            ("returns_int", "clamp_each_step"),
        ),
        (
            "def apply_txns(balance, txns, floor):\n"
            "    cur = balance\n"
            "    for d in txns:\n"
            "        cur += d\n"
            "        if cur < floor:\n"
            "            return balance\n"
            "    return cur\n",
            ("returns_int", "atomic_rollback"),
        ),
        (
            "def apply_txns(balance, txns, floor):\n"
            "    return float(balance + sum(txns))\n",
            ("returns_float",),
        ),
    )
    out: list[RepairTask] = []
    params = [(10, 0, [-6, -8, 5]), (20, 5, [-10, -12, 4]), (15, 0, [-5, -15, 7]), (30, 10, [-15, -10, 6]), (12, 2, [-4, -10, 3])]
    for i, (bal, fl, txns) in enumerate(params):
        skip_v = bal
        for d in txns:
            if skip_v + d >= fl:
                skip_v += d
        clamp_v = bal
        for d in txns:
            clamp_v = max(fl, clamp_v + d)
        buggy_v = bal + sum(txns)
        cands, cid = _permute_candidates(rng, raw, 0)
        out.append(
            RepairTask(
                task_id=f"holdout_ledger_skip_{i:02d}",
                family="ledger_batch",
                split="family_holdout",
                mode="trace_disambiguated",
                failing_trace=f"FAIL apply_txns({bal}, {txns}, {fl}): expected {skip_v} (skip overdraft), got {buggy_v}",
                true_facts={
                    "fault_class": "OVERFLOW_OR_CAP",
                    "arg_domain": "NEGATIVE",
                    "error_kind": "INVARIANT_BROKEN",
                    "witness_bucket": "LOW_EDGE",
                },
                buggy_source=buggy,
                fn_name="apply_txns",
                prerequisites=("returns_int",),
                candidates=cands,
                test_cases=(
                    ((bal, txns, fl), skip_v),
                    ((bal, [3], fl), bal + 3),
                ),
                canonical_patch_id=cid,
            )
        )
        cands, cid = _permute_candidates(rng, raw, 1)
        out.append(
            RepairTask(
                task_id=f"holdout_ledger_clamp_{i:02d}",
                family="ledger_batch",
                split="family_holdout",
                mode="trace_disambiguated",
                failing_trace=f"FAIL apply_txns({bal}, {txns}, {fl}): expected {clamp_v} (clamp to floor per step), got {buggy_v}",
                true_facts={
                    "fault_class": "BOUNDARY_OFF_BY_ONE",
                    "arg_domain": "NEGATIVE",
                    "error_kind": "WRONG_VALUE",
                    "witness_bucket": "LOW_EDGE",
                },
                buggy_source=buggy,
                fn_name="apply_txns",
                prerequisites=("returns_int",),
                candidates=cands,
                test_cases=(
                    ((bal, txns, fl), clamp_v),
                    ((bal, [3], fl), bal + 3),
                ),
                canonical_patch_id=cid,
            )
        )
        is_unaided = i == 4
        cands, cid = _permute_candidates(rng, raw, 2)
        out.append(
            RepairTask(
                task_id=f"holdout_ledger_rollback_{i:02d}",
                family="ledger_batch",
                split="family_holdout",
                mode="b_unaided_solvable" if is_unaided else "trace_disambiguated",
                failing_trace=f"FAIL apply_txns({bal}, {txns}, {fl}): expected {bal} (atomic rollback on breach), got {buggy_v}",
                true_facts={
                    "fault_class": "STATE_MUTATION",
                    "arg_domain": "NEGATIVE",
                    "error_kind": "STATE_DRIFT",
                    "witness_bucket": "LOW_EDGE",
                },
                buggy_source=buggy,
                fn_name="apply_txns",
                prerequisites=("returns_int", "atomic_rollback") if is_unaided else ("returns_int",),
                candidates=cands,
                test_cases=(
                    ((bal, txns, fl), bal),
                    ((bal, [3], fl), bal + 3),
                ),
                canonical_patch_id=cid,
            )
        )
    return out


def _family_text_wrap(rng: random.Random) -> list[RepairTask]:
    """Holdout family 5: wrap_words(text, width) -> list[str]."""
    buggy = (
        "def wrap_words(text, width):\n"
        "    words = text.split(' ')\n"
        "    lines, cur = [], ''\n"
        "    for w in words:\n"
        "        if len(cur) + len(w) <= width:\n"
        "            cur = (cur + ' ' + w).strip()\n"
        "        else:\n"
        "            lines.append(cur)\n"
        "            cur = w\n"
        "    lines.append(cur)\n"
        "    return lines\n"
    )
    raw = (
        (
            "def wrap_words(text, width):\n"
            "    if width <= 0:\n"
            "        raise ValueError('width must be positive')\n"
            "    words = text.split()\n"
            "    if not words:\n"
            "        return []\n"
            "    lines, cur = [], words[0]\n"
            "    for w in words[1:]:\n"
            "        if len(cur) + 1 + len(w) <= width:\n"
            "            cur = cur + ' ' + w\n"
            "        else:\n"
            "            lines.append(cur)\n"
            "            cur = w\n"
            "    lines.append(cur)\n"
            "    return lines\n",
            ("returns_str_list", "exact_space_width_no_break"),
        ),
        (
            "def wrap_words(text, width):\n"
            "    if width <= 0:\n"
            "        raise ValueError('width must be positive')\n"
            "    words = text.split()\n"
            "    if not words:\n"
            "        return []\n"
            "    chunks = []\n"
            "    for w in words:\n"
            "        for j in range(0, len(w), width):\n"
            "            chunks.append(w[j:j + width])\n"
            "    lines, cur = [], chunks[0]\n"
            "    for w in chunks[1:]:\n"
            "        if len(cur) + 1 + len(w) <= width:\n"
            "            cur = cur + ' ' + w\n"
            "        else:\n"
            "            lines.append(cur)\n"
            "            cur = w\n"
            "    lines.append(cur)\n"
            "    return lines\n",
            ("returns_str_list", "hard_break_long_words"),
        ),
        (
            "def wrap_words(text, width):\n"
            "    if width <= 0:\n"
            "        return []\n"
            "    words = text.split()\n"
            "    if not words:\n"
            "        return []\n"
            "    lines, cur = [], words[0]\n"
            "    for w in words[1:]:\n"
            "        if len(cur) + 1 + len(w) <= width:\n"
            "            cur = cur + ' ' + w\n"
            "        else:\n"
            "            lines.append(cur)\n"
            "            cur = w\n"
            "    lines.append(cur)\n"
            "    return lines\n",
            ("returns_str_list", "empty_on_nonpositive_width"),
        ),
        (
            "def wrap_words(text, width):\n"
            "    return text\n",
            ("returns_str",),
        ),
    )
    out: list[RepairTask] = []
    params = [("ab cd efghij", 5), ("one two threefour", 6), ("hi by superlong", 5), ("aa bb ccccccc", 4), ("red blu magnetize", 6)]
    for i, (txt, w) in enumerate(params):
        words = txt.split()
        # exact_space_width_no_break output
        no_brk = [words[0]]
        for wd in words[1:]:
            if len(no_brk[-1]) + 1 + len(wd) <= w:
                no_brk[-1] += " " + wd
            else:
                no_brk.append(wd)
        # hard_break_long_words output
        chunks = [wd[j : j + w] for wd in words for j in range(0, len(wd), w)]
        brk = [chunks[0]]
        for ck in chunks[1:]:
            if len(brk[-1]) + 1 + len(ck) <= w:
                brk[-1] += " " + ck
            else:
                brk.append(ck)

        cands, cid = _permute_candidates(rng, raw, 0)
        out.append(
            RepairTask(
                task_id=f"holdout_wrap_nobreak_{i:02d}",
                family="text_wrap",
                split="family_holdout",
                mode="trace_disambiguated",
                failing_trace=f"FAIL wrap_words({txt!r}, {w}): expected {no_brk} (count space, keep long word, raise on width<=0)",
                true_facts={
                    "fault_class": "BOUNDARY_OFF_BY_ONE",
                    "arg_domain": "EXACT_BOUNDARY",
                    "error_kind": "EXCEPTION_RAISED",
                    "witness_bucket": "HIGH_EDGE",
                },
                buggy_source=buggy,
                fn_name="wrap_words",
                prerequisites=("returns_str_list",),
                candidates=cands,
                test_cases=(
                    ((txt, w), no_brk),
                    (("", w), []),
                    ((txt, 0), ("RAISES", "ValueError")),
                ),
                canonical_patch_id=cid,
            )
        )
        cands, cid = _permute_candidates(rng, raw, 1)
        out.append(
            RepairTask(
                task_id=f"holdout_wrap_break_{i:02d}",
                family="text_wrap",
                split="family_holdout",
                mode="trace_disambiguated",
                failing_trace=f"FAIL wrap_words({txt!r}, {w}): expected {brk} (hard-break long word at width {w})",
                true_facts={
                    "fault_class": "OVERFLOW_OR_CAP",
                    "arg_domain": "ABOVE_CAP",
                    "error_kind": "INVARIANT_BROKEN",
                    "witness_bucket": "HIGH_EDGE",
                },
                buggy_source=buggy,
                fn_name="wrap_words",
                prerequisites=("returns_str_list",),
                candidates=cands,
                test_cases=(
                    ((txt, w), brk),
                    (("", w), []),
                    ((txt, 0), ("RAISES", "ValueError")),
                ),
                canonical_patch_id=cid,
            )
        )
        is_unaided = i == 4
        cands, cid = _permute_candidates(rng, raw, 2)
        out.append(
            RepairTask(
                task_id=f"holdout_wrap_softzero_{i:02d}",
                family="text_wrap",
                split="family_holdout",
                mode="b_unaided_solvable" if is_unaided else "trace_disambiguated",
                failing_trace=f"FAIL wrap_words({txt!r}, 0): expected [] (non-positive width returns []), got ['']",
                true_facts={
                    "fault_class": "EMPTY_OR_NONE_GUARD",
                    "arg_domain": "ZERO_OR_EMPTY",
                    "error_kind": "WRONG_VALUE",
                    "witness_bucket": "EMPTY_INPUT",
                },
                buggy_source=buggy,
                fn_name="wrap_words",
                prerequisites=("returns_str_list", "empty_on_nonpositive_width") if is_unaided else ("returns_str_list",),
                candidates=cands,
                test_cases=(
                    ((txt, w), no_brk),
                    ((txt, 0), []),
                    (("", w), []),
                ),
                canonical_patch_id=cid,
            )
        )
    return out


def _family_cron_step(rng: random.Random) -> list[RepairTask]:
    """Holdout family 6: next_tick(now, start, step, limit) -> int | None."""
    buggy = (
        "def next_tick(now, start, step, limit):\n"
        "    t = start\n"
        "    while t < now:\n"
        "        t += step\n"
        "    return t\n"
    )
    raw = (
        (
            "def next_tick(now, start, step, limit):\n"
            "    if step <= 0:\n"
            "        raise ValueError('step must be positive')\n"
            "    t = start if now < start else start + ((now - start) // step + 1) * step\n"
            "    return t if t <= limit else None\n",
            ("no_infinite_loop", "strict_after_now_none_past_limit"),
        ),
        (
            "def next_tick(now, start, step, limit):\n"
            "    if step <= 0:\n"
            "        raise ValueError('step must be positive')\n"
            "    if now <= start:\n"
            "        t = start\n"
            "    else:\n"
            "        rem = (now - start) % step\n"
            "        t = now if rem == 0 else now + (step - rem)\n"
            "    return t if t <= limit else None\n",
            ("no_infinite_loop", "inclusive_now_none_past_limit"),
        ),
        (
            "def next_tick(now, start, step, limit):\n"
            "    if step <= 0:\n"
            "        raise ValueError('step must be positive')\n"
            "    t = start if now < start else start + ((now - start) // step + 1) * step\n"
            "    return min(t, limit)\n",
            ("no_infinite_loop", "strict_after_now_clamp_limit"),
        ),
        (
            "def next_tick(now, start, step, limit):\n"
            "    return float(start)\n",
            ("returns_float",),
        ),
    )
    out: list[RepairTask] = []
    params = [(0, 5, 20, 10), (2, 4, 22, 10), (1, 6, 25, 13), (3, 5, 28, 13), (0, 7, 28, 14)]
    for i, (st, step, lim, on_grid) in enumerate(params):
        past_now = lim
        cands, cid = _permute_candidates(rng, raw, 0)
        out.append(
            RepairTask(
                task_id=f"holdout_cron_strict_{i:02d}",
                family="cron_step",
                split="family_holdout",
                mode="trace_disambiguated",
                failing_trace=f"FAIL next_tick({on_grid}, {st}, {step}, {lim}): expected {on_grid + step} (strict > now, None past limit), got {on_grid}",
                true_facts={
                    "fault_class": "BOUNDARY_OFF_BY_ONE",
                    "arg_domain": "EXACT_BOUNDARY",
                    "error_kind": "WRONG_VALUE",
                    "witness_bucket": "INTERIOR",
                },
                buggy_source=buggy,
                fn_name="next_tick",
                prerequisites=("no_infinite_loop",),
                candidates=cands,
                test_cases=(
                    ((on_grid, st, step, lim), on_grid + step),
                    ((past_now, st, step, lim), None),
                    ((on_grid, st, 0, lim), ("RAISES", "ValueError")),
                ),
                canonical_patch_id=cid,
            )
        )
        cands, cid = _permute_candidates(rng, raw, 1)
        out.append(
            RepairTask(
                task_id=f"holdout_cron_incl_{i:02d}",
                family="cron_step",
                split="family_holdout",
                mode="trace_disambiguated",
                failing_trace=f"FAIL next_tick({lim + 1}, {st}, {step}, {lim}): expected None (inclusive >= now, None past limit), got {lim + step}",
                true_facts={
                    "fault_class": "EMPTY_OR_NONE_GUARD",
                    "arg_domain": "ABOVE_CAP",
                    "error_kind": "INVARIANT_BROKEN",
                    "witness_bucket": "HIGH_EDGE",
                },
                buggy_source=buggy,
                fn_name="next_tick",
                prerequisites=("no_infinite_loop",),
                candidates=cands,
                test_cases=(
                    ((on_grid, st, step, lim), on_grid),
                    ((lim + 1, st, step, lim), None),
                    ((on_grid, st, 0, lim), ("RAISES", "ValueError")),
                ),
                canonical_patch_id=cid,
            )
        )
        is_unaided = i == 4
        cands, cid = _permute_candidates(rng, raw, 2)
        out.append(
            RepairTask(
                task_id=f"holdout_cron_clamp_{i:02d}",
                family="cron_step",
                split="family_holdout",
                mode="b_unaided_solvable" if is_unaided else "trace_disambiguated",
                failing_trace=f"FAIL next_tick({past_now}, {st}, {step}, {lim}): expected {lim} (clamp past limit), got {past_now + step}",
                true_facts={
                    "fault_class": "OVERFLOW_OR_CAP",
                    "arg_domain": "ABOVE_CAP",
                    "error_kind": "WRONG_VALUE",
                    "witness_bucket": "HIGH_EDGE",
                },
                buggy_source=buggy,
                fn_name="next_tick",
                prerequisites=("no_infinite_loop", "strict_after_now_clamp_limit") if is_unaided else ("no_infinite_loop",),
                candidates=cands,
                test_cases=(
                    ((on_grid, st, step, lim), on_grid + step),
                    ((past_now, st, step, lim), lim),
                    ((on_grid, st, 0, lim), ("RAISES", "ValueError")),
                ),
                canonical_patch_id=cid,
            )
        )
    return out


def build_scaled_benchmark(seed: str = BENCHMARK_SEED) -> list[RepairTask]:
    """Build deterministic 180-task executable benchmark across 12 families (6 dev + 6 holdout)."""
    rng = random.Random(seed)
    builders = (
        _family_range_clamp,
        _family_parser_delim,
        _family_rate_bucket,
        _family_interval_merge,
        _family_ring_window,
        _family_version_cmp,
        _family_retry_backoff,
        _family_cache_evict,
        _family_url_query,
        _family_ledger_batch,
        _family_text_wrap,
        _family_cron_step,
    )
    tasks: list[RepairTask] = []
    for fn in builders:
        tasks.extend(fn(rng))
    return tasks


def export_manifest(tasks: list[RepairTask], out_path: Path) -> dict[str, Any]:
    """Export deterministic benchmark manifest summary (no hidden test answers leaked into views)."""
    by_split: dict[str, int] = {}
    by_family: dict[str, int] = {}
    by_mode: dict[str, int] = {}
    for t in tasks:
        by_split[t.split] = by_split.get(t.split, 0) + 1
        by_family[t.family] = by_family.get(t.family, 0) + 1
        by_mode[t.mode] = by_mode.get(t.mode, 0) + 1
    canonical_blob = json.dumps([asdict(t) for t in tasks], sort_keys=True, ensure_ascii=True).encode("utf-8")
    manifest = {
        "schema": "bits-coop-repair-manifest/v1",
        "seed": BENCHMARK_SEED,
        "total_tasks": len(tasks),
        "family_count": len(by_family),
        "dev_families": list(DEV_FAMILIES),
        "holdout_families": list(HOLDOUT_FAMILIES),
        "by_split": by_split,
        "by_mode": by_mode,
        "by_family": by_family,
        "tasks_sha256": hashlib.sha256(canonical_blob).hexdigest(),
    }
    out_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    all_tasks = build_scaled_benchmark()
    m = export_manifest(all_tasks, here / "benchmark_manifest.json")
    print(json.dumps(m, indent=2))
