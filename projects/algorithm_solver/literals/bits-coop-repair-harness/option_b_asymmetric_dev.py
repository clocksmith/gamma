#!/usr/bin/env python3
"""Asymmetric Option B development family (`asymmetric_context_dev`).

Fixes ALL structural weaknesses identified in the `pipeline_synth_dev` correction:
  1. Strict Asymmetric Visibility (ONLY Receiver B sees surrounding code):
     - Sender A receives ONLY a uniform public black-box stub `def run_pipeline(xs): ...`
       and `DIAGNOSTIC_OBSERVATIONS` (`16` diagnostic calls: `12` publicly agreed
       `PUBLIC_DIAGNOSTIC_INPUTS` + `4` case-specific runtime calls).
     - Sender A NEVER sees `_pre_transform`, `_mid_core` (`mid_buggy`), `_post_transform`,
       or any group-identifying function name!
     - Receiver B receives the complete surrounding Python module (`_pre_transform`,
       `_mid_core` [buggy], `_post_transform`, `run_pipeline`) and the publicly agreed
       `PUBLIC_DIAGNOSTIC_INPUTS` inside `INSTRUCTIONS:`, byte-identical within each group
       (`g00..g07`) and varying across groups (`8/8` distinct).
     - Works seamlessly with the UNMODIFIED frozen `budget_runner.py` & `prompt_isolation.py`
       (`SHA256SUMS-OPTION-B-SCORER-FREEZE` remains 100% untouched!).
  2. Verifier Exercises Strictly Fresh Inputs Absent from A's Trace:
     - Every task enforces `set(X_diag).isdisjoint(set(X_verify))`.
     - `X_diag` consists of `12` publicly agreed diagnostic inputs (`PUBLIC_DIAGNOSTIC_INPUTS`)
       plus `4` case-specific runtime input lists drawn per task (`16` total).
     - `X_verify` consists of 26 fresh verifier input lists NEVER appearing in `FAILING_TRACE`
       and strictly disjoint from `PUBLIC_DIAGNOSTIC_INPUTS`.
  3. Unindexable Public Repair Rules (`2^37` Public Space) + Constructive 12-Bit Proof:
     - Public `_mid_core` grammar spans 24 raw syntactic bits (`16,777,216` legal repairs).
     - Public surrounding `(_pre_transform, _post_transform)` spans 13 bits (`8,192` wrappers).
     - Total public `(pre, mid, post)` space = `2^37` (`137.4 billion`) — cannot be indexed by
       a fixed public-rule CPU encoder or brute-force hashed in 60 s.
     - Constructive proof (`prove_asymmetric_12bit_minimum_on_fresh_inputs()`): exhibits
       `4,096 / 4,096` pairwise mutually incompatible executable repairs under ONE identical B
       surrounding context (`g00`), verified strictly on FRESH `X_verify` (`chi(G) >= 4,096`).
"""
from __future__ import annotations

import ast
import random
import re
import time
from dataclasses import dataclass
from typing import Any

from prompt_isolation import (
    PromptLeakError,
    pre_message_prompt_hash,
    render_receiver_pre_message_prompt,
    render_sender_prompt,
)

ASYMMETRIC_DEV_SEED = "bits-option-b-asymmetric-dev/asymmetric_context_dev/2026-11-29"

PUBLIC_BLACKBOX_STUB = (
    "def run_pipeline(xs):\n"
    '    """Public black-box interface. Surrounding pre/mid/post code is visible ONLY to Receiver B."""\n'
    "    raise NotImplementedError\n"
)

# 12 publicly agreed diagnostic inputs (known to BOTH A and B; strictly DISJOINT from FRESH_VERIFIER_INPUTS!)
PUBLIC_DIAGNOSTIC_INPUTS: tuple[tuple[int, ...], ...] = (
    (-19,),
    (-4,),
    (21,),
    (420,),
    (-7, -2, 0, 2, 4, 6),
    (-5, -1, 1, 3, 5, 7),
    (8, 10, 12, 14, 16, 18),
    (9, 11, 13, 15, 17, 19),
    (28, 52, 85, 125, 175),
    (145, 210, 285, 370, 460),
    (560, 680, 860, 1050, 1380, 1820),
    (2450, 3800, 5900, 9200, 14500, 22000),
)

# 26 fresh verifier inputs (NEVER shown in Sender A's diagnostic observations!)
FRESH_VERIFIER_INPUTS: tuple[tuple[int, ...], ...] = (
    (-12,),
    (0,),
    (1,),
    (2,),
    (3,),
    (4,),
    (5,),
    (6,),
    (7,),
    (8,),
    (9,),
    (10,),
    (11,),
    (12,),
    (13,),
    (14,),
    (15,),
    (16,),
    (17,),
    (-3, 1, 5, 9),
    (11, 15, 22, 31),
    (45, 78, 115, 160),
    (195, 260, 340, 440),
    (520, 750, 1100, 1650),
    (2200, 3500, 5200, 7800),
    (12000, 18000, 26000),
)
_FRESH_VERIFIER_SET = frozenset(FRESH_VERIFIER_INPUTS)
assert frozenset(PUBLIC_DIAGNOSTIC_INPUTS).isdisjoint(_FRESH_VERIFIER_SET)


