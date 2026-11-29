#!/usr/bin/env python3
"""Executable paired cooperative-repair benchmark for bits-coop-repair-v2.

Fixes both v1 defects while preserving v1 untouched:
  1. Zero receiver-side leak: `task_id` and `group_id` stay strictly with the scorer; every
     4-way paired group of `trace_disambiguated` tasks shares a BYTE-FOR-BYTE IDENTICAL
     pre-message receiver input (`family`, `fn_name`, `buggy_source`, `prerequisites`, and
     ordered `candidates` list with code ONLY — zero spoiler tags!). Any receiver-only
     silence adversary is mathematically bounded at <= 25.0% (1/4) on every paired group.
  2. Genuine headroom for Claim A ("more verified repairs at equal transmitted wire bits
     <= 24 wire bits and matched total compute on untouched families"):
     - Inside every 4-patch family, candidate patches intentionally collide under the coarse
       4-field typed schema (`typed_record_10b` & `typed_fact_set_20b` Bayes ceiling = 50.0%)
       and partially collide under the stronger domain-general 6-field `typed_extended_16b`
       schema (Bayes ceiling = 62.5% on untouched `family_holdout`), leaving 37.5 pp of real,
       non-strawman headroom below the 100% 20-bit oracle ceiling.
     - Failing traces show concrete failing call/expected/got observations without parenthetical
       English spoilers.
     - Candidate slot order (`P0..P3`) is identical WITHIN each 4-task paired group (guaranteeing
       byte-identical pre-message receiver inputs) and deterministically permuted ACROSS groups
       (preventing slot-index memorization).
"""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

BENCHMARK_SEED = "bits-coop-repair-v2/paired-204/2026-11-29"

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


@dataclass(frozen=True)
class CandidatePatch:
    patch_id: str
    code: str


@dataclass(frozen=True)
class RepairTask:
    # Scorer-only metadata (NEVER exposed to Model A or Model B!)
    task_id: str
    group_id: str
    family: str
    split: str  # "dev" | "family_holdout"
    mode: str   # "trace_disambiguated" | "b_unaided_sanity"
    # Sender A private input (NEVER shown to B)
    failing_trace: str
    # Scorer-only ground-truth schema labels (used ONLY to compute exact schema Bayes ceilings)
    coarse_facts: dict[str, str]
    extended_facts: dict[str, str]
    # Receiver B pre-message input (BYTE-IDENTICAL across all 4 tasks sharing `group_id`!)
    buggy_source: str
    fn_name: str
    prerequisites: tuple[str, ...]
    candidates: tuple[CandidatePatch, ...]
    # Hidden executable verifier suite (NEVER shown to A or B)
    test_cases: tuple[tuple[tuple[Any, ...], Any], ...]
    canonical_patch_id: str


def _make_group_candidates(
    rng: random.Random,
    raw_codes: tuple[str, str, str, str],
) -> tuple[tuple[CandidatePatch, ...], dict[int, str]]:
    """Permute candidate order ONCE per paired group so all 4 tasks in the group share
    byte-identical pre-message receiver views while slot indices vary across groups."""
    order = [0, 1, 2, 3]
    rng.shuffle(order)
    patches = tuple(CandidatePatch(patch_id=f"P{new_i}", code=raw_codes[orig_i]) for new_i, orig_i in enumerate(order))
    orig_to_pid = {orig_i: f"P{new_i}" for new_i, orig_i in enumerate(order)}
    return patches, orig_to_pid


def _append_4way_group(
    out: list[RepairTask],
    rng: random.Random,
    *,
    family: str,
    split: str,
    group_idx: int,
    buggy: str,
    fn_name: str,
    prerequisites: tuple[str, ...],
    raw_codes: tuple[str, str, str, str],
    specs: list[dict[str, Any]],
) -> None:
    """Append 4 paired `trace_disambiguated` tasks sharing byte-identical receiver pre-message input."""
    assert len(specs) == 4
    cands, orig_to_pid = _make_group_candidates(rng, raw_codes)
    gid = f"{family}_g{group_idx:02d}"
    for orig_i, sp in enumerate(specs):
        out.append(
            RepairTask(
                task_id=f"{gid}_c{orig_i}",
                group_id=gid,
                family=family,
                split=split,
                mode="trace_disambiguated",
                failing_trace=sp["trace"],
                coarse_facts=sp["coarse"],
                extended_facts=sp["ext"],
                buggy_source=buggy,
                fn_name=fn_name,
                prerequisites=prerequisites,
                candidates=cands,
                test_cases=sp["tests"],
                canonical_patch_id=orig_to_pid[orig_i],
            )
        )


def _append_unaided_sanity(
    out: list[RepairTask],
    *,
    family: str,
    split: str,
    buggy: str,
    fn_name: str,
    prerequisites: tuple[str, ...],
    candidates: tuple[CandidatePatch, ...],
    trace: str,
    coarse: dict[str, str],
    ext: dict[str, str],
    tests: tuple[tuple[tuple[Any, ...], Any], ...],
    canonical_patch_id: str,
) -> None:
    out.append(
        RepairTask(
            task_id=f"{family}_unaided_00",
            group_id=f"{family}_unaided",
            family=family,
            split=split,
            mode="b_unaided_sanity",
            failing_trace=trace,
            coarse_facts=coarse,
            extended_facts=ext,
            buggy_source=buggy,
            fn_name=fn_name,
            prerequisites=prerequisites,
            candidates=candidates,
            test_cases=tests,
            canonical_patch_id=canonical_patch_id,
        )
    )


# =========================================================================
# 6 DEV FAMILIES
#   3 families where `extended_facts` separates 3/4 patches (`75%` ceiling)
#   3 families where `extended_facts` separates 2/4 patches (`50%` ceiling)
#   All 6 families: `coarse_facts` separates 2/4 patches (`50%` ceiling)
# =========================================================================