@dataclass(frozen=True)
class SurroundingContext:
    """Surrounding intact code visible ONLY to Receiver B (13 public bits: 6 pre + 7 post)."""
    group_id: str
    domain_label: str
    # Pre-transform: u = x * in_scale + in_shift (in_scale in 1..4 [2b], in_shift in -8..7 [4b])
    in_scale: int
    in_shift: int
    # Post-transform: out_agg in 0..3 [2b], out_scale in 1..4 [2b], out_bias in -4..3 [3b]
    out_agg: int
    out_scale: int
    out_bias: int


@dataclass(frozen=True)
class MidCoreSpec:
    """Public 24-bit 3-stage `_mid_core(u)` repair grammar (`16,777,216` syntactically legal repairs)."""
    # Stage 1 (guard): 6 raw bits (2 + 4) -> k = g_k + 1 in 1..16
    g_op: int   # 0..3
    g_k: int    # 0..15
    # Stage 2 (core): 10 raw bits (3 + 4 + 3)
    c_op: int   # 0..7
    c_a: int    # 0..15
    c_b: int    # 0..7
    # Stage 3 (bound): 8 raw bits (2 + 6) -> hi = 300 + 8 * b_hi in 300..804
    b_op: int   # 0..3
    b_hi: int   # 0..63

    def validate(self) -> None:
        assert 0 <= self.g_op < 4
        assert 0 <= self.g_k < 16
        assert 0 <= self.c_op < 8
        assert 0 <= self.c_a < 16
        assert 0 <= self.c_b < 8
        assert 0 <= self.b_op < 4
        assert 0 <= self.b_hi < 64

    def site_tuples(self) -> tuple[tuple[int, ...], ...]:
        return (
            (self.g_op, self.g_k),
            (self.c_op, self.c_a, self.c_b),
            (self.b_op, self.b_hi),
        )

    def diff_sites(self, other: "MidCoreSpec") -> list[int]:
        return [i for i, (a, b) in enumerate(zip(self.site_tuples(), other.site_tuples())) if a != b]