def _build_range_clamp(rng: random.Random) -> list[RepairTask]:
    """Dev 1 (coarse 2/4 = 50%, ext 3/4 = 75%): snap_grid(x, lo, hi, step)."""
    buggy = (
        "def snap_grid(x, lo, hi, step):\n"
        "    if x < lo:\n"
        "        return lo\n"
        "    if x > hi:\n"
        "        return hi\n"
        "    return lo + ((x - lo) // step) * step\n"
    )
    # Pair A (both ROUNDING_OR_PRECISION / MIXED_NORMAL / WRONG_VALUE / INTERIOR):
    #   0: ceil alignment capped at hi
    #   1: nearest grid point (ties round up) capped at hi  <-- collides with 0 even in ext!
    # Pair B (both OVERFLOW_OR_CAP / ABOVE_CAP / WRONG_VALUE / HIGH_EDGE):
    #   2: clamp x > hi to hi - ((hi - lo) % step) (highest valid grid point <= hi)
    #   3: wrap x > hi modulo span (lo + (x - lo) % (hi - lo + 1))  <-- ext distinguishes via fallback_policy
    codes = (
        (
            "def snap_grid(x, lo, hi, step):\n"
            "    if x <= lo:\n"
            "        return lo\n"
            "    if x >= hi:\n"
            "        return hi\n"
            "    rem = (x - lo) % step\n"
            "    return min(hi, x if rem == 0 else x + (step - rem))\n"
        ),
        (
            "def snap_grid(x, lo, hi, step):\n"
            "    if x <= lo:\n"
            "        return lo\n"
            "    if x >= hi:\n"
            "        return hi\n"
            "    rem = (x - lo) % step\n"
            "    up = x + (step - rem) if rem * 2 >= step else x - rem\n"
            "    return min(hi, up)\n"
        ),
        (
            "def snap_grid(x, lo, hi, step):\n"
            "    if x < lo:\n"
            "        return lo\n"
            "    top = hi - ((hi - lo) % step)\n"
            "    if x > top:\n"
            "        return top\n"
            "    return lo + ((x - lo) // step) * step\n"
        ),
        (
            "def snap_grid(x, lo, hi, step):\n"
            "    span = hi - lo + 1\n"
            "    y = lo + ((x - lo) % span)\n"
            "    return lo + ((y - lo) // step) * step\n"
        ),
    )
    c_round = {"fault_class": "ROUNDING_OR_PRECISION", "arg_domain": "MIXED_NORMAL", "error_kind": "WRONG_VALUE", "witness_bucket": "INTERIOR"}
    c_over = {"fault_class": "OVERFLOW_OR_CAP", "arg_domain": "ABOVE_CAP", "error_kind": "WRONG_VALUE", "witness_bucket": "HIGH_EDGE"}
    e_round = dict(c_round, fallback_policy="CLAMP_OR_CAP", boundary_mode="CEIL_OR_ROUND")
    e_over_clamp = dict(c_over, fallback_policy="CLAMP_OR_CAP", boundary_mode="FLOOR_DOWN")
    e_over_norm = dict(c_over, fallback_policy="NORMALIZE_INPUT", boundary_mode="FLOOR_DOWN")

    out: list[RepairTask] = []
    params = [(0, 10, 4, 1, 13), (2, 16, 4, 3, 19), (1, 15, 4, 2, 18), (5, 19, 4, 6, 22)]
    for gi, (lo, hi, step, x_low, x_over) in enumerate(params):
        # x_low has rem = 1 (< step/2), so ceil -> lo + step, nearest -> lo!
        x_high = lo + step - 1  # rem = 3 (> step/2), so nearest -> lo + step
        top = hi - ((hi - lo) % step)
        wrap_y = lo + ((x_over - lo) % (hi - lo + 1))
        wrap_v = lo + ((wrap_y - lo) // step) * step
        _append_4way_group(
            out, rng, family="range_clamp", split="dev", group_idx=gi,
            buggy=buggy, fn_name="snap_grid", prerequisites=("Return int on valid positive step",),
            raw_codes=codes,
            specs=[
                {
                    "trace": f"FAIL snap_grid({x_low}, {lo}, {hi}, {step}): expected {lo + step}, got {lo}",
                    "coarse": c_round, "ext": e_round,
                    "tests": (((x_low, lo, hi, step), lo + step), ((x_over, lo, hi, step), hi)),
                },
                {
                    "trace": f"FAIL snap_grid({x_high}, {lo}, {hi}, {step}): expected {lo + step}, got {lo}; snap_grid({x_low}, {lo}, {hi}, {step}) == {lo}",
                    "coarse": c_round, "ext": e_round,
                    "tests": (((x_high, lo, hi, step), lo + step), ((x_low, lo, hi, step), lo), ((x_over, lo, hi, step), hi)),
                },
                {
                    "trace": f"FAIL snap_grid({x_over}, {lo}, {hi}, {step}): expected {top}, got {hi}",
                    "coarse": c_over, "ext": e_over_clamp,
                    "tests": (((x_over, lo, hi, step), top), ((x_low, lo, hi, step), lo)),
                },
                {
                    "trace": f"FAIL snap_grid({x_over}, {lo}, {hi}, {step}): expected {wrap_v}, got {hi}",
                    "coarse": c_over, "ext": e_over_norm,
                    "tests": (((x_over, lo, hi, step), wrap_v), ((x_low, lo, hi, step), lo)),
                },
            ],
        )
    _append_unaided_sanity(
        out, family="range_clamp", split="dev", buggy=buggy, fn_name="snap_grid",
        prerequisites=("Return int; out-of-range x must wrap modulo (hi - lo + 1)",),
        candidates=tuple(CandidatePatch(f"P{i}", c) for i, c in enumerate(codes)),
        trace="FAIL snap_grid(13, 0, 10, 4): expected 0, got 10",
        coarse=c_over, ext=e_over_norm,
        tests=(((13, 0, 10, 4), 0), ((1, 0, 10, 4), 0)),
        canonical_patch_id="P3",
    )
    return out


def _build_parser_delim(rng: random.Random) -> list[RepairTask]:
    """Dev 2 (coarse 2/4 = 50%, ext 2/4 = 50%): parse_pair(text, sep)."""
    buggy = (
        "def parse_pair(text, sep):\n"
        "    parts = text.split(sep)\n"
        "    return (parts[0], parts[1])\n"
    )
    # Pair A (both ORDER_OR_STABILITY / MULTI_SEGMENT / WRONG_VALUE / INTERIOR; BOTH LEFT_OR_FIRST + KEEP_EXISTING):
    #   0: split first sep, keep raw whitespace
    #   1: split first sep, strip both sides
    # Pair B (both EMPTY_OR_NONE_GUARD / ZERO_OR_EMPTY / EXCEPTION_RAISED / EMPTY_INPUT; BOTH RETURN_SENTINEL + LEFT_OR_FIRST):
    #   2: missing sep -> (text, '')
    #   3: missing sep -> ('', text)
    codes = (
        (
            "def parse_pair(text, sep):\n"
            "    if sep not in text:\n"
            "        raise ValueError('missing sep')\n"
            "    a, b = text.split(sep, 1)\n"
            "    return (a, b)\n"
        ),
        (
            "def parse_pair(text, sep):\n"
            "    if sep not in text:\n"
            "        raise ValueError('missing sep')\n"
            "    a, b = text.split(sep, 1)\n"
            "    return (a.strip(), b.strip())\n"
        ),
        (
            "def parse_pair(text, sep):\n"
            "    if sep not in text:\n"
            "        return (text, '')\n"
            "    a, b = text.split(sep, 1)\n"
            "    return (a, b)\n"
        ),
        (
            "def parse_pair(text, sep):\n"
            "    if sep not in text:\n"
            "        return ('', text)\n"
            "    a, b = text.split(sep, 1)\n"
            "    return (a, b)\n"
        ),
    )
    c_multi = {"fault_class": "ORDER_OR_STABILITY", "arg_domain": "MULTI_SEGMENT", "error_kind": "WRONG_VALUE", "witness_bucket": "INTERIOR"}
    c_empty = {"fault_class": "EMPTY_OR_NONE_GUARD", "arg_domain": "ZERO_OR_EMPTY", "error_kind": "EXCEPTION_RAISED", "witness_bucket": "EMPTY_INPUT"}
    e_multi = dict(c_multi, fallback_policy="RAISE_ERROR", boundary_mode="LEFT_OR_FIRST")
    e_empty = dict(c_empty, fallback_policy="RETURN_SENTINEL", boundary_mode="LEFT_OR_FIRST")

    out: list[RepairTask] = []
    params = [("=", "k", "v1", "v2"), (":", "h", "p1", "p2"), ("|", "x", "y1", "y2"), ("/", "d", "f1", "f2")]
    for gi, (sep, a, b, c) in enumerate(params):
        spaced = f" {a} {sep} {b}{sep}{c} "
        bare = f"tok{gi}"
        _append_4way_group(
            out, rng, family="parser_delim", split="dev", group_idx=gi,
            buggy=buggy, fn_name="parse_pair", prerequisites=("Return a 2-tuple of strings",),
            raw_codes=codes,
            specs=[
                {
                    "trace": f"FAIL parse_pair({spaced!r}, {sep!r}): expected ({f' {a} '!r}, {f' {b}{sep}{c} '!r}), got ({f' {a} '!r}, {f' {b}'!r}); parse_pair({bare!r}, {sep!r}) raises ValueError",
                    "coarse": c_multi, "ext": e_multi,
                    "tests": (((spaced, sep), (f" {a} ", f" {b}{sep}{c} ")), ((bare, sep), ("RAISES", "ValueError"))),
                },
                {
                    "trace": f"FAIL parse_pair({spaced!r}, {sep!r}): expected ({a!r}, {f'{b}{sep}{c}'!r}), got ({f' {a} '!r}, {f' {b}'!r}); parse_pair({bare!r}, {sep!r}) raises ValueError",
                    "coarse": c_multi, "ext": e_multi,
                    "tests": (((spaced, sep), (a, f"{b}{sep}{c}")), ((bare, sep), ("RAISES", "ValueError"))),
                },
                {
                    "trace": f"FAIL parse_pair({bare!r}, {sep!r}): expected ({bare!r}, ''), got IndexError",
                    "coarse": c_empty, "ext": e_empty,
                    "tests": (((bare, sep), (bare, "")), ((f"{a}{sep}{b}{sep}{c}", sep), (a, f"{b}{sep}{c}"))),
                },
                {
                    "trace": f"FAIL parse_pair({bare!r}, {sep!r}): expected ('', {bare!r}), got IndexError",
                    "coarse": c_empty, "ext": e_empty,
                    "tests": (((bare, sep), ("", bare)), ((f"{a}{sep}{b}{sep}{c}", sep), (a, f"{b}{sep}{c}"))),
                },
            ],
        )
    _append_unaided_sanity(
        out, family="parser_delim", split="dev", buggy=buggy, fn_name="parse_pair",
        prerequisites=("Return a 2-tuple of strings; missing separator returns ('', text)",),
        candidates=tuple(CandidatePatch(f"P{i}", c) for i, c in enumerate(codes)),
        trace="FAIL parse_pair('bare', '='): expected ('', 'bare'), got IndexError",
        coarse=c_empty, ext=e_empty,
        tests=((("bare", "="), ("", "bare")), (("a=b=c", "="), ("a", "b=c"))),
        canonical_patch_id="P3",
    )
    return out


def _build_rate_bucket(rng: random.Random) -> list[RepairTask]:
    """Dev 3 (coarse 2/4 = 50%, ext 3/4 = 75%): consume_tokens(cur, cap, add, cost)."""
    buggy = (
        "def consume_tokens(cur, cap, add, cost):\n"
        "    avail = cur + add\n"
        "    if avail >= cost:\n"
        "        return (True, avail - cost)\n"
        "    return (False, avail)\n"
    )
    # Pair A (OVERFLOW_OR_CAP / ABOVE_CAP / INVARIANT_BROKEN / HIGH_EDGE):
    #   0: cap before take, allow avail >= cost
    #   1: cap before take, reserve 1 token (avail > cost)  <-- ext distinguishes INCLUSIVE_LE vs STRICT_LT!
    # Pair B (STATE_MUTATION / ABOVE_CAP / STATE_DRIFT / HIGH_EDGE; BOTH CLAMP_OR_CAP + INCLUSIVE_LE):
    #   2: cap after take, failed take leaves min(cap, avail)
    #   3: cap after take, failed take drops add and keeps cur
    codes = (
        (
            "def consume_tokens(cur, cap, add, cost):\n"
            "    avail = min(cap, cur + max(0, add))\n"
            "    if avail >= cost:\n"
            "        return (True, avail - cost)\n"
            "    return (False, avail)\n"
        ),
        (
            "def consume_tokens(cur, cap, add, cost):\n"
            "    avail = min(cap, cur + max(0, add))\n"
            "    if avail > cost:\n"
            "        return (True, avail - cost)\n"
            "    return (False, avail)\n"
        ),
        (
            "def consume_tokens(cur, cap, add, cost):\n"
            "    avail = cur + max(0, add)\n"
            "    if avail >= cost:\n"
            "        return (True, min(cap, avail - cost))\n"
            "    return (False, min(cap, avail))\n"
        ),
        (
            "def consume_tokens(cur, cap, add, cost):\n"
            "    avail = cur + max(0, add)\n"
            "    if avail >= cost:\n"
            "        return (True, min(cap, avail - cost))\n"
            "    return (False, min(cap, cur))\n"
        ),
    )
    c_cap = {"fault_class": "OVERFLOW_OR_CAP", "arg_domain": "ABOVE_CAP", "error_kind": "INVARIANT_BROKEN", "witness_bucket": "HIGH_EDGE"}
    c_mut = {"fault_class": "STATE_MUTATION", "arg_domain": "ABOVE_CAP", "error_kind": "STATE_DRIFT", "witness_bucket": "HIGH_EDGE"}
    e_cap_le = dict(c_cap, fallback_policy="CLAMP_OR_CAP", boundary_mode="INCLUSIVE_LE")
    e_cap_lt = dict(c_cap, fallback_policy="CLAMP_OR_CAP", boundary_mode="STRICT_LT")
    e_mut = dict(c_mut, fallback_policy="CLAMP_OR_CAP", boundary_mode="INCLUSIVE_LE")

    out: list[RepairTask] = []
    params = [(7, 10, 5), (11, 15, 6), (14, 20, 8), (18, 25, 10)]
    for gi, (cur, cap, add) in enumerate(params):
        over = cap + 1
        too_big = cur + add + 1
        _append_4way_group(
            out, rng, family="rate_bucket", split="dev", group_idx=gi,
            buggy=buggy, fn_name="consume_tokens", prerequisites=("Return (bool, int)",),
            raw_codes=codes,
            specs=[
                {
                    "trace": f"FAIL consume_tokens({cur}, {cap}, {add}, {over}): expected (False, {cap}), got (True, {cur + add - over}); consume_tokens({cur}, {cap}, {add}, {cap}) == (True, 0)",
                    "coarse": c_cap, "ext": e_cap_le,
                    "tests": (((cur, cap, add, over), (False, cap)), ((cur, cap, add, cap), (True, 0))),
                },
                {
                    "trace": f"FAIL consume_tokens({cur}, {cap}, {add}, {cap}): expected (False, {cap}), got (True, {cur + add - cap})",
                    "coarse": c_cap, "ext": e_cap_lt,
                    "tests": (((cur, cap, add, cap), (False, cap)), ((cur, cap, add, cap - 1), (True, 1))),
                },
                {
                    "trace": f"FAIL consume_tokens({cur}, {cap}, {add}, 1): expected (True, {cap}), got (True, {cur + add - 1}); consume_tokens({cur}, {cap}, {add}, {too_big}) == (False, {cap})",
                    "coarse": c_mut, "ext": e_mut,
                    "tests": (((cur, cap, add, 1), (True, cap)), ((cur, cap, add, over), (True, cur + add - over)), ((cur, cap, add, too_big), (False, cap))),
                },
                {
                    "trace": f"FAIL consume_tokens({cur}, {cap}, {add}, {too_big}): expected (False, {cur}), got (False, {cur + add}); consume_tokens({cur}, {cap}, {add}, {over}) == (True, {cur + add - over})",
                    "coarse": c_mut, "ext": e_mut,
                    "tests": (((cur, cap, add, too_big), (False, cur)), ((cur, cap, add, over), (True, cur + add - over)), ((cur, cap, add, 1), (True, cap))),
                },
            ],
        )
    _append_unaided_sanity(
        out, family="rate_bucket", split="dev", buggy=buggy, fn_name="consume_tokens",
        prerequisites=("Return (bool, int); failed take reverts balance to min(cap, cur)",),
        candidates=tuple(CandidatePatch(f"P{i}", c) for i, c in enumerate(codes)),
        trace="FAIL consume_tokens(7, 10, 5, 13): expected (False, 7), got (False, 12)",
        coarse=c_mut, ext=e_mut,
        tests=(((7, 10, 5, 13), (False, 7)), ((7, 10, 5, 11), (True, 1))),
        canonical_patch_id="P3",
    )
    return out


def _build_interval_merge(rng: random.Random) -> list[RepairTask]:
    """Dev 4 (coarse 2/4 = 50%, ext 2/4 = 50%): coalesce(spans)."""
    buggy = (
        "def coalesce(spans):\n"
        "    out = []\n"
        "    for a, b in spans:\n"
        "        if out and a < out[-1][1]:\n"
        "            out[-1] = (out[-1][0], max(out[-1][1], b))\n"
        "        else:\n"
        "            out.append((a, b))\n"
        "    return out\n"
    )
    # Pair A (BOUNDARY_OFF_BY_ONE / EXACT_BOUNDARY / WRONG_VALUE / INTERIOR; BOTH KEEP_EXISTING + INCLUSIVE_LE):
    #   0: sort, merge touching (gap <= 0), keep zero-length spans
    #   1: sort, merge adjacent integer intervals (gap <= 1), keep zero-length spans
    # Pair B (EMPTY_OR_NONE_GUARD / NEGATIVE / INVARIANT_BROKEN / EMPTY_INPUT; BOTH DROP_OR_SKIP + INCLUSIVE_LE):
    #   2: normalize reversed (a>b -> (b,a)), drop empty (a==b), merge touching
    #   3: drop reversed AND empty (keep only a < b), merge touching
    codes = (
        (
            "def coalesce(spans):\n"
            "    out = []\n"
            "    for a, b in sorted(spans):\n"
            "        if out and a <= out[-1][1]:\n"
            "            out[-1] = (out[-1][0], max(out[-1][1], b))\n"
            "        else:\n"
            "            out.append((a, b))\n"
            "    return out\n"
        ),
        (
            "def coalesce(spans):\n"
            "    out = []\n"
            "    for a, b in sorted(spans):\n"
            "        if out and a <= out[-1][1] + 1:\n"
            "            out[-1] = (out[-1][0], max(out[-1][1], b))\n"
            "        else:\n"
            "            out.append((a, b))\n"
            "    return out\n"
        ),
        (
            "def coalesce(spans):\n"
            "    cleaned = [(min(a, b), max(a, b)) for a, b in spans if a != b]\n"
            "    out = []\n"
            "    for a, b in sorted(cleaned):\n"
            "        if out and a <= out[-1][1]:\n"
            "            out[-1] = (out[-1][0], max(out[-1][1], b))\n"
            "        else:\n"
            "            out.append((a, b))\n"
            "    return out\n"
        ),
        (
            "def coalesce(spans):\n"
            "    cleaned = [(a, b) for a, b in spans if a < b]\n"
            "    out = []\n"
            "    for a, b in sorted(cleaned):\n"
            "        if out and a <= out[-1][1]:\n"
            "            out[-1] = (out[-1][0], max(out[-1][1], b))\n"
            "        else:\n"
            "            out.append((a, b))\n"
            "    return out\n"
        ),
    )
    c_bnd = {"fault_class": "BOUNDARY_OFF_BY_ONE", "arg_domain": "EXACT_BOUNDARY", "error_kind": "WRONG_VALUE", "witness_bucket": "INTERIOR"}
    c_emp = {"fault_class": "EMPTY_OR_NONE_GUARD", "arg_domain": "NEGATIVE", "error_kind": "INVARIANT_BROKEN", "witness_bucket": "EMPTY_INPUT"}
    e_bnd = dict(c_bnd, fallback_policy="KEEP_EXISTING", boundary_mode="INCLUSIVE_LE")
    e_emp = dict(c_emp, fallback_policy="DROP_OR_SKIP", boundary_mode="INCLUSIVE_LE")

    out: list[RepairTask] = []
    params = [(1, 3, 6), (2, 5, 9), (4, 7, 11), (10, 13, 17)]
    for gi, (a, m, b) in enumerate(params):
        _append_4way_group(
            out, rng, family="interval_merge", split="dev", group_idx=gi,
            buggy=buggy, fn_name="coalesce", prerequisites=("Do not mutate input list; return list of 2-tuples",),
            raw_codes=codes,
            specs=[
                {
                    "trace": f"FAIL coalesce([({m}, {b}), ({a}, {m})]): expected [({a}, {b})], got [({m}, {b}), ({a}, {m})]; coalesce([({a}, {m}), ({m+1}, {b})]) == [({a}, {m}), ({m+1}, {b})]",
                    "coarse": c_bnd, "ext": e_bnd,
                    "tests": ((([(m, b), (a, m)],), [(a, b)]), (([(a, m), (m + 1, b)],), [(a, m), (m + 1, b)]), (([(b, b)],), [(b, b)])),
                },
                {
                    "trace": f"FAIL coalesce([({m+1}, {b}), ({a}, {m})]): expected [({a}, {b})], got [({m+1}, {b}), ({a}, {m})]",
                    "coarse": c_bnd, "ext": e_bnd,
                    "tests": ((([(m + 1, b), (a, m)],), [(a, b)]), (([(b, b)],), [(b, b)])),
                },
                {
                    "trace": f"FAIL coalesce([({b}, {b}), ({m}, {a})]): expected [({a}, {m})], got [({b}, {b}), ({m}, {a})]",
                    "coarse": c_emp, "ext": e_emp,
                    "tests": ((([(b, b), (m, a)],), [(a, m)]), (([(b, b)],), [])),
                },
                {
                    "trace": f"FAIL coalesce([({b}, {b}), ({m}, {a}), ({a}, {b})]): expected [({a}, {b})], got [({b}, {b}), ({m}, {a}), ({a}, {b})]; coalesce([({m}, {a})]) == []",
                    "coarse": c_emp, "ext": e_emp,
                    "tests": ((([(b, b), (m, a), (a, b)],), [(a, b)]), (([(m, a)],), []), (([(b, b)],), [])),
                },
            ],
        )
    _append_unaided_sanity(
        out, family="interval_merge", split="dev", buggy=buggy, fn_name="coalesce",
        prerequisites=("Do not mutate input list; drop any span with a >= b",),
        candidates=tuple(CandidatePatch(f"P{i}", c) for i, c in enumerate(codes)),
        trace="FAIL coalesce([(5, 1), (1, 4)]): expected [(1, 4)], got [(5, 1), (1, 4)]",
        coarse=c_emp, ext=e_emp,
        tests=((([(5, 1), (1, 4)],), [(1, 4)]), (([(5, 1)],), [])),
        canonical_patch_id="P3",
    )
    return out


def _build_ring_window(rng: random.Random) -> list[RepairTask]:
    """Dev 5 (coarse 2/4 = 50%, ext 3/4 = 75%): window_stat(vals, k)."""
    buggy = (
        "def window_stat(vals, k):\n"
        "    return [sum(vals[i:i+k]) // k for i in range(len(vals) - k)]\n"
    )
    # Pair A (BOUNDARY_OFF_BY_ONE / EXACT_BOUNDARY / WRONG_VALUE / HIGH_EDGE):
    #   0: include final window, floor int mean
    #   1: include final window, ceil int mean  <-- ext distinguishes FLOOR_DOWN vs CEIL_OR_ROUND!
    # Pair B (EMPTY_OR_NONE_GUARD / ZERO_OR_EMPTY / WRONG_VALUE / LOW_EDGE; BOTH RETURN_SENTINEL + FLOOR_DOWN):
    #   2: warmup prefix floor mean (k <= 0 -> [])
    #   3: tail-padded right-edge windows (pad last element to len k, k <= 0 -> [])
    codes = (
        (
            "def window_stat(vals, k):\n"
            "    if k <= 0 or len(vals) < k:\n"
            "        return []\n"
            "    return [sum(vals[i:i+k]) // k for i in range(len(vals) - k + 1)]\n"
        ),
        (
            "def window_stat(vals, k):\n"
            "    if k <= 0 or len(vals) < k:\n"
            "        return []\n"
            "    return [(sum(vals[i:i+k]) + k - 1) // k for i in range(len(vals) - k + 1)]\n"
        ),
        (
            "def window_stat(vals, k):\n"
            "    if k <= 0 or not vals:\n"
            "        return []\n"
            "    out = []\n"
            "    for i in range(len(vals)):\n"
            "        w = vals[max(0, i - k + 1):i + 1]\n"
            "        out.append(sum(w) // len(w))\n"
            "    return out\n"
        ),
        (
            "def window_stat(vals, k):\n"
            "    if k <= 0 or not vals:\n"
            "        return []\n"
            "    out = []\n"
            "    for i in range(len(vals)):\n"
            "        w = vals[i:i + k]\n"
            "        out.append(sum(w) // len(w))\n"
            "    return out\n"
        ),
    )
    c_bnd = {"fault_class": "BOUNDARY_OFF_BY_ONE", "arg_domain": "EXACT_BOUNDARY", "error_kind": "WRONG_VALUE", "witness_bucket": "HIGH_EDGE"}
    c_emp = {"fault_class": "EMPTY_OR_NONE_GUARD", "arg_domain": "ZERO_OR_EMPTY", "error_kind": "WRONG_VALUE", "witness_bucket": "LOW_EDGE"}
    e_floor = dict(c_bnd, fallback_policy="RETURN_SENTINEL", boundary_mode="FLOOR_DOWN")
    e_ceil = dict(c_bnd, fallback_policy="RETURN_SENTINEL", boundary_mode="CEIL_OR_ROUND")
    e_emp = dict(c_emp, fallback_policy="RETURN_SENTINEL", boundary_mode="FLOOR_DOWN")

    out: list[RepairTask] = []
    params = [([2, 5, 8, 11], 2), ([1, 4, 8, 11], 3), ([3, 6, 9, 12], 2), ([4, 9, 15, 20], 3)]
    for gi, (vals, k) in enumerate(params):
        buggy_o = [sum(vals[j : j + k]) // k for j in range(len(vals) - k)]
        f_o = [sum(vals[j : j + k]) // k for j in range(len(vals) - k + 1)]
        c_o = [(sum(vals[j : j + k]) + k - 1) // k for j in range(len(vals) - k + 1)]
        pre_o = [sum(vals[max(0, j - k + 1) : j + 1]) // len(vals[max(0, j - k + 1) : j + 1]) for j in range(len(vals))]
        suf_o = [sum(vals[j : j + k]) // len(vals[j : j + k]) for j in range(len(vals))]
        _append_4way_group(
            out, rng, family="ring_window", split="dev", group_idx=gi,
            buggy=buggy, fn_name="window_stat", prerequisites=("Return list[int]; do not mutate input",),
            raw_codes=codes,
            specs=[
                {"trace": f"FAIL window_stat({vals}, {k}): expected {f_o}, got {buggy_o}", "coarse": c_bnd, "ext": e_floor, "tests": (((vals, k), f_o), ((vals[:1], k), []))},
                {"trace": f"FAIL window_stat({vals}, {k}): expected {c_o}, got {buggy_o}", "coarse": c_bnd, "ext": e_ceil, "tests": (((vals, k), c_o), ((vals[:1], k), []))},
                {"trace": f"FAIL window_stat({vals}, {k}): expected {pre_o}, got {buggy_o}", "coarse": c_emp, "ext": e_emp, "tests": (((vals, k), pre_o), (([], k), []))},
                {"trace": f"FAIL window_stat({vals}, {k}): expected {suf_o}, got {buggy_o}", "coarse": c_emp, "ext": e_emp, "tests": (((vals, k), suf_o), (([], k), []))},
            ],
        )
    _append_unaided_sanity(
        out, family="ring_window", split="dev", buggy=buggy, fn_name="window_stat",
        prerequisites=("Return list[int] using ceiling integer division for full windows",),
        candidates=tuple(CandidatePatch(f"P{i}", c) for i, c in enumerate(codes)),
        trace="FAIL window_stat([2, 5, 8, 11], 2): expected [4, 7, 10], got [3, 6]",
        coarse=c_bnd, ext=e_ceil,
        tests=((([2, 5, 8, 11], 2), [4, 7, 10]), (([2], 2), [])),
        canonical_patch_id="P1",
    )
    return out


def _build_version_cmp(rng: random.Random) -> list[RepairTask]:
    """Dev 6 (coarse 2/4 = 50%, ext 2/4 = 50%): cmp_ver(a, b)."""
    buggy = (
        "def cmp_ver(a, b):\n"
        "    return -1 if a < b else (1 if a > b else 0)\n"
    )
    # Pair A (ORDER_OR_STABILITY / MULTI_SEGMENT / WRONG_VALUE / INTERIOR; BOTH NORMALIZE_INPUT + PRESERVE_ORDER):
    #   0: zero-pad missing trailing segments (`1.2 == 1.2.0`)
    #   1: compare common prefix only, shorter version sorts LOWER (`1.2 < 1.2.0`)
    # Pair B (SIGN_OR_DIRECTION / MULTI_SEGMENT / WRONG_VALUE / LOW_EDGE; BOTH NORMALIZE_INPUT + LEFT_OR_FIRST):
    #   2: prerelease sorts LOWER than release (`1.0-alpha < 1.0`), compare pre string lexicographically
    #   3: prerelease sorts LOWER than release, ignore pre tag name (all prereleases of same core equal)
    codes = (
        (
            "def cmp_ver(a, b):\n"
            "    pa = [int(x) for x in a.split('-')[0].split('.')]\n"
            "    pb = [int(x) for x in b.split('-')[0].split('.')]\n"
            "    n = max(len(pa), len(pb))\n"
            "    pa += [0] * (n - len(pa))\n"
            "    pb += [0] * (n - len(pb))\n"
            "    return -1 if pa < pb else (1 if pa > pb else 0)\n"
        ),
        (
            "def cmp_ver(a, b):\n"
            "    pa = [int(x) for x in a.split('-')[0].split('.')]\n"
            "    pb = [int(x) for x in b.split('-')[0].split('.')]\n"
            "    return -1 if pa < pb else (1 if pa > pb else 0)\n"
        ),
        (
            "def cmp_ver(a, b):\n"
            "    def key(s):\n"
            "        core, _, pre = s.partition('-')\n"
            "        return ([int(x) for x in core.split('.')], 0 if pre else 1, pre)\n"
            "    ka, kb = key(a), key(b)\n"
            "    return -1 if ka < kb else (1 if ka > kb else 0)\n"
        ),
        (
            "def cmp_ver(a, b):\n"
            "    def key(s):\n"
            "        core, _, pre = s.partition('-')\n"
            "        return ([int(x) for x in core.split('.')], 0 if pre else 1)\n"
            "    ka, kb = key(a), key(b)\n"
            "    return -1 if ka < kb else (1 if ka > kb else 0)\n"
        ),
    )
    c_ord = {"fault_class": "ORDER_OR_STABILITY", "arg_domain": "MULTI_SEGMENT", "error_kind": "WRONG_VALUE", "witness_bucket": "INTERIOR"}
    c_pre = {"fault_class": "SIGN_OR_DIRECTION", "arg_domain": "MULTI_SEGMENT", "error_kind": "WRONG_VALUE", "witness_bucket": "LOW_EDGE"}
    e_ord = dict(c_ord, fallback_policy="NORMALIZE_INPUT", boundary_mode="PRESERVE_ORDER")
    e_pre = dict(c_pre, fallback_policy="NORMALIZE_INPUT", boundary_mode="LEFT_OR_FIRST")

    out: list[RepairTask] = []
    params = [("1.2", "1.10"), ("2.9", "2.11"), ("3.4", "3.20"), ("4.8", "4.15")]
    for gi, (v1, v2) in enumerate(params):
        _append_4way_group(
            out, rng, family="version_cmp", split="dev", group_idx=gi,
            buggy=buggy, fn_name="cmp_ver", prerequisites=("Return -1, 0, or 1",),
            raw_codes=codes,
            specs=[
                {
                    "trace": f"FAIL cmp_ver({v1!r}, {v2!r}): expected -1, got 1; cmp_ver({v1!r}, '{v1}.0') == 0",
                    "coarse": c_ord, "ext": e_ord,
                    "tests": (((v1, v2), -1), ((v1, f"{v1}.0"), 0), ((f"{v1}.0-a", f"{v1}.0"), 0)),
                },
                {
                    "trace": f"FAIL cmp_ver({v1!r}, {v2!r}): expected -1, got 1; cmp_ver({v1!r}, '{v1}.0') == -1; cmp_ver('{v1}.0-a', '{v1}.0') == 0",
                    "coarse": c_ord, "ext": e_ord,
                    "tests": (((v1, v2), -1), ((v1, f"{v1}.0"), -1), ((f"{v1}.0-a", f"{v1}.0"), 0)),
                },
                {
                    "trace": f"FAIL cmp_ver('{v1}.0-alpha', '{v1}.0'): expected -1, got 1; cmp_ver('{v1}.0-alpha', '{v1}.0-beta') == -1",
                    "coarse": c_pre, "ext": e_pre,
                    "tests": (((f"{v1}.0-alpha", f"{v1}.0"), -1), ((f"{v1}.0-alpha", f"{v1}.0-beta"), -1), ((v1, v2), -1)),
                },
                {
                    "trace": f"FAIL cmp_ver('{v1}.0-alpha', '{v1}.0'): expected -1, got 1; cmp_ver('{v1}.0-alpha', '{v1}.0-beta') == 0",
                    "coarse": c_pre, "ext": e_pre,
                    "tests": (((f"{v1}.0-alpha", f"{v1}.0"), -1), ((f"{v1}.0-alpha", f"{v1}.0-beta"), 0), ((v1, v2), -1)),
                },
            ],
        )
    _append_unaided_sanity(
        out, family="version_cmp", split="dev", buggy=buggy, fn_name="cmp_ver",
        prerequisites=("Return -1, 0, or 1; all prereleases of the same numeric core compare equal",),
        candidates=tuple(CandidatePatch(f"P{i}", c) for i, c in enumerate(codes)),
        trace="FAIL cmp_ver('1.2.0-alpha', '1.2.0'): expected -1, got 1",
        coarse=c_pre, ext=e_pre,
        tests=((("1.2.0-alpha", "1.2.0"), -1), (("1.2.0-alpha", "1.2.0-beta"), 0)),
        canonical_patch_id="P3",
    )
    return out


# =========================================================================
# 6 STRICTLY UNTOUCHED `family_holdout` FAMILIES
#   3 families where `extended_facts` separates 3/4 patches (`75%` ceiling):
#     `retry_backoff`, `url_query`, `cron_step`
#   3 families where `extended_facts` separates 2/4 patches (`50%` ceiling):
#     `cache_evict`, `ledger_batch`, `text_wrap`
#   Overall exact Bayes ceilings on untouched `family_holdout` (96 trace_disambiguated):
#     silence = 25.0% (24/96)
#     typed_record_10b / typed_fact_set_20b = 50.0% (48/96)
#     typed_extended_16b = 62.5% (60/96)  --> 37.5 pp genuine headroom!
# =========================================================================


def _build_retry_backoff(rng: random.Random) -> list[RepairTask]:
    """Holdout 1 (coarse 2/4 = 50%, ext 3/4 = 75%): delay_ms(attempt, base, cap)."""
    buggy = (
        "def delay_ms(attempt, base, cap):\n"
        "    return base * (2 ** attempt)\n"
    )
    # Pair A (OVERFLOW_OR_CAP / NEGATIVE / WRONG_VALUE / LOW_EDGE):
    #   0: attempt < 0 -> 0, exponential capped at cap
    #   1: attempt < 0 -> base, exponential capped at cap  <-- collides with 0 even in ext!
    # Pair B (BOUNDARY_OFF_BY_ONE / EXACT_BOUNDARY / WRONG_VALUE / HIGH_EDGE):
    #   2: 1-indexed exponential capped at cap (attempt <= 1 -> min(cap, base))
    #   3: 0-indexed linear backoff base * (attempt + 1) capped at cap  <-- ext distinguishes via boundary_mode!
    codes = (
        (
            "def delay_ms(attempt, base, cap):\n"
            "    if attempt < 0:\n"
            "        return 0\n"
            "    return min(cap, base * (2 ** attempt))\n"
        ),
        (
            "def delay_ms(attempt, base, cap):\n"
            "    if attempt < 0:\n"
            "        return min(cap, base)\n"
            "    return min(cap, base * (2 ** attempt))\n"
        ),
        (
            "def delay_ms(attempt, base, cap):\n"
            "    if attempt <= 1:\n"
            "        return min(cap, base)\n"
            "    return min(cap, base * (2 ** (attempt - 1)))\n"
        ),
        (
            "def delay_ms(attempt, base, cap):\n"
            "    if attempt < 0:\n"
            "        return 0\n"
            "    return min(cap, base * (attempt + 1))\n"
        ),
    )
    c_neg = {"fault_class": "OVERFLOW_OR_CAP", "arg_domain": "NEGATIVE", "error_kind": "WRONG_VALUE", "witness_bucket": "LOW_EDGE"}
    c_bnd = {"fault_class": "BOUNDARY_OFF_BY_ONE", "arg_domain": "EXACT_BOUNDARY", "error_kind": "WRONG_VALUE", "witness_bucket": "HIGH_EDGE"}
    e_neg = dict(c_neg, fallback_policy="RETURN_SENTINEL", boundary_mode="INCLUSIVE_LE")
    e_1idx = dict(c_bnd, fallback_policy="CLAMP_OR_CAP", boundary_mode="STRICT_LT")
    e_lin = dict(c_bnd, fallback_policy="CLAMP_OR_CAP", boundary_mode="OTHER_MODE")

    out: list[RepairTask] = []
    params = [(10, 100), (8, 90), (15, 180), (20, 220)]
    for gi, (base, cap) in enumerate(params):
        _append_4way_group(
            out, rng, family="retry_backoff", split="family_holdout", group_idx=gi,
            buggy=buggy, fn_name="delay_ms", prerequisites=("Return non-negative int",),
            raw_codes=codes,
            specs=[
                {
                    "trace": f"FAIL delay_ms(-1, {base}, {cap}): expected 0, got {base / 2}; delay_ms(2, {base}, {cap}) == {base * 4}",
                    "coarse": c_neg, "ext": e_neg,
                    "tests": (((-1, base, cap), 0), ((2, base, cap), base * 4), ((5, base, cap), cap)),
                },
                {
                    "trace": f"FAIL delay_ms(-1, {base}, {cap}): expected {base}, got {base / 2}; delay_ms(2, {base}, {cap}) == {base * 4}",
                    "coarse": c_neg, "ext": e_neg,
                    "tests": (((-1, base, cap), base), ((2, base, cap), base * 4), ((5, base, cap), cap)),
                },
                {
                    "trace": f"FAIL delay_ms(1, {base}, {cap}): expected {base}, got {base * 2}; delay_ms(3, {base}, {cap}) == {base * 4}",
                    "coarse": c_bnd, "ext": e_1idx,
                    "tests": (((1, base, cap), base), ((3, base, cap), base * 4), ((6, base, cap), cap)),
                },
                {
                    "trace": f"FAIL delay_ms(2, {base}, {cap}): expected {base * 3}, got {base * 4}",
                    "coarse": c_bnd, "ext": e_lin,
                    "tests": (((2, base, cap), base * 3), ((0, base, cap), base), ((20, base, cap), cap)),
                },
            ],
        )
    _append_unaided_sanity(
        out, family="retry_backoff", split="family_holdout", buggy=buggy, fn_name="delay_ms",
        prerequisites=("Return non-negative int using linear backoff base * (attempt + 1)",),
        candidates=tuple(CandidatePatch(f"P{i}", c) for i, c in enumerate(codes)),
        trace="FAIL delay_ms(2, 10, 100): expected 30, got 40",
        coarse=c_bnd, ext=e_lin,
        tests=(((2, 10, 100), 30), ((0, 10, 100), 10)),
        canonical_patch_id="P3",
    )
    return out


def _build_cache_evict(rng: random.Random) -> list[RepairTask]:
    """Holdout 2 (coarse 2/4 = 50%, ext 2/4 = 50%): cache_keys(ops, cap)."""
    buggy = (
        "def cache_keys(ops, cap):\n"
        "    keys = []\n"
        "    for k in ops:\n"
        "        if k not in keys:\n"
        "            keys.append(k)\n"
        "        if len(keys) > cap:\n"
        "            keys.pop(0)\n"
        "    return keys\n"
    )
    # Pair A (DELETION_OR_EVICTION / DUPLICATE_KEY / STATE_DRIFT / INTERIOR; BOTH DROP_OR_SKIP + PRESERVE_ORDER):
    #   0: LRU (hit moves key to tail; evict head)
    #   1: MRU (hit moves key to tail; evict most-recently-used tail before appending new!)
    # Pair B (OVERFLOW_OR_CAP / ABOVE_CAP / INVARIANT_BROKEN / HIGH_EDGE; BOTH DROP_OR_SKIP + RIGHT_OR_LAST):
    #   2: LIFO (no refresh on hit; evict tail when full)
    #   3: LFU-lite / lex-smallest eviction (no refresh; evict min(keys) when full)
    codes = (
        (
            "def cache_keys(ops, cap):\n"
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
        (
            "def cache_keys(ops, cap):\n"
            "    if cap <= 0:\n"
            "        return []\n"
            "    keys = []\n"
            "    for k in ops:\n"
            "        if k in keys:\n"
            "            keys.remove(k)\n"
            "            keys.append(k)\n"
            "        else:\n"
            "            if len(keys) >= cap:\n"
            "                keys.pop()\n"
            "            keys.append(k)\n"
            "    return keys\n"
        ),
        (
            "def cache_keys(ops, cap):\n"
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
        (
            "def cache_keys(ops, cap):\n"
            "    if cap <= 0:\n"
            "        return []\n"
            "    keys = []\n"
            "    for k in ops:\n"
            "        if k not in keys:\n"
            "            if len(keys) >= cap:\n"
            "                keys.remove(min(keys))\n"
            "            keys.append(k)\n"
            "    return keys\n"
        ),
    )
    c_dup = {"fault_class": "DELETION_OR_EVICTION", "arg_domain": "DUPLICATE_KEY", "error_kind": "STATE_DRIFT", "witness_bucket": "INTERIOR"}
    c_cap = {"fault_class": "OVERFLOW_OR_CAP", "arg_domain": "ABOVE_CAP", "error_kind": "INVARIANT_BROKEN", "witness_bucket": "HIGH_EDGE"}
    e_dup = dict(c_dup, fallback_policy="DROP_OR_SKIP", boundary_mode="PRESERVE_ORDER")
    e_cap = dict(c_cap, fallback_policy="DROP_OR_SKIP", boundary_mode="RIGHT_OR_LAST")

    out: list[RepairTask] = []
    # Note b < a < c so min([a, b]) == b (distinct from pop(0)=a and pop()=b!) -> wait: pick (b, a, c) where a > b!
    params = [("b", "a", "c"), ("k2", "k1", "k3"), ("m", "d", "z"), ("y", "e", "w")]
    for gi, (x, y, z) in enumerate(params):
        # Sequence [x, y, x, z] with cap=2:
        #   buggy (FIFO): [x,y] -> x ignored -> z evicts x -> [y, z]
        #   0 (LRU):      [x,y] -> x -> [y,x] -> z evicts y -> [x, z]
        #   1 (MRU):      [x,y] -> x -> [y,x] -> z evicts x (tail!) -> [y, z] (same as buggy on [x,y,x,z], differs on [x,y,z]: MRU -> [x,z], buggy -> [y,z]!)
        #   2 (LIFO):     [x,y] -> x ignored -> z evicts y (tail!) -> [x, z] (differs from LRU on [x,y,z]: LIFO -> [x,z], LRU -> [y,z]!)
        #   3 (min-evict): since y < x, on [x, y, z] min is y -> evicts y -> [x, z], wait on [y, x, z] min is y -> [x, z] whereas LIFO on [y, x, z] -> [y, z]!
        seq_dup = [x, y, x, z]
        seq_ord = [y, x, z]
        seq_rev = [x, y, z]
        _append_4way_group(
            out, rng, family="cache_evict", split="family_holdout", group_idx=gi,
            buggy=buggy, fn_name="cache_keys", prerequisites=("Return list[str] of length <= max(0, cap)",),
            raw_codes=codes,
            specs=[
                {
                    "trace": f"FAIL cache_keys({seq_dup}, 2): expected [{x!r}, {z!r}], got [{y!r}, {z!r}]; cache_keys({seq_rev}, 2) == [{y!r}, {z!r}]",
                    "coarse": c_dup, "ext": e_dup,
                    "tests": (((seq_dup, 2), [x, z]), ((seq_rev, 2), [y, z]), (([x], 0), [])),
                },
                {
                    "trace": f"FAIL cache_keys({seq_rev}, 2): expected [{x!r}, {z!r}], got [{y!r}, {z!r}]; cache_keys({seq_dup}, 2) == [{y!r}, {z!r}]",
                    "coarse": c_dup, "ext": e_dup,
                    "tests": (((seq_rev, 2), [x, z]), ((seq_dup, 2), [y, z]), (([x], 0), [])),
                },
                {
                    "trace": f"FAIL cache_keys({seq_ord}, 2): expected [{y!r}, {z!r}], got [{x!r}, {z!r}]; cache_keys({seq_dup}, 2) == [{x!r}, {z!r}]",
                    "coarse": c_cap, "ext": e_cap,
                    "tests": (((seq_ord, 2), [y, z]), ((seq_dup, 2), [x, z]), (([x], 0), [])),
                },
                {
                    "trace": f"FAIL cache_keys({seq_rev}, 2): expected [{x!r}, {z!r}], got [{y!r}, {z!r}]; cache_keys({seq_ord}, 2) == [{x!r}, {z!r}]",
                    "coarse": c_cap, "ext": e_cap,
                    "tests": (((seq_rev, 2), [x, z]), ((seq_ord, 2), [x, z]), (([x], 0), [])),
                },
            ],
        )
    _append_unaided_sanity(
        out, family="cache_evict", split="family_holdout", buggy=buggy, fn_name="cache_keys",
        prerequisites=("Return list[str]; evict lexicographically smallest key on capacity overflow",),
        candidates=tuple(CandidatePatch(f"P{i}", c) for i, c in enumerate(codes)),
        trace="FAIL cache_keys(['b', 'a', 'c'], 2): expected ['b', 'c'], got ['a', 'c']",
        coarse=c_cap, ext=e_cap,
        tests=(((["b", "a", "c"], 2), ["b", "c"]), ((["a", "b", "c"], 2), ["b", "c"])),
        canonical_patch_id="P3",
    )
    return out


def _build_url_query(rng: random.Random) -> list[RepairTask]:
    """Holdout 3 (coarse 2/4 = 50%, ext 3/4 = 75%): decode_qs(qs)."""
    buggy = (
        "def decode_qs(qs):\n"
        "    out = {}\n"
        "    for part in qs.split('&'):\n"
        "        k, v = part.split('=')\n"
        "        out[k] = v\n"
        "    return out\n"
    )
    # Pair A (ORDER_OR_STABILITY / DUPLICATE_KEY / WRONG_VALUE / INTERIOR):
    #   0: keep first duplicate value
    #   1: join duplicate values with ','  <-- collides with 0 in coarse, ext distinguishes KEEP_EXISTING vs NORMALIZE_INPUT!
    # Pair B (EMPTY_OR_NONE_GUARD / ZERO_OR_EMPTY / EXCEPTION_RAISED / EMPTY_INPUT; BOTH RETURN_SENTINEL + LEFT_OR_FIRST):
    #   2: missing '=' -> value ''
    #   3: missing '=' -> value 'true'
    codes = (
        (
            "def decode_qs(qs):\n"
            "    out = {}\n"
            "    for part in qs.split('&'):\n"
            "        if not part:\n"
            "            continue\n"
            "        k, _, v = part.partition('=')\n"
            "        if k not in out:\n"
            "            out[k] = v\n"
            "    return out\n"
        ),
        (
            "def decode_qs(qs):\n"
            "    out = {}\n"
            "    for part in qs.split('&'):\n"
            "        if not part:\n"
            "            continue\n"
            "        k, _, v = part.partition('=')\n"
            "        out[k] = f'{out[k]},{v}' if k in out else v\n"
            "    return out\n"
        ),
        (
            "def decode_qs(qs):\n"
            "    out = {}\n"
            "    for part in qs.split('&'):\n"
            "        if not part:\n"
            "            continue\n"
            "        k, _, v = part.partition('=')\n"
            "        out[k] = v\n"
            "    return out\n"
        ),
        (
            "def decode_qs(qs):\n"
            "    out = {}\n"
            "    for part in qs.split('&'):\n"
            "        if not part:\n"
            "            continue\n"
            "        k, sep, v = part.partition('=')\n"
            "        out[k] = v if sep else 'true'\n"
            "    return out\n"
        ),
    )
    c_dup = {"fault_class": "ORDER_OR_STABILITY", "arg_domain": "DUPLICATE_KEY", "error_kind": "WRONG_VALUE", "witness_bucket": "INTERIOR"}
    c_emp = {"fault_class": "EMPTY_OR_NONE_GUARD", "arg_domain": "ZERO_OR_EMPTY", "error_kind": "EXCEPTION_RAISED", "witness_bucket": "EMPTY_INPUT"}
    e_dup_first = dict(c_dup, fallback_policy="KEEP_EXISTING", boundary_mode="LEFT_OR_FIRST")
    e_dup_join = dict(c_dup, fallback_policy="NORMALIZE_INPUT", boundary_mode="PRESERVE_ORDER")
    e_emp = dict(c_emp, fallback_policy="RETURN_SENTINEL", boundary_mode="LEFT_OR_FIRST")

    out: list[RepairTask] = []
    params = [("a", "1", "2"), ("k", "x", "y"), ("id", "7", "8"), ("tag", "m", "n")]
    for gi, (k, v1, v2) in enumerate(params):
        dup = f"{k}={v1}&{k}={v2}"
        bare = f"{k}={v1}&flag&{k}={v2}"
        _append_4way_group(
            out, rng, family="url_query", split="family_holdout", group_idx=gi,
            buggy=buggy, fn_name="decode_qs", prerequisites=("Return dict[str, str]",),
            raw_codes=codes,
            specs=[
                {"trace": f"FAIL decode_qs({dup!r}): expected {{{k!r}: {v1!r}}}, got {{{k!r}: {v2!r}}}", "coarse": c_dup, "ext": e_dup_first, "tests": (((dup,), {k: v1}), (("",), {}))},
                {"trace": f"FAIL decode_qs({dup!r}): expected {{{k!r}: {f'{v1},{v2}'!r}}}, got {{{k!r}: {v2!r}}}", "coarse": c_dup, "ext": e_dup_join, "tests": (((dup,), {k: f"{v1},{v2}"}), (("",), {}))},
                {"trace": f"FAIL decode_qs({bare!r}): expected {{{k!r}: {v2!r}, 'flag': ''}}, got ValueError", "coarse": c_emp, "ext": e_emp, "tests": (((bare,), {k: v2, "flag": ""}), (("",), {}))},
                {"trace": f"FAIL decode_qs({bare!r}): expected {{{k!r}: {v2!r}, 'flag': 'true'}}, got ValueError", "coarse": c_emp, "ext": e_emp, "tests": (((bare,), {k: v2, "flag": "true"}), (("",), {}))},
            ],
        )
    _append_unaided_sanity(
        out, family="url_query", split="family_holdout", buggy=buggy, fn_name="decode_qs",
        prerequisites=("Return dict[str, str]; join duplicate keys with ','",),
        candidates=tuple(CandidatePatch(f"P{i}", c) for i, c in enumerate(codes)),
        trace="FAIL decode_qs('a=1&a=2'): expected {'a': '1,2'}, got {'a': '2'}",
        coarse=c_dup, ext=e_dup_join,
        tests=((("a=1&a=2",), {"a": "1,2"}), (("",), {})),
        canonical_patch_id="P1",
    )
    return out


def _build_ledger_batch(rng: random.Random) -> list[RepairTask]:
    """Holdout 4 (coarse 2/4 = 50%, ext 2/4 = 50%): settle_batch(bal, txns, floor)."""
    buggy = (
        "def settle_batch(bal, txns, floor):\n"
        "    for d in txns:\n"
        "        bal += d\n"
        "    return bal\n"
    )
    # Pair A (OVERFLOW_OR_CAP / NEGATIVE / INVARIANT_BROKEN / LOW_EDGE; BOTH DROP_OR_SKIP + INCLUSIVE_LE):
    #   0: skip any single txn breaching floor (continue remaining txns)
    #   1: halt batch immediately on first txn breaching floor (keep partial balance before breach!)
    # Pair B (STATE_MUTATION / NEGATIVE / STATE_DRIFT / LOW_EDGE; BOTH CLAMP_OR_CAP + INCLUSIVE_LE):
    #   2: clamp after each step (`cur = max(floor, cur + d)`)
    #   3: clamp only at the end (`max(floor, bal + sum(txns))`)
    codes = (
        (
            "def settle_batch(bal, txns, floor):\n"
            "    cur = bal\n"
            "    for d in txns:\n"
            "        if cur + d >= floor:\n"
            "            cur += d\n"
            "    return cur\n"
        ),
        (
            "def settle_batch(bal, txns, floor):\n"
            "    cur = bal\n"
            "    for d in txns:\n"
            "        if cur + d < floor:\n"
            "            break\n"
            "        cur += d\n"
            "    return cur\n"
        ),
        (
            "def settle_batch(bal, txns, floor):\n"
            "    cur = bal\n"
            "    for d in txns:\n"
            "        cur = max(floor, cur + d)\n"
            "    return cur\n"
        ),
        (
            "def settle_batch(bal, txns, floor):\n"
            "    return max(floor, bal + sum(txns))\n"
        ),
    )
    c_ov = {"fault_class": "OVERFLOW_OR_CAP", "arg_domain": "NEGATIVE", "error_kind": "INVARIANT_BROKEN", "witness_bucket": "LOW_EDGE"}
    c_st = {"fault_class": "STATE_MUTATION", "arg_domain": "NEGATIVE", "error_kind": "STATE_DRIFT", "witness_bucket": "LOW_EDGE"}
    e_ov = dict(c_ov, fallback_policy="DROP_OR_SKIP", boundary_mode="INCLUSIVE_LE")
    e_st = dict(c_st, fallback_policy="CLAMP_OR_CAP", boundary_mode="INCLUSIVE_LE")

    out: list[RepairTask] = []
    # Pick txns so ALL 4 patches produce 4 DISTINCT outputs on the same (bal, txns, floor):
    # e.g. bal=10, floor=0, txns=[-3, -10, 5]:
    #   buggy = 2
    #   0 (skip):  10 -> 7 -> skip(-10) -> 12
    #   1 (halt):  10 -> 7 -> break -> 7
    #   2 (step-clamp): 10 -> 7 -> 0 -> 5
    #   3 (end-clamp):  max(0, 2) -> 2 (wait: equals buggy! use txns=[-3, -15, 5] -> buggy=-3, end-clamp=0, step-clamp=5, halt=7, skip=12 -> ALL 5 DISTINCT!)
    params = [(10, 0, [-3, -15, 5]), (20, 5, [-4, -20, 6]), (15, 2, [-5, -18, 7]), (25, 4, [-6, -25, 8])]
    for gi, (bal, fl, txns) in enumerate(params):
        bug_v = bal + sum(txns)
        skip_v = bal + txns[0] + txns[2]
        halt_v = bal + txns[0]
        step_v = fl + txns[2]
        end_v = max(fl, bug_v)
        assert len({bug_v, skip_v, halt_v, step_v, end_v}) == 5
        _append_4way_group(
            out, rng, family="ledger_batch", split="family_holdout", group_idx=gi,
            buggy=buggy, fn_name="settle_batch", prerequisites=("Return int >= floor",),
            raw_codes=codes,
            specs=[
                {"trace": f"FAIL settle_batch({bal}, {txns}, {fl}): expected {skip_v}, got {bug_v}", "coarse": c_ov, "ext": e_ov, "tests": (((bal, txns, fl), skip_v), ((bal, [2], fl), bal + 2))},
                {"trace": f"FAIL settle_batch({bal}, {txns}, {fl}): expected {halt_v}, got {bug_v}", "coarse": c_ov, "ext": e_ov, "tests": (((bal, txns, fl), halt_v), ((bal, [2], fl), bal + 2))},
                {"trace": f"FAIL settle_batch({bal}, {txns}, {fl}): expected {step_v}, got {bug_v}", "coarse": c_st, "ext": e_st, "tests": (((bal, txns, fl), step_v), ((bal, [2], fl), bal + 2))},
                {"trace": f"FAIL settle_batch({bal}, {txns}, {fl}): expected {end_v}, got {bug_v}", "coarse": c_st, "ext": e_st, "tests": (((bal, txns, fl), end_v), ((bal, [2], fl), bal + 2))},
            ],
        )
    _append_unaided_sanity(
        out, family="ledger_batch", split="family_holdout", buggy=buggy, fn_name="settle_batch",
        prerequisites=("Return int >= floor; halt batch on first overdraft",),
        candidates=tuple(CandidatePatch(f"P{i}", c) for i, c in enumerate(codes)),
        trace="FAIL settle_batch(10, [-3, -15, 5], 0): expected 7, got -3",
        coarse=c_ov, ext=e_ov,
        tests=(((10, [-3, -15, 5], 0), 7),),
        canonical_patch_id="P1",
    )
    return out


def _build_text_wrap(rng: random.Random) -> list[RepairTask]:
    """Holdout 5 (coarse 2/4 = 50%, ext 2/4 = 50%): pack_lines(text, width)."""
    buggy = (
        "def pack_lines(text, width):\n"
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
    # Pair A (OVERFLOW_OR_CAP / ABOVE_CAP / INVARIANT_BROKEN / HIGH_EDGE; BOTH CLAMP_OR_CAP + INCLUSIVE_LE):
    #   0: hard-break long word into width chunks
    #   1: truncate long word to width (drop excess chars)
    # Pair B (BOUNDARY_OFF_BY_ONE / EXACT_BOUNDARY / WRONG_VALUE / HIGH_EDGE; BOTH KEEP_EXISTING + INCLUSIVE_LE):
    #   2: keep long word unbroken on its own line, count separating space (`len(cur) + 1 + len(w) <= width`)
    #   3: keep long word unbroken, greedy strict `< width` (reserve 1 trailing margin column)
    codes = (
        (
            "def pack_lines(text, width):\n"
            "    words = text.split()\n"
            "    if width <= 0 or not words:\n"
            "        return []\n"
            "    chunks = [w[j:j+width] for w in words for j in range(0, len(w), width)]\n"
            "    lines, cur = [], chunks[0]\n"
            "    for w in chunks[1:]:\n"
            "        if len(cur) + 1 + len(w) <= width:\n"
            "            cur = cur + ' ' + w\n"
            "        else:\n"
            "            lines.append(cur)\n"
            "            cur = w\n"
            "    lines.append(cur)\n"
            "    return lines\n"
        ),
        (
            "def pack_lines(text, width):\n"
            "    words = text.split()\n"
            "    if width <= 0 or not words:\n"
            "        return []\n"
            "    words = [w[:width] for w in words]\n"
            "    lines, cur = [], words[0]\n"
            "    for w in words[1:]:\n"
            "        if len(cur) + 1 + len(w) <= width:\n"
            "            cur = cur + ' ' + w\n"
            "        else:\n"
            "            lines.append(cur)\n"
            "            cur = w\n"
            "    lines.append(cur)\n"
            "    return lines\n"
        ),
        (
            "def pack_lines(text, width):\n"
            "    words = text.split()\n"
            "    if width <= 0 or not words:\n"
            "        return []\n"
            "    lines, cur = [], words[0]\n"
            "    for w in words[1:]:\n"
            "        if len(cur) + 1 + len(w) <= width:\n"
            "            cur = cur + ' ' + w\n"
            "        else:\n"
            "            lines.append(cur)\n"
            "            cur = w\n"
            "    lines.append(cur)\n"
            "    return lines\n"
        ),
        (
            "def pack_lines(text, width):\n"
            "    words = text.split()\n"
            "    if width <= 0 or not words:\n"
            "        return []\n"
            "    lines, cur = [], words[0]\n"
            "    for w in words[1:]:\n"
            "        if len(cur) + 1 + len(w) < width:\n"
            "            cur = cur + ' ' + w\n"
            "        else:\n"
            "            lines.append(cur)\n"
            "            cur = w\n"
            "    lines.append(cur)\n"
            "    return lines\n"
        ),
    )
    c_ov = {"fault_class": "OVERFLOW_OR_CAP", "arg_domain": "ABOVE_CAP", "error_kind": "INVARIANT_BROKEN", "witness_bucket": "HIGH_EDGE"}
    c_bn = {"fault_class": "BOUNDARY_OFF_BY_ONE", "arg_domain": "EXACT_BOUNDARY", "error_kind": "WRONG_VALUE", "witness_bucket": "HIGH_EDGE"}
    e_ov = dict(c_ov, fallback_policy="CLAMP_OR_CAP", boundary_mode="INCLUSIVE_LE")
    e_bn = dict(c_bn, fallback_policy="KEEP_EXISTING", boundary_mode="INCLUSIVE_LE")

    out: list[RepairTask] = []
    # Pick text where first two words have len(w0)+1+len(w1) == width AND third word > width!
    # e.g. "ab cd efghij", width=5:
    #   buggy: cur='ab cd' (len 4<=5 -> 'ab cd'), then efghij -> ['ab cd', 'efghij'] (same as 2! Add extra space or "ab cde fghijk" w=5!)
    #   Let's use "ab cd ef ghijkl", width=5 ->
    #   buggy: 'ab' (2<=5), 'ab cd' (2+2=4<=5), 'ab cd ef' (5+2=7>5) -> ['ab cd', 'ef', 'ghijkl']
    #   Wait: buggy on "ab cde fghijk" width=5: len('ab')+len('cde')=5<=5 -> buggy puts 'ab cde' (6 chars!) on one line!
    #   Whereas 2 gives ['ab', 'cde', 'fghijk'] AND on "ab cd fghijk" width=5: 2 gives ['ab cd', 'fghijk'], 3 gives ['ab', 'cd', 'fghijk'], 0 gives ['ab cd', 'fghij', 'k'], 1 gives ['ab cd', 'fghij']!
    params = [("ab cd fghijk", "ab cde", 5), ("hi by pqrstu", "hi bye", 5), ("aa bb cccccc", "aa bbb", 5), ("no go xyzwvu", "no got", 5)]
    for gi, (txt, exact_txt, w) in enumerate(params):
        ws = txt.split()
        o_brk = [f"{ws[0]} {ws[1]}", ws[2][:w], ws[2][w:]]
        o_trc = [f"{ws[0]} {ws[1]}", ws[2][:w]]
        o_le = [f"{ws[0]} {ws[1]}", ws[2]]
        o_lt = [ws[0], ws[1], ws[2]]
        ex_ws = exact_txt.split()
        _append_4way_group(
            out, rng, family="text_wrap", split="family_holdout", group_idx=gi,
            buggy=buggy, fn_name="pack_lines", prerequisites=("Return list[str]",),
            raw_codes=codes,
            specs=[
                {"trace": f"FAIL pack_lines({txt!r}, {w}): expected {o_brk}, got {o_le}", "coarse": c_ov, "ext": e_ov, "tests": (((txt, w), o_brk), (("", w), []))},
                {"trace": f"FAIL pack_lines({txt!r}, {w}): expected {o_trc}, got {o_le}", "coarse": c_ov, "ext": e_ov, "tests": (((txt, w), o_trc), (("", w), []))},
                {"trace": f"FAIL pack_lines({exact_txt!r}, {w}): expected {ex_ws}, got [{exact_txt!r}]; pack_lines({txt!r}, {w}) == {o_le}", "coarse": c_bn, "ext": e_bn, "tests": (((exact_txt, w), ex_ws), ((txt, w), o_le), (("", w), []))},
                {"trace": f"FAIL pack_lines({txt!r}, {w}): expected {o_lt}, got {o_le}", "coarse": c_bn, "ext": e_bn, "tests": (((txt, w), o_lt), (("", w), []))},
            ],
        )
    _append_unaided_sanity(
        out, family="text_wrap", split="family_holdout", buggy=buggy, fn_name="pack_lines",
        prerequisites=("Return list[str]; truncate any word longer than width",),
        candidates=tuple(CandidatePatch(f"P{i}", c) for i, c in enumerate(codes)),
        trace="FAIL pack_lines('ab cd fghijk', 5): expected ['ab cd', 'fghij'], got ['ab cd', 'fghijk']",
        coarse=c_ov, ext=e_ov,
        tests=((("ab cd fghijk", 5), ["ab cd", "fghij"]),),
        canonical_patch_id="P1",
    )
    return out


def _build_cron_step(rng: random.Random) -> list[RepairTask]:
    """Holdout 6 (coarse 2/4 = 50%, ext 3/4 = 75%): schedule_tick(now, start, step, limit)."""
    buggy = (
        "def schedule_tick(now, start, step, limit):\n"
        "    t = start\n"
        "    while t < now:\n"
        "        t += step\n"
        "    return t\n"
    )
    # Pair A (BOUNDARY_OFF_BY_ONE / EXACT_BOUNDARY / WRONG_VALUE / INTERIOR):
    #   0: strict > now, return None past limit
    #   1: inclusive >= now, return None past limit  <-- ext distinguishes STRICT_LT vs INCLUSIVE_LE!
    # Pair B (OVERFLOW_OR_CAP / ABOVE_CAP / WRONG_VALUE / HIGH_EDGE; BOTH CLAMP_OR_CAP + STRICT_LT):
    #   2: strict > now, clamp past limit to `limit`
    #   3: strict > now, clamp past limit to last grid tick `<= limit`!
    codes = (
        (
            "def schedule_tick(now, start, step, limit):\n"
            "    if step <= 0:\n"
            "        raise ValueError('step must be positive')\n"
            "    t = start if now < start else start + ((now - start) // step + 1) * step\n"
            "    return t if t <= limit else None\n"
        ),
        (
            "def schedule_tick(now, start, step, limit):\n"
            "    if step <= 0:\n"
            "        raise ValueError('step must be positive')\n"
            "    if now <= start:\n"
            "        t = start\n"
            "    else:\n"
            "        rem = (now - start) % step\n"
            "        t = now if rem == 0 else now + (step - rem)\n"
            "    return t if t <= limit else None\n"
        ),
        (
            "def schedule_tick(now, start, step, limit):\n"
            "    if step <= 0:\n"
            "        raise ValueError('step must be positive')\n"
            "    t = start if now < start else start + ((now - start) // step + 1) * step\n"
            "    return min(t, limit)\n"
        ),
        (
            "def schedule_tick(now, start, step, limit):\n"
            "    if step <= 0:\n"
            "        raise ValueError('step must be positive')\n"
            "    t = start if now < start else start + ((now - start) // step + 1) * step\n"
            "    last_grid = start + ((limit - start) // step) * step\n"
            "    return min(t, last_grid)\n"
        ),
    )
    c_bn = {"fault_class": "BOUNDARY_OFF_BY_ONE", "arg_domain": "EXACT_BOUNDARY", "error_kind": "WRONG_VALUE", "witness_bucket": "INTERIOR"}
    c_ov = {"fault_class": "OVERFLOW_OR_CAP", "arg_domain": "ABOVE_CAP", "error_kind": "WRONG_VALUE", "witness_bucket": "HIGH_EDGE"}
    e_bn_lt = dict(c_bn, fallback_policy="RETURN_SENTINEL", boundary_mode="STRICT_LT")
    e_bn_le = dict(c_bn, fallback_policy="RETURN_SENTINEL", boundary_mode="INCLUSIVE_LE")
    e_ov = dict(c_ov, fallback_policy="CLAMP_OR_CAP", boundary_mode="STRICT_LT")

    out: list[RepairTask] = []
    # Pick limit NOT on grid so `last_grid < limit`!
    params = [(0, 5, 22, 10), (2, 4, 21, 10), (1, 6, 23, 13), (3, 5, 26, 13)]
    for gi, (st, step, lim, on_grid) in enumerate(params):
        last_grid = st + ((lim - st) // step) * step
        assert last_grid < lim
        _append_4way_group(
            out, rng, family="cron_step", split="family_holdout", group_idx=gi,
            buggy=buggy, fn_name="schedule_tick", prerequisites=("Raise ValueError if step <= 0; return int or None",),
            raw_codes=codes,
            specs=[
                {"trace": f"FAIL schedule_tick({on_grid}, {st}, {step}, {lim}): expected {on_grid + step}, got {on_grid}; schedule_tick({lim}, {st}, {step}, {lim}) is None", "coarse": c_bn, "ext": e_bn_lt, "tests": (((on_grid, st, step, lim), on_grid + step), ((lim, st, step, lim), None), ((on_grid, st, 0, lim), ("RAISES", "ValueError")))},
                {"trace": f"FAIL schedule_tick({lim}, {st}, {step}, {lim}): expected None, got {last_grid + step}; schedule_tick({on_grid}, {st}, {step}, {lim}) == {on_grid}", "coarse": c_bn, "ext": e_bn_le, "tests": (((on_grid, st, step, lim), on_grid), ((lim, st, step, lim), None), ((on_grid, st, 0, lim), ("RAISES", "ValueError")))},
                {"trace": f"FAIL schedule_tick({lim}, {st}, {step}, {lim}): expected {lim}, got {last_grid + step}", "coarse": c_ov, "ext": e_ov, "tests": (((on_grid, st, step, lim), on_grid + step), ((lim, st, step, lim), lim), ((on_grid, st, 0, lim), ("RAISES", "ValueError")))},
                {"trace": f"FAIL schedule_tick({lim}, {st}, {step}, {lim}): expected {last_grid}, got {last_grid + step}", "coarse": c_ov, "ext": e_ov, "tests": (((on_grid, st, step, lim), on_grid + step), ((lim, st, step, lim), last_grid), ((on_grid, st, 0, lim), ("RAISES", "ValueError")))},
            ],
        )
    _append_unaided_sanity(
        out, family="cron_step", split="family_holdout", buggy=buggy, fn_name="schedule_tick",
        prerequisites=("Raise ValueError if step <= 0; clamp past limit to last grid tick <= limit",),
        candidates=tuple(CandidatePatch(f"P{i}", c) for i, c in enumerate(codes)),
        trace="FAIL schedule_tick(22, 0, 5, 22): expected 20, got 25",
        coarse=c_ov, ext=e_ov,
        tests=(((22, 0, 5, 22), 20), ((10, 0, 5, 22), 15)),
        canonical_patch_id="P3",
    )
    return out


def build_benchmark_v2(seed: str = BENCHMARK_SEED) -> list[RepairTask]:
    rng = random.Random(seed)
    builders = (
        _build_range_clamp,
        _build_parser_delim,
        _build_rate_bucket,
        _build_interval_merge,
        _build_ring_window,
        _build_version_cmp,
        _build_retry_backoff,
        _build_cache_evict,
        _build_url_query,
        _build_ledger_batch,
        _build_text_wrap,
        _build_cron_step,
    )
    tasks: list[RepairTask] = []
    for fn in builders:
        tasks.extend(fn(rng))
    return tasks


def export_manifest(tasks: list[RepairTask], out_path: Path) -> dict[str, Any]:
    by_split: dict[str, int] = {}
    by_mode: dict[str, int] = {}
    by_family: dict[str, int] = {}
    for t in tasks:
        by_split[t.split] = by_split.get(t.split, 0) + 1
        by_mode[t.mode] = by_mode.get(t.mode, 0) + 1
        by_family[t.family] = by_family.get(t.family, 0) + 1
    blob = json.dumps([asdict(t) for t in tasks], sort_keys=True, ensure_ascii=True).encode("utf-8")
    manifest = {
        "schema": "bits-coop-repair-v2-manifest/v1",
        "seed": BENCHMARK_SEED,
        "total_tasks": len(tasks),
        "family_count": len(by_family),
        "dev_families": list(DEV_FAMILIES),
        "holdout_families": list(HOLDOUT_FAMILIES),
        "by_split": by_split,
        "by_mode": by_mode,
        "by_family": by_family,
        "tasks_sha256": hashlib.sha256(blob).hexdigest(),
    }
    out_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    ts = build_benchmark_v2()
    m = export_manifest(ts, here / "benchmark_manifest_v2.json")
    print(json.dumps(m, indent=2))