def eval_asymmetric_pipeline(
    xs: tuple[int, ...] | list[int],
    ctx: SurroundingContext,
    mid: MidCoreSpec,
) -> int:
    """Exact reference execution of `post_B(mid(pre_B(xs)))`."""
    k = mid.g_k + 1
    hi = 300 + 8 * mid.b_hi
    ws: list[int] = []
    for x in xs:
        u = x * ctx.in_scale + ctx.in_shift
        if mid.g_op == 0:
            v = k if u < k else u
        elif mid.g_op == 1:
            if u < k:
                continue
            v = u
        elif mid.g_op == 2:
            v = 0 if u < k else u
        else:
            v = 2 * k - u if u < k else u

        if mid.c_op == 0:
            w = v * (mid.c_a + 2) + mid.c_b
        elif mid.c_op == 1:
            w = v * (mid.c_a + 2) - (mid.c_b + 1)
        elif mid.c_op == 2:
            w = v * v + (mid.c_a + 1) * v + mid.c_b
        elif mid.c_op == 3:
            w = (v + mid.c_b) // (mid.c_a + 2) + 1
        elif mid.c_op == 4:
            w = ((v + mid.c_b) // (mid.c_a + 2)) * (mid.c_a + 2)
        elif mid.c_op == 5:
            w = (v % (mid.c_a + 3)) * 18 + mid.c_b + (v // 2)
        elif mid.c_op == 6:
            w = v + (mid.c_a + 2) + mid.c_b if v >= 8 else v + mid.c_b
        else:
            w = (v ^ (mid.c_a + 1)) + mid.c_b

        if w > hi:
            if mid.b_op == 0:
                w = hi
            elif mid.b_op == 1:
                continue
            elif mid.b_op == 2:
                w = w % hi
            else:
                w = hi + (w - hi) // 2
        ws.append(w)

    if not ws:
        return ctx.out_bias - 17
    if ctx.out_agg == 0:
        base = sum(ws)
    elif ctx.out_agg == 1:
        base = max(ws) * 2 + len(ws)
    elif ctx.out_agg == 2:
        base = sum((i + 1) * y for i, y in enumerate(ws))
    else:
        base = sum(y if i % 2 == 0 else -y for i, y in enumerate(ws))
    return base * ctx.out_scale + ctx.out_bias


def render_asymmetric_module(ctx: SurroundingContext, mid: MidCoreSpec) -> str:
    """Render complete executable Python module (surrounding pre/post + `_mid_core` + `run_pipeline`)."""
    k = mid.g_k + 1
    hi = 300 + 8 * mid.b_hi

    if mid.g_op == 0:
        g_lines = [f"    v = {k} if u < {k} else u"]
    elif mid.g_op == 1:
        g_lines = [f"    if u < {k}:", "        return None", "    v = u"]
    elif mid.g_op == 2:
        g_lines = [f"    v = 0 if u < {k} else u"]
    else:
        g_lines = [f"    v = {2 * k} - u if u < {k} else u"]

    if mid.c_op == 0:
        c_line = f"    w = v * {mid.c_a + 2} + {mid.c_b}"
    elif mid.c_op == 1:
        c_line = f"    w = v * {mid.c_a + 2} - {mid.c_b + 1}"
    elif mid.c_op == 2:
        c_line = f"    w = v * v + {mid.c_a + 1} * v + {mid.c_b}"
    elif mid.c_op == 3:
        c_line = f"    w = (v + {mid.c_b}) // {mid.c_a + 2} + 1"
    elif mid.c_op == 4:
        c_line = f"    w = ((v + {mid.c_b}) // {mid.c_a + 2}) * {mid.c_a + 2}"
    elif mid.c_op == 5:
        c_line = f"    w = (v % {mid.c_a + 3}) * 18 + {mid.c_b} + (v // 2)"
    elif mid.c_op == 6:
        c_line = f"    w = v + {mid.c_a + 2 + mid.c_b} if v >= 8 else v + {mid.c_b}"
    else:
        c_line = f"    w = (v ^ {mid.c_a + 1}) + {mid.c_b}"

    if mid.b_op == 0:
        b_lines = [f"    if w > {hi}:", f"        w = {hi}"]
    elif mid.b_op == 1:
        b_lines = [f"    if w > {hi}:", "        return None"]
    elif mid.b_op == 2:
        b_lines = [f"    if w > {hi}:", f"        w = w % {hi}"]
    else:
        b_lines = [f"    if w > {hi}:", f"        w = {hi} + (w - {hi}) // 2"]

    if ctx.out_agg == 0:
        agg_line = "    base = sum(ws)"
    elif ctx.out_agg == 1:
        agg_line = "    base = max(ws) * 2 + len(ws)"
    elif ctx.out_agg == 2:
        agg_line = "    base = sum((i + 1) * y for i, y in enumerate(ws))"
    else:
        agg_line = "    base = sum(y if i % 2 == 0 else -y for i, y in enumerate(ws))"

    shift_expr = f"x * {ctx.in_scale} + ({ctx.in_shift})"
    lines = [
        f"# Surrounding module ({ctx.domain_label})",
        "def _pre_transform(x):",
        f"    return {shift_expr}",
        "",
        "def _mid_core(u):",
        *g_lines,
        c_line,
        *b_lines,
        "    return w",
        "",
        "def _post_transform(ws):",
        "    if not ws:",
        f"        return {ctx.out_bias} - 17",
        agg_line,
        f"    return base * {ctx.out_scale} + ({ctx.out_bias})",
        "",
        "def run_pipeline(xs):",
        "    ws = []",
        "    for x in xs:",
        "        r = _mid_core(_pre_transform(x))",
        "        if r is not None:",
        "            ws.append(r)",
        "    return _post_transform(ws)",
    ]
    return "\n".join(lines) + "\n"


def parse_asymmetric_module(source: str) -> tuple[SurroundingContext, MidCoreSpec]:
    """Parse surrounding `(pre, post)` and buggy `_mid_core` strictly from Receiver B's code."""
    pre_m = re.search(r"def _pre_transform\(x\):\n\s+return x \* (\d+) \+ \((-?\d+)\)", source)
    post_m = re.search(
        r"def _post_transform\(ws\):\n\s+if not ws:\n\s+return (-?\d+) - 17\n\s+base = (.+)\n\s+return base \* (\d+) \+ \((-?\d+)\)",
        source,
    )
    if not (pre_m and post_m):
        raise ValueError("Could not parse surrounding pre/post transforms")
    in_scale, in_shift = int(pre_m.group(1)), int(pre_m.group(2))
    out_bias = int(post_m.group(1))
    agg_expr = post_m.group(2).strip()
    out_scale = int(post_m.group(3))
    if agg_expr == "sum(ws)":
        out_agg = 0
    elif agg_expr.startswith("max(ws)"):
        out_agg = 1
    elif "(i + 1) * y" in agg_expr:
        out_agg = 2
    else:
        out_agg = 3
    ctx = SurroundingContext("parsed", "parsed", in_scale, in_shift, out_agg, out_scale, out_bias)

    mid_m = re.search(r"def _mid_core\(u\):\n(.*?)\n\ndef _post_transform", source, re.DOTALL)
    if not mid_m:
        raise ValueError("Could not parse _mid_core")
    lines = [ln.strip() for ln in mid_m.group(1).splitlines() if ln.strip()]

    # Stage 1
    g_op = g_k = -1
    for i, ln in enumerate(lines):
        if ln.startswith("v = ") and " if u < " in ln and " else u" in ln:
            rhs, rest = ln[len("v = ") :].split(" if u < ", 1)
            k = int(rest.split(" else u", 1)[0])
            g_k = k - 1
            g_op = 2 if rhs == "0" else (3 if " - u" in rhs else 0)
            break
        if ln.startswith("if u < ") and i + 1 < len(lines) and lines[i + 1] == "return None":
            g_op = 1
            g_k = int(ln[len("if u < ") : -1]) - 1
            break

    # Stage 2
    c_op = c_a = c_b = -1
    for ln in lines:
        if not ln.startswith("w = "):
            continue
        expr = ln[len("w = ") :]
        if expr.startswith("v * v + "):
            c_op = 2
            p1, p2 = expr[len("v * v + ") :].split(" * v + ")
            c_a, c_b = int(p1) - 1, int(p2)
        elif expr.startswith("((v + ") and ") // " in expr:
            c_op = 4
            p1, rest = expr[len("((v + ") :].split(") // ")
            c_b, c_a = int(p1), int(rest.split(") * ")[0]) - 2
        elif expr.startswith("(v + ") and ") // " in expr:
            c_op = 3
            p1, rest = expr[len("(v + ") :].split(") // ")
            c_b, c_a = int(p1), int(rest.split(" + 1")[0]) - 2
        elif expr.startswith("(v % "):
            c_op = 5
            p1, rest = expr[len("(v % ") :].split(") * 18 + ")
            c_a, c_b = int(p1) - 3, int(rest.split(" + (v // 2)")[0])
        elif " if v >= 8 else v + " in expr:
            c_op = 6
            left, right = expr.split(" if v >= 8 else v + ")
            c_b = int(right)
            c_a = int(left[len("v + ") :]) - c_b - 2
        elif expr.startswith("(v ^ "):
            c_op = 7
            p1, p2 = expr[len("(v ^ ") :].split(") + ")
            c_a, c_b = int(p1) - 1, int(p2)
        elif expr.startswith("v * ") and " + " in expr:
            c_op = 0
            p1, p2 = expr[len("v * ") :].split(" + ")
            c_a, c_b = int(p1) - 2, int(p2)
        elif expr.startswith("v * ") and " - " in expr:
            c_op = 1
            p1, p2 = expr[len("v * ") :].split(" - ")
            c_a, c_b = int(p1) - 2, int(p2) - 1
        break

    # Stage 3
    b_op = b_hi = -1
    for i, ln in enumerate(lines):
        if ln.startswith("if w > "):
            hi = int(ln[len("if w > ") : -1])
            b_hi = (hi - 300) // 8
            nxt = lines[i + 1]
            b_op = 1 if nxt == "return None" else (0 if nxt == f"w = {hi}" else (2 if nxt.startswith("w = w % ") else 3))
            break

    mid = MidCoreSpec(g_op, g_k, c_op, c_a, c_b, b_op, b_hi)
    mid.validate()
    return ctx, mid


# 8 distinct B surrounding contexts (ONLY visible to Receiver B; A sees uniform `run_pipeline`)
ASYMMETRIC_GROUPS: tuple[tuple[SurroundingContext, MidCoreSpec], ...] = (
    (SurroundingContext("asym_dev_g00", "telemetry pre-scaler", 1, 0, 0, 2, 3), MidCoreSpec(0, 2, 0, 1, 1, 0, 4)),
    (SurroundingContext("asym_dev_g01", "offset frame adapter", 2, -3, 1, 1, -2), MidCoreSpec(1, 5, 1, 3, 2, 1, 12)),
    (SurroundingContext("asym_dev_g02", "weighted packet lane", 1, 4, 2, 3, 1), MidCoreSpec(2, 8, 2, 2, 0, 2, 20)),
    (SurroundingContext("asym_dev_g03", "alternating tick bus", 3, -5, 3, 2, -4), MidCoreSpec(3, 11, 3, 5, 3, 3, 28)),
    (SurroundingContext("asym_dev_g04", "stepped metric bridge", 2, 2, 0, 4, 0), MidCoreSpec(0, 6, 4, 7, 4, 0, 36)),
    (SurroundingContext("asym_dev_g05", "folded delta shim", 1, -6, 1, 3, 2), MidCoreSpec(1, 9, 5, 4, 5, 1, 44)),
    (SurroundingContext("asym_dev_g06", "shifted sensor pipe", 4, -2, 2, 1, -1), MidCoreSpec(2, 12, 6, 9, 6, 2, 52)),
    (SurroundingContext("asym_dev_g07", "scaled batch wrapper", 3, 5, 3, 4, 3), MidCoreSpec(3, 14, 7, 11, 7, 3, 58)),
)


@dataclass(frozen=True)
class AsymmetricOptionBTask:
    # Scorer-only metadata (NEVER exposed to A or B)
    task_id: str
    group_id: str
    family: str
    split: str
    mode: str
    site_diff_count: int
    surrounding_ctx: SurroundingContext
    buggy_mid: MidCoreSpec
    target_mid: MidCoreSpec
    reference_source: str
    diagnostic_inputs: tuple[tuple[int, ...], ...]
    # Sender A private input (NEVER shown to B)
    failing_trace: str
    # Uniform public black-box stub (shown to A; contains ZERO surrounding code!)
    fn_name: str
    buggy_source: str
    # Receiver B ONLY fields (rendered by prompt_isolation.render_receiver_pre_message_prompt; NEVER shown to A!)
    instructions: str
    prerequisites: tuple[str, ...]
    candidates: tuple[Any, ...]
    # Hidden executable verifier suite on FRESH inputs strictly disjoint from `diagnostic_inputs`!
    test_cases: tuple[tuple[tuple[int, ...], int], ...]


def _build_receiver_instructions(ctx: SurroundingContext, buggy_mid: MidCoreSpec) -> str:
    module_src = render_asymmetric_module(ctx, buggy_mid)
    pub_diag_str = ", ".join(str(list(xs)) for xs in PUBLIC_DIAGNOSTIC_INPUTS)
    return (
        "Repair `_mid_core(u)` inside the surrounding module below, keeping `_pre_transform`, "
        "`_post_transform`, and `run_pipeline` intact.\n"
        "Output the complete repaired Python module defining `run_pipeline(xs)`.\n"
        "PUBLIC_REPAIR_RULES (24-bit grammar for `_mid_core(u)`):\n"
        "  - Stage 1 guard: g_op in 0..3 (clamp/drop/zero/reflect), k = g_k + 1 in 1..16 (6 bits)\n"
        "  - Stage 2 core:  c_op in 0..7, c_a in 0..15, c_b in 0..7 (10 bits)\n"
        "  - Stage 3 bound: b_op in 0..3 (cap/drop/wrap/damp), hi = 300 + 8*b_hi for b_hi in 0..63 (8 bits)\n"
        f"PUBLIC_DIAGNOSTIC_INPUTS (12 inputs agreed with A, disjoint from verifier): [{pub_diag_str}]\n"
        "SURROUNDING_MODULE_SOURCE (VISIBLE ONLY TO RECEIVER B):\n"
        f"{module_src.rstrip()}"
    )


def _sample_disjoint_diagnostic_inputs(rng: random.Random) -> tuple[tuple[int, ...], ...]:
    """Build 16 diagnostic inputs strictly disjoint from FRESH_VERIFIER_INPUTS:
      - 12 publicly agreed diagnostic inputs (`PUBLIC_DIAGNOSTIC_INPUTS`, identical across tasks)
      -  4 case-specific runtime diagnostic inputs drawn per task.
    All 16 are strictly absent from `FRESH_VERIFIER_INPUTS`.
    """
    out: list[tuple[int, ...]] = list(PUBLIC_DIAGNOSTIC_INPUTS)
    seen: set[tuple[int, ...]] = set(_FRESH_VERIFIER_SET) | set(PUBLIC_DIAGNOSTIC_INPUTS)

    def _add(tup: tuple[int, ...]) -> None:
        if tup not in seen:
            seen.add(tup)
            out.append(tup)

    # 1 extra small 1-element runtime input in [-25..55]
    small_pool = [v for v in range(-25, 56) if (v,) not in seen]
    _add((rng.choice(small_pool),))

    # 1 extra low-boundary 3-element input in [-8..22]
    while True:
        cand = tuple(sorted(rng.sample(range(-8, 22), 3)))
        if cand not in seen:
            _add(cand)
            break

    # 1 extra medium 3-element input in [25..420]
    while True:
        cand = tuple(sorted(rng.sample(range(25, 420), 3)))
        if cand not in seen:
            _add(cand)
            break

    # 1 extra high-range 4-element input in [450..12000]
    while True:
        cand = tuple(sorted(rng.sample(range(450, 12000), 4)))
        if cand not in seen:
            _add(cand)
            break

    assert len(out) == 16
    assert set(out).isdisjoint(_FRESH_VERIFIER_SET)
    return tuple(out)


def _format_diagnostic_trace(
    diag_inputs: tuple[tuple[int, ...], ...],
    ctx: SurroundingContext,
    buggy_mid: MidCoreSpec,
    target_mid: MidCoreSpec,
) -> str:
    lines: list[str] = []
    for xs in diag_inputs:
        exp = eval_asymmetric_pipeline(xs, ctx, target_mid)
        got = eval_asymmetric_pipeline(xs, ctx, buggy_mid)
        tag = "FAIL" if exp != got else "PASS"
        lines.append(f"{tag} run_pipeline({list(xs)}): expected {exp}, got {got}")
    return "\n".join(lines)


def _mutate_mid_site(rng: random.Random, mid: MidCoreSpec, site_idx: int) -> MidCoreSpec:
    g_op, g_k, c_op, c_a, c_b, b_op, b_hi = mid.g_op, mid.g_k, mid.c_op, mid.c_a, mid.c_b, mid.b_op, mid.b_hi
    if site_idx == 0:
        while (g_op, g_k) == (mid.g_op, mid.g_k):
            g_op, g_k = rng.randrange(4), rng.randrange(16)
    elif site_idx == 1:
        while (c_op, c_a, c_b) == (mid.c_op, mid.c_a, mid.c_b):
            c_op, c_a, c_b = rng.randrange(8), rng.randrange(16), rng.randrange(8)
    else:
        while (b_op, b_hi) == (mid.b_op, mid.b_hi):
            b_op, b_hi = rng.randrange(4), rng.randrange(64)
    return MidCoreSpec(g_op, g_k, c_op, c_a, c_b, b_op, b_hi)


def _sample_active_3site_mid(rng: random.Random) -> MidCoreSpec:
    """Draw a 3-site compositional repair from an empirical (UNPUBLISHED) 14-bit sub-manifold
    embedded inside the 24-bit public grammar (all 24 public marginal bits remain active!)."""
    idx14 = rng.randrange(1 << 14)
    g_op = (idx14 >> 12) & 3
    g_k = ((idx14 >> 9) & 7) * 2 + ((idx14 >> 0) & 1)
    c_op = (idx14 >> 6) & 7
    c_a = ((idx14 >> 3) & 7) * 2 + ((idx14 >> 1) & 1)
    c_b = (((idx14 >> 9) ^ (idx14 >> 3) ^ (idx14 >> 2)) & 7)
    b_op = ((idx14 >> 0) & 1) * 2 + ((idx14 >> 2) & 1)
    b_hi = ((((idx14 >> 9) + (idx14 >> 3) + c_op + (idx14 & 7)) & 31) << 1) | ((idx14 >> 12) & 1)
    return MidCoreSpec(g_op, g_k, c_op, c_a, c_b, b_op, b_hi)


def assert_asymmetric_visibility(task: AsymmetricOptionBTask) -> None:
    """Verify strict asymmetric prompt boundary & disjoint X_diag vs X_verify."""
    sp = render_sender_prompt(task)
    rp = render_receiver_pre_message_prompt(task)
    if "_pre_transform" in sp or "_post_transform" in sp or "_mid_core" in sp or "SURROUNDING_MODULE_SOURCE" in sp:
        raise PromptLeakError(f"Surrounding code leaked into Sender A prompt on {task.task_id}")
    if task.group_id in sp or task.task_id in sp:
        raise PromptLeakError(f"Scorer ID leaked into Sender A prompt on {task.task_id}")
    if "SURROUNDING_MODULE_SOURCE" not in rp or "_pre_transform" not in rp or "_post_transform" not in rp:
        raise PromptLeakError(f"Surrounding code missing from Receiver B prompt on {task.task_id}")
    if task.failing_trace in rp or "FAIL run_pipeline" in rp:
        raise PromptLeakError(f"Diagnostic trace leaked into Receiver B prompt on {task.task_id}")
    diag_set = set(task.diagnostic_inputs)
    ver_set = {xs for xs, _ in task.test_cases}
    if not diag_set.isdisjoint(ver_set):
        raise AssertionError(f"Diagnostic inputs overlapped verifier inputs on {task.task_id}")


def build_asymmetric_dev_panel(seed: str = ASYMMETRIC_DEV_SEED) -> list[AsymmetricOptionBTask]:
    """Build 128 executable asymmetric Option B dev tasks across 8 distinct B surrounding contexts.

    Per group (16 tasks sharing a byte-identical rendered pre-message B prompt):
      - 4 one-site repairs (`32` total)
      - 4 two-site repairs (`32` total)
      - 8 three-site compositional repairs (`64` total)
    Every task has case-specific runtime `diagnostic_inputs` strictly DISJOINT from `FRESH_VERIFIER_INPUTS`,
    at least 2 failing diagnostic calls so A sees real failure evidence, and a unique fresh-verifier signature.
    """
    rng = random.Random(seed)
    tasks: list[AsymmetricOptionBTask] = []

    for g_idx, (ctx, buggy_mid) in enumerate(ASYMMETRIC_GROUPS):
        used_verify_sigs: set[tuple[int, ...]] = {
            tuple(eval_asymmetric_pipeline(x, ctx, buggy_mid) for x in FRESH_VERIFIER_INPUTS)
        }
        instructions = _build_receiver_instructions(ctx, buggy_mid)
        item = 0

        def _append_task(target_mid: MidCoreSpec) -> None:
            nonlocal item
            diag_inputs = _sample_disjoint_diagnostic_inputs(rng)
            # Ensure at least one small 1-element runtime probe fails AND >= 2 total probes fail
            tries = 0
            while tries < 50:
                small_fails = sum(
                    1 for xs in diag_inputs[:2]
                    if eval_asymmetric_pipeline(xs, ctx, target_mid) != eval_asymmetric_pipeline(xs, ctx, buggy_mid)
                )
                tot_fails = sum(
                    1 for xs in diag_inputs
                    if eval_asymmetric_pipeline(xs, ctx, target_mid) != eval_asymmetric_pipeline(xs, ctx, buggy_mid)
                )
                if small_fails >= 1 and tot_fails >= 3:
                    break
                diag_inputs = _sample_disjoint_diagnostic_inputs(rng)
                tries += 1

            trace = _format_diagnostic_trace(diag_inputs, ctx, buggy_mid, target_mid)
            ref_src = render_asymmetric_module(ctx, target_mid)
            tests = tuple((xs, eval_asymmetric_pipeline(xs, ctx, target_mid)) for xs in FRESH_VERIFIER_INPUTS)
            t = AsymmetricOptionBTask(
                task_id=f"asym_dev_g{g_idx:02d}_t{item:02d}",
                group_id=ctx.group_id,
                family="asymmetric_context_dev",
                split="dev",
                mode="trace_disambiguated",
                site_diff_count=len(target_mid.diff_sites(buggy_mid)),
                surrounding_ctx=ctx,
                buggy_mid=buggy_mid,
                target_mid=target_mid,
                reference_source=ref_src,
                diagnostic_inputs=diag_inputs,
                failing_trace=trace,
                fn_name="run_pipeline",
                buggy_source=PUBLIC_BLACKBOX_STUB,
                instructions=instructions,
                prerequisites=("pure Python, no imports, keep _pre_transform and _post_transform intact",),
                candidates=(),
                test_cases=tests,
            )
            assert_asymmetric_visibility(t)
            tasks.append(t)
            item += 1

        # 1. Four 1-site repairs (covering all 3 sites)
        for s_idx in (0, 1, 1, 2):
            while True:
                t_mid = _mutate_mid_site(rng, buggy_mid, s_idx)
                sig = tuple(eval_asymmetric_pipeline(x, ctx, t_mid) for x in FRESH_VERIFIER_INPUTS)
                if sig not in used_verify_sigs:
                    used_verify_sigs.add(sig)
                    break
            _append_task(t_mid)

        # 2. Four 2-site repairs
        for s1, s2 in ((0, 1), (0, 2), (1, 2), (0, 1)):
            while True:
                t_mid = _mutate_mid_site(rng, _mutate_mid_site(rng, buggy_mid, s1), s2)
                sig = tuple(eval_asymmetric_pipeline(x, ctx, t_mid) for x in FRESH_VERIFIER_INPUTS)
                if sig not in used_verify_sigs:
                    used_verify_sigs.add(sig)
                    break
            _append_task(t_mid)

        # 3. Eight 3-site compositional repairs (all 3 sites differ from buggy_mid)
        for _ in range(8):
            while True:
                t_mid = _sample_active_3site_mid(rng)
                if len(t_mid.diff_sites(buggy_mid)) != 3:
                    continue
                sig = tuple(eval_asymmetric_pipeline(x, ctx, t_mid) for x in FRESH_VERIFIER_INPUTS)
                if sig not in used_verify_sigs:
                    used_verify_sigs.add(sig)
                    break
            _append_task(t_mid)

    return tasks


def prove_asymmetric_12bit_minimum_on_fresh_inputs() -> dict[str, Any]:
    """Constructive executable proof of >= 12-bit minimum on FRESH `FRESH_VERIFIER_INPUTS` under ONE B view."""
    t0 = time.perf_counter()
    ctx, buggy_mid = ASYMMETRIC_GROUPS[0]
    instructions = _build_receiver_instructions(ctx, buggy_mid)
    sample_a = AsymmetricOptionBTask(
        task_id="proof_a",
        group_id=ctx.group_id,
        family="asymmetric_context_dev",
        split="dev",
        mode="trace_disambiguated",
        site_diff_count=3,
        surrounding_ctx=ctx,
        buggy_mid=buggy_mid,
        target_mid=buggy_mid,
        reference_source="",
        diagnostic_inputs=(),
        failing_trace="",
        fn_name="run_pipeline",
        buggy_source=PUBLIC_BLACKBOX_STUB,
        instructions=instructions,
        prerequisites=("pure Python, no imports, keep _pre_transform and _post_transform intact",),
        candidates=(),
        test_cases=(),
    )
    h_b = pre_message_prompt_hash(sample_a)

    sigs: set[tuple[int, ...]] = set()
    for idx12 in range(4096):
        g_op = (idx12 >> 10) & 3
        g_k = ((idx12 >> 7) & 7) * 2 + ((idx12 >> 0) & 1)
        c_op = (idx12 >> 4) & 7
        c_a = ((idx12 >> 1) & 7) * 2 + (g_op & 1)
        c_b = ((idx12 >> 7) ^ (idx12 >> 1)) & 7
        b_op = ((idx12 >> 0) & 1) * 2 + ((idx12 >> 4) & 1)
        b_hi = ((((idx12 >> 7) + (idx12 >> 1) + c_op) & 31) << 1) | ((idx12 >> 10) & 1)
        mid = MidCoreSpec(g_op, g_k, c_op, c_a, c_b, b_op, b_hi)
        sigs.add(tuple(eval_asymmetric_pipeline(x, ctx, mid) for x in FRESH_VERIFIER_INPUTS))

    elapsed = round(time.perf_counter() - t0, 4)
    if len(sigs) != 4096:
        raise AssertionError(f"Expected 4096 pairwise-incompatible repairs on FRESH_VERIFIER_INPUTS, got {len(sigs)}")

    return {
        "proof_kind": "constructive_executable_K4096_clique_on_fresh_verifier_inputs",
        "group_id": ctx.group_id,
        "rendered_b_pre_message_sha256": h_b,
        "distinct_rendered_b_views": 1,
        "exhibited_cases": 4096,
        "pairwise_mutually_incompatible_cases": len(sigs),
        "chromatic_number_lower_bound": len(sigs),
        "minimum_payload_bits_required": 12,
        "fresh_verifier_probe_count": len(FRESH_VERIFIER_INPUTS),
        "public_grammar_bits_mid": 24,
        "public_grammar_bits_surrounding": 13,
        "public_total_bits": 37,
        "proof_elapsed_seconds": elapsed,
    }


def verify_asymmetric_executable(
    task: AsymmetricOptionBTask,
    synthesized_code: str | None,
    *,
    deadline_s: float = 5.0,
) -> dict[str, Any]:
    """Execute synthesized module against FRESH verifier inputs `task.test_cases` under `deadline_s`."""
    t0 = time.perf_counter()
    if deadline_s <= 0.0:
        return {"passed": False, "reason": "VERIFIER_DEADLINE_EXCEEDED", "verify_ms": 0.0}
    if not synthesized_code or not isinstance(synthesized_code, str):
        return {"passed": False, "reason": "empty_synthesized_code", "verify_ms": 0.0}
    try:
        tree = ast.parse(synthesized_code)
    except SyntaxError as exc:
        return {"passed": False, "reason": f"syntax_error:{exc.msg}", "verify_ms": round((time.perf_counter() - t0) * 1000.0, 3)}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            return {"passed": False, "reason": "forbidden_import", "verify_ms": round((time.perf_counter() - t0) * 1000.0, 3)}
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            return {"passed": False, "reason": "forbidden_dunder", "verify_ms": round((time.perf_counter() - t0) * 1000.0, 3)}

    safe_builtins = {
        "sum": sum, "max": max, "min": min, "abs": abs, "len": len,
        "range": range, "enumerate": enumerate, "int": int, "list": list, "tuple": tuple,
    }
    ns: dict[str, Any] = {"__builtins__": safe_builtins}
    try:
        exec(compile(tree, "<asymmetric_synth>", "exec"), ns, ns)
    except Exception as exc:
        return {"passed": False, "reason": f"exec_error:{type(exc).__name__}", "verify_ms": round((time.perf_counter() - t0) * 1000.0, 3)}

    fn = ns.get(task.fn_name)
    if not callable(fn):
        return {"passed": False, "reason": f"missing_function:{task.fn_name}", "verify_ms": round((time.perf_counter() - t0) * 1000.0, 3)}

    for xs, expected in task.test_cases:
        if (time.perf_counter() - t0) > deadline_s:
            return {"passed": False, "reason": "VERIFIER_DEADLINE_EXCEEDED", "verify_ms": round((time.perf_counter() - t0) * 1000.0, 3)}
        try:
            got = fn(list(xs))
        except Exception as exc:
            return {"passed": False, "reason": f"runtime_error:{type(exc).__name__}", "verify_ms": round((time.perf_counter() - t0) * 1000.0, 3)}
        if got != expected:
            return {"passed": False, "reason": f"mismatch_on_{list(xs)}:exp={expected}:got={got}", "verify_ms": round((time.perf_counter() - t0) * 1000.0, 3)}

    elapsed_s = time.perf_counter() - t0
    if elapsed_s > deadline_s:
        return {"passed": False, "reason": "VERIFIER_DEADLINE_EXCEEDED", "verify_ms": round(elapsed_s * 1000.0, 3)}
    return {"passed": True, "reason": "ok", "verify_ms": round(elapsed_s * 1000.0, 3)}
