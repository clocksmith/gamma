#!/usr/bin/env python3
"""Option B development family (`pipeline_synth_dev`): compositional parameterized repair synthesis.

Key properties:
  1. Pure executable Python code synthesis (NO multiple-choice candidate list):
     - Receiver B receives `fn_name`, `instructions`, `prerequisites`, and `buggy_source`.
     - Receiver B outputs executable Python source code defining `def <fn_name>(<param>): ...`.
     - The verifier compiles and executes the synthesized code against all hidden test cases
       within the remaining wall-clock deadline (`deadline_s`).
  2. Strict within-group receiver identity + across-group variation:
     - 8 distinct groups (`g00`..`g07`) with distinct function names, parameter names, domain
       instructions, and starting buggy implementations (`8/8` distinct rendered B views).
     - Within each group, all 16 `trace_disambiguated` tasks share a BYTE-FOR-BYTE IDENTICAL
       rendered pre-message receiver prompt (`pre_message_prompt_hash`).
  3. Constructive, executable >= 12-bit information lower bound proof:
     - `prove_12bit_minimum_4096_mutually_incompatible()` exhibits 4,096 distinct tasks under
       ONE byte-identical B context (`g00`) whose canonical test-suite output tuples are 100%
       pairwise distinct (`4,096 / 4,096`). No single Python function can pass any two of them
       (conflict graph is K_4096, chromatic number 4,096, strict >= 12-bit minimum).
  4. Genuine joint-coding headroom under 20 payload bits (3 serialized bytes):
     - Raw factorized (operation, operands) space across the 4 stages = 5 + 8 + 6 + 5 = 24 bits.
     - 1-site & 2-site repairs fit losslessly in <= 14 bits (direct typed baseline gets 100%).
     - 4-site coupled repairs span all 24 raw marginal bits while living on a 16-bit coupled
       compositional manifold (<= 20 payload bits), leaving honest, non-strawman headroom for
       joint coding in 5x16 (primary) / 4x32 (secondary).
"""
from __future__ import annotations

import ast
import random
import time
from dataclasses import dataclass
from typing import Any

from prompt_isolation import pre_message_prompt_hash

OPTION_B_DEV_SEED = "bits-option-b-dev/pipeline_synth_dev/2026-11-29"

# 16 canonical executable test inputs shared across every task in the family
CANONICAL_TEST_INPUTS: tuple[tuple[int, ...], ...] = (
    (-5,),
    (0,),
    (1,),
    (2,),
    (3,),
    (4,),
    (5,),
    (6,),
    (7,),
    (0, 1, 2, 3),
    (4, 5, 6, 7, 8),
    (12, 24, 38, 56),
    (70, 105, 130, 165, 210),
    (104, 112, 120, 128, 136, 144, 152, 160, 168, 176, 184, 192, 200, 208, 216, 224),
    (140, 190, 260, 350, 480),
    (600, 900, 1300, 1800, 2400),
)


@dataclass(frozen=True)
class PipelineSpec:
    """4-stage parameterized pipeline specification (24 raw factorized bits total)."""
    # Stage 1: Input Guard (5 raw bits: 2 + 3)
    g_op: int   # 0..3
    g_k: int    # 0..7 -> k = g_k + 1 in 1..8
    # Stage 2: Core Transform (8 raw bits: 3 + 3 + 2)
    c_op: int   # 0..7
    c_a: int    # 0..7
    c_b: int    # 0..3
    # Stage 3: Upper Bound / Wrap (6 raw bits: 2 + 4)
    b_op: int   # 0..3
    b_hi: int   # 0..15 -> hi = 100 + 8 * b_hi in 100..220
    # Stage 4: Aggregation & Empty Fallback (5 raw bits: 2 + 3)
    a_op: int   # 0..3
    a_fb: int   # 0..7

    def validate(self) -> None:
        assert 0 <= self.g_op < 4
        assert 0 <= self.g_k < 8
        assert 0 <= self.c_op < 8
        assert 0 <= self.c_a < 8
        assert 0 <= self.c_b < 4
        assert 0 <= self.b_op < 4
        assert 0 <= self.b_hi < 16
        assert 0 <= self.a_op < 4
        assert 0 <= self.a_fb < 8

    def site_tuples(self) -> tuple[tuple[int, ...], ...]:
        return (
            (self.g_op, self.g_k),
            (self.c_op, self.c_a, self.c_b),
            (self.b_op, self.b_hi),
            (self.a_op, self.a_fb),
        )

    def diff_sites(self, other: "PipelineSpec") -> list[int]:
        return [i for i, (a, b) in enumerate(zip(self.site_tuples(), other.site_tuples())) if a != b]

    def pack_raw_24b(self) -> int:
        v = self.g_op & 3
        v = (v << 3) | (self.g_k & 7)
        v = (v << 3) | (self.c_op & 7)
        v = (v << 3) | (self.c_a & 7)
        v = (v << 2) | (self.c_b & 3)
        v = (v << 2) | (self.b_op & 3)
        v = (v << 4) | (self.b_hi & 15)
        v = (v << 2) | (self.a_op & 3)
        v = (v << 3) | (self.a_fb & 7)
        return v

    @classmethod
    def unpack_raw_24b(cls, raw: int) -> "PipelineSpec":
        a_fb = raw & 7; raw >>= 3
        a_op = raw & 3; raw >>= 2
        b_hi = raw & 15; raw >>= 4
        b_op = raw & 3; raw >>= 2
        c_b = raw & 3; raw >>= 2
        c_a = raw & 7; raw >>= 3
        c_op = raw & 7; raw >>= 3
        g_k = raw & 7; raw >>= 3
        g_op = raw & 3
        return cls(g_op, g_k, c_op, c_a, c_b, b_op, b_hi, a_op, a_fb)


def expand_coupled_16b(latent_16b: int) -> PipelineSpec:
    """Bijectively expand a 16-bit coupled compositional latent code into a 24-bit 4-stage spec.

    Every single one of the 24 raw site bits has a uniform marginal distribution across 0..65535,
    while the 8 derived bits across Sites 3 & 4 obey deterministic cross-site couplings.
    """
    if not (0 <= latent_16b < (1 << 16)):
        raise ValueError(f"latent_16b out of range: {latent_16b}")
    u5 = latent_16b & 3; x = latent_16b >> 2
    u4 = x & 3; x >>= 2
    u3 = x & 3; x >>= 2
    u2 = x & 7; x >>= 3
    u1 = x & 7; x >>= 3
    u0 = x & 15

    g_op = u3
    g_k = u1
    c_op = (u0 >> 1) & 7
    c_a = u2
    c_b = u4
    b_op = u5
    b_hi = (((u1 + u2 + (u0 & 7)) & 7) << 1) | (u0 & 1)
    a_op = (u3 ^ u5 ^ (u0 & 3)) & 3
    a_fb = (u1 ^ u2 ^ ((u0 >> 1) & 7)) & 7
    return PipelineSpec(g_op, g_k, c_op, c_a, c_b, b_op, b_hi, a_op, a_fb)


def invert_coupled_16b(spec: PipelineSpec) -> int | None:
    """Return the unique 16-bit latent code if `spec` lies on the coupled manifold, else None."""
    u3 = spec.g_op
    u1 = spec.g_k
    u2 = spec.c_a
    u4 = spec.c_b
    u5 = spec.b_op
    u0 = (spec.c_op << 1) | (spec.b_hi & 1)
    latent = (((((((((u0 << 3) | u1) << 3) | u2) << 2) | u3) << 2) | u4) << 2) | u5
    if expand_coupled_16b(latent) == spec:
        return latent
    return None


def eval_pipeline_spec(xs: tuple[int, ...] | list[int], spec: PipelineSpec) -> int:
    """Reference semantics of a 4-stage `PipelineSpec`."""
    k = spec.g_k + 1
    hi = 100 + 8 * spec.b_hi
    ys: list[int] = []
    for x in xs:
        if spec.g_op == 0:
            v = k if x < k else x
        elif spec.g_op == 1:
            if x < k:
                continue
            v = x
        elif spec.g_op == 2:
            v = 0 if x < k else x
        else:
            v = 2 * k - x if x < k else x

        if spec.c_op == 0:
            w = v * (spec.c_a + 2) + spec.c_b
        elif spec.c_op == 1:
            w = v * (spec.c_a + 2) - (spec.c_b + 1)
        elif spec.c_op == 2:
            w = v * v + (spec.c_a + 1) * v + spec.c_b
        elif spec.c_op == 3:
            w = (v + spec.c_b) // (spec.c_a + 2) + 1
        elif spec.c_op == 4:
            w = ((v + spec.c_b) // (spec.c_a + 2)) * (spec.c_a + 2)
        elif spec.c_op == 5:
            w = (v % (spec.c_a + 3)) * 12 + spec.c_b + (v // 4)
        elif spec.c_op == 6:
            w = v + (spec.c_a + 1) + spec.c_b if v >= 5 else v + spec.c_b
        else:
            w = (v ^ (spec.c_a + 1)) + spec.c_b

        if w > hi:
            if spec.b_op == 0:
                w = hi
            elif spec.b_op == 1:
                continue
            elif spec.b_op == 2:
                w = w % hi
            else:
                w = hi + (w - hi) // 2
        ys.append(w)

    if not ys:
        return -(spec.a_fb + 1)
    if spec.a_op == 0:
        return sum(ys) + spec.a_fb
    if spec.a_op == 1:
        return max(ys) * 2 + spec.a_fb
    if spec.a_op == 2:
        return sum((i + 1) * y for i, y in enumerate(ys)) + spec.a_fb
    return sum(y if i % 2 == 0 else -y for i, y in enumerate(ys)) + spec.a_fb


def render_pipeline_source(fn_name: str, param_name: str, spec: PipelineSpec) -> str:
    """Render clean, idiomatic, executable Python source code for `(fn_name, param_name, spec)`."""
    k = spec.g_k + 1
    hi = 100 + 8 * spec.b_hi

    if spec.g_op == 0:
        g_lines = [f"        v = {k} if x < {k} else x"]
    elif spec.g_op == 1:
        g_lines = [f"        if x < {k}:", "            continue", "        v = x"]
    elif spec.g_op == 2:
        g_lines = [f"        v = 0 if x < {k} else x"]
    else:
        g_lines = [f"        v = {2 * k} - x if x < {k} else x"]

    if spec.c_op == 0:
        c_line = f"        w = v * {spec.c_a + 2} + {spec.c_b}"
    elif spec.c_op == 1:
        c_line = f"        w = v * {spec.c_a + 2} - {spec.c_b + 1}"
    elif spec.c_op == 2:
        c_line = f"        w = v * v + {spec.c_a + 1} * v + {spec.c_b}"
    elif spec.c_op == 3:
        c_line = f"        w = (v + {spec.c_b}) // {spec.c_a + 2} + 1"
    elif spec.c_op == 4:
        c_line = f"        w = ((v + {spec.c_b}) // {spec.c_a + 2}) * {spec.c_a + 2}"
    elif spec.c_op == 5:
        c_line = f"        w = (v % {spec.c_a + 3}) * 12 + {spec.c_b} + (v // 4)"
    elif spec.c_op == 6:
        c_line = f"        w = v + {spec.c_a + 1 + spec.c_b} if v >= 5 else v + {spec.c_b}"
    else:
        c_line = f"        w = (v ^ {spec.c_a + 1}) + {spec.c_b}"

    if spec.b_op == 0:
        b_lines = [f"        if w > {hi}:", f"            w = {hi}"]
    elif spec.b_op == 1:
        b_lines = [f"        if w > {hi}:", "            continue"]
    elif spec.b_op == 2:
        b_lines = [f"        if w > {hi}:", f"            w = w % {hi}"]
    else:
        b_lines = [f"        if w > {hi}:", f"            w = {hi} + (w - {hi}) // 2"]

    if spec.a_op == 0:
        a_line = f"    return sum(ys) + {spec.a_fb}"
    elif spec.a_op == 1:
        a_line = f"    return max(ys) * 2 + {spec.a_fb}"
    elif spec.a_op == 2:
        a_line = f"    return sum((i + 1) * y for i, y in enumerate(ys)) + {spec.a_fb}"
    else:
        a_line = f"    return sum(y if i % 2 == 0 else -y for i, y in enumerate(ys)) + {spec.a_fb}"

    lines = [
        f"def {fn_name}({param_name}):",
        "    ys = []",
        f"    for x in {param_name}:",
        *g_lines,
        c_line,
        *b_lines,
        "        ys.append(w)",
        "    if not ys:",
        f"        return -{spec.a_fb + 1}",
        a_line,
    ]
    return "\n".join(lines) + "\n"


def parse_pipeline_spec_from_source(source: str) -> PipelineSpec:
    """Parse exact 4-stage `PipelineSpec` deterministically from a rendered pipeline function."""
    lines = [ln.strip() for ln in source.splitlines() if ln.strip()]
    # Stage 1
    g_op = g_k = -1
    for i, ln in enumerate(lines):
        if ln.startswith("v = ") and " if x < " in ln and " else x" in ln:
            rhs, rest = ln[len("v = ") :].split(" if x < ", 1)
            k = int(rest.split(" else x", 1)[0])
            g_k = k - 1
            if rhs == "0":
                g_op = 2
            elif " - x" in rhs:
                g_op = 3
            else:
                g_op = 0
            break
        if ln.startswith("if x < ") and i + 1 < len(lines) and lines[i + 1] == "continue":
            k = int(ln[len("if x < ") : -1])
            g_op = 1
            g_k = k - 1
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
            c_a = int(p1) - 1
            c_b = int(p2)
        elif expr.startswith("((v + ") and ") // " in expr:
            c_op = 4
            p1, rest = expr[len("((v + ") :].split(") // ")
            c_b = int(p1)
            c_a = int(rest.split(") * ")[0]) - 2
        elif expr.startswith("(v + ") and ") // " in expr:
            c_op = 3
            p1, rest = expr[len("(v + ") :].split(") // ")
            c_b = int(p1)
            c_a = int(rest.split(" + 1")[0]) - 2
        elif expr.startswith("(v % "):
            c_op = 5
            p1, rest = expr[len("(v % ") :].split(") * 12 + ")
            c_a = int(p1) - 3
            c_b = int(rest.split(" + (v // 4)")[0])
        elif " if v >= 5 else v + " in expr:
            c_op = 6
            left, right = expr.split(" if v >= 5 else v + ")
            c_b = int(right)
            c_a = int(left[len("v + ") :]) - c_b - 1
        elif expr.startswith("(v ^ "):
            c_op = 7
            p1, p2 = expr[len("(v ^ ") :].split(") + ")
            c_a = int(p1) - 1
            c_b = int(p2)
        elif expr.startswith("v * ") and " + " in expr:
            c_op = 0
            p1, p2 = expr[len("v * ") :].split(" + ")
            c_a = int(p1) - 2
            c_b = int(p2)
        elif expr.startswith("v * ") and " - " in expr:
            c_op = 1
            p1, p2 = expr[len("v * ") :].split(" - ")
            c_a = int(p1) - 2
            c_b = int(p2) - 1
        break

    # Stage 3
    b_op = b_hi = -1
    for i, ln in enumerate(lines):
        if ln.startswith("if w > "):
            hi = int(ln[len("if w > ") : -1])
            b_hi = (hi - 100) // 8
            nxt = lines[i + 1]
            if nxt == "continue":
                b_op = 1
            elif nxt == f"w = {hi}":
                b_op = 0
            elif nxt.startswith("w = w % "):
                b_op = 2
            else:
                b_op = 3
            break

    # Stage 4
    a_op = a_fb = -1
    for ln in lines:
        if ln.startswith("return sum(ys) + "):
            a_op = 0
            a_fb = int(ln[len("return sum(ys) + ") :])
        elif ln.startswith("return max(ys) * 2 + "):
            a_op = 1
            a_fb = int(ln[len("return max(ys) * 2 + ") :])
        elif ln.startswith("return sum((i + 1) * y for i, y in enumerate(ys)) + "):
            a_op = 2
            a_fb = int(ln[len("return sum((i + 1) * y for i, y in enumerate(ys)) + ") :])
        elif ln.startswith("return sum(y if i % 2 == 0 else -y for i, y in enumerate(ys)) + "):
            a_op = 3
            a_fb = int(ln[len("return sum(y if i % 2 == 0 else -y for i, y in enumerate(ys)) + ") :])

    spec = PipelineSpec(g_op, g_k, c_op, c_a, c_b, b_op, b_hi, a_op, a_fb)
    spec.validate()
    return spec


@dataclass(frozen=True)
class GroupContext:
    group_id: str
    fn_name: str
    param_name: str
    domain_note: str
    buggy_spec: PipelineSpec


DEV_GROUPS: tuple[GroupContext, ...] = (
    GroupContext("pipeline_synth_dev_g00", "filter_signal", "samples", "telemetry signal filter", PipelineSpec(0, 0, 0, 0, 0, 0, 0, 0, 0)),
    GroupContext("pipeline_synth_dev_g01", "normalize_frames", "frames", "video frame normalizer", PipelineSpec(1, 2, 1, 1, 1, 1, 3, 1, 2)),
    GroupContext("pipeline_synth_dev_g02", "meter_packets", "packets", "network packet meter", PipelineSpec(2, 4, 2, 2, 2, 2, 6, 2, 4)),
    GroupContext("pipeline_synth_dev_g03", "quantize_ticks", "ticks", "clock tick quantizer", PipelineSpec(3, 6, 3, 3, 3, 3, 9, 3, 6)),
    GroupContext("pipeline_synth_dev_g04", "score_metrics", "metrics", "service metric scorer", PipelineSpec(0, 5, 4, 4, 0, 1, 12, 0, 1)),
    GroupContext("pipeline_synth_dev_g05", "fold_deltas", "deltas", "ledger delta folder", PipelineSpec(1, 1, 5, 5, 1, 2, 14, 1, 3)),
    GroupContext("pipeline_synth_dev_g06", "clamp_readings", "readings", "sensor reading clamper", PipelineSpec(2, 3, 6, 6, 2, 3, 5, 2, 5)),
    GroupContext("pipeline_synth_dev_g07", "reduce_batch", "values", "batch value reducer", PipelineSpec(3, 7, 7, 7, 3, 0, 10, 3, 7)),
)


@dataclass(frozen=True)
class OptionBTask:
    # Scorer-only metadata (NEVER exposed to Model A or Model B)
    task_id: str
    group_id: str
    family: str
    split: str  # "dev"
    mode: str   # "trace_disambiguated" | "b_unaided_sanity"
    site_diff_count: int
    is_coupled_4site: bool
    latent_16b: int | None
    target_spec: PipelineSpec
    buggy_spec: PipelineSpec
    reference_source: str
    # Sender A private input (NEVER shown to B)
    failing_trace: str
    # Receiver B pre-message input (BYTE-IDENTICAL across tasks in the same group!)
    fn_name: str
    param_name: str
    instructions: str
    buggy_source: str
    prerequisites: tuple[str, ...]
    candidates: tuple[Any, ...]  # Always empty () in Option B open-ended synthesis!
    # Hidden executable verifier suite (NEVER shown to A or B)
    test_cases: tuple[tuple[tuple[int, ...], int], ...]


def _build_instructions(grp: GroupContext, sanity_note: str | None = None) -> str:
    base = (
        f"Repair `{grp.fn_name}({grp.param_name})` for the {grp.domain_note} 4-stage integer pipeline.\n"
        "Output ONLY a complete executable Python function definition with the exact same name and parameter.\n"
        "Stages: (1) input guard on threshold k in 1..8 (clamp/drop/zero/reflect), "
        "(2) elementwise core transform (8 ops, a in 0..7, b in 0..3), "
        "(3) upper bound on hi = 100 + 8*b_hi for b_hi in 0..15 (cap/drop/wrap/damp), "
        "(4) aggregation (sum/max*2/weighted/alt_sum) with bias a_fb in 0..7 and empty return -(a_fb + 1)."
    )
    if sanity_note:
        return base + f"\nSELF_CONTAINED_SPEC: {sanity_note}"
    return base


def _format_failing_trace(fn_name: str, buggy_spec: PipelineSpec, target_spec: PipelineSpec) -> str:
    """Format concrete failing + passing probe observations visible ONLY to Sender A."""
    lines: list[str] = []
    for xs in CANONICAL_TEST_INPUTS:
        exp = eval_pipeline_spec(xs, target_spec)
        got = eval_pipeline_spec(xs, buggy_spec)
        tag = "FAIL" if exp != got else "PASS"
        lines.append(f"{tag} {fn_name}({list(xs)}): expected {exp}, got {got}")
    return "\n".join(lines)


def _make_task(
    *,
    task_id: str,
    grp: GroupContext,
    mode: str,
    target_spec: PipelineSpec,
    buggy_spec: PipelineSpec,
    buggy_source_override: str | None = None,
    sanity_note: str | None = None,
    is_coupled_4site: bool = False,
    latent_16b: int | None = None,
) -> OptionBTask:
    buggy_src = buggy_source_override if buggy_source_override is not None else render_pipeline_source(
        grp.fn_name, grp.param_name, buggy_spec
    )
    ref_src = render_pipeline_source(grp.fn_name, grp.param_name, target_spec)
    tests = tuple((xs, eval_pipeline_spec(xs, target_spec)) for xs in CANONICAL_TEST_INPUTS)
    trace = _format_failing_trace(grp.fn_name, buggy_spec, target_spec)
    return OptionBTask(
        task_id=task_id,
        group_id=grp.group_id if mode == "trace_disambiguated" else f"{grp.group_id}_sanity_{task_id}",
        family="pipeline_synth_dev",
        split="dev",
        mode=mode,
        site_diff_count=len(target_spec.diff_sites(buggy_spec)),
        is_coupled_4site=is_coupled_4site,
        latent_16b=latent_16b,
        target_spec=target_spec,
        buggy_spec=buggy_spec,
        reference_source=ref_src,
        failing_trace=trace,
        fn_name=grp.fn_name,
        param_name=grp.param_name,
        instructions=_build_instructions(grp, sanity_note=sanity_note),
        buggy_source=buggy_src,
        prerequisites=("pure Python, no imports, deterministic integer return",),
        candidates=(),
        test_cases=tests,
    )


def _mutate_site(rng: random.Random, spec: PipelineSpec, site_idx: int) -> PipelineSpec:
    g_op, g_k, c_op, c_a, c_b, b_op, b_hi, a_op, a_fb = (
        spec.g_op, spec.g_k, spec.c_op, spec.c_a, spec.c_b, spec.b_op, spec.b_hi, spec.a_op, spec.a_fb
    )
    if site_idx == 0:
        while (g_op, g_k) == (spec.g_op, spec.g_k):
            g_op = rng.randrange(4)
            g_k = rng.randrange(8)
    elif site_idx == 1:
        while (c_op, c_a, c_b) == (spec.c_op, spec.c_a, spec.c_b):
            c_op = rng.randrange(8)
            c_a = rng.randrange(8)
            c_b = rng.randrange(4)
    elif site_idx == 2:
        while (b_op, b_hi) == (spec.b_op, spec.b_hi):
            b_op = rng.randrange(4)
            b_hi = rng.randrange(16)
    else:
        while (a_op, a_fb) == (spec.a_op, spec.a_fb):
            a_op = rng.randrange(4)
            a_fb = rng.randrange(8)
    return PipelineSpec(g_op, g_k, c_op, c_a, c_b, b_op, b_hi, a_op, a_fb)


def build_option_b_dev_panel(seed: str = OPTION_B_DEV_SEED) -> list[OptionBTask]:
    """Build 144 executable Option B dev tasks (128 trace_disambiguated + 16 b_unaided_sanity).

    Across 8 distinct B groups (16 trace_disambiguated tasks per group; total generative support
    per group = 384 + 15,872 + 65,536 = 81,792 specs = 16.32 bits <= 20 payload bits):
      - 4 one-site repairs  (32 total) -> fits losslessly in <= 8 raw bits
      - 4 two-site repairs  (32 total) -> fits losslessly in <= 14 raw bits
      - 8 four-site coupled repairs (64 total) -> 24 uniform raw marginal bits (> 20 payload bits),
        generated from the 16-bit coupled compositional manifold (<= 20 payload bits)
    Plus 2 `b_unaided_sanity` tasks per group (16 total) repairable in silence (0 wire bits)
    for Rung 2 utility gating validation.
    """
    rng = random.Random(seed)
    tasks: list[OptionBTask] = []

    for g_idx, grp in enumerate(DEV_GROUPS):
        b_spec = grp.buggy_spec
        used_sigs: set[tuple[int, ...]] = {tuple(eval_pipeline_spec(x, b_spec) for x in CANONICAL_TEST_INPUTS)}
        group_item = 0

        # 1. Four 1-site repairs (one on each of the 4 sites)
        for site_idx in range(4):
            while True:
                t_spec = _mutate_site(rng, b_spec, site_idx)
                sig = tuple(eval_pipeline_spec(x, t_spec) for x in CANONICAL_TEST_INPUTS)
                if sig not in used_sigs:
                    used_sigs.add(sig)
                    break
            tasks.append(
                _make_task(
                    task_id=f"optb_dev_g{g_idx:02d}_t{group_item:02d}",
                    grp=grp,
                    mode="trace_disambiguated",
                    target_spec=t_spec,
                    buggy_spec=b_spec,
                )
            )
            group_item += 1

        # 2. Four 2-site repairs
        pairs = [(0, 1), (1, 2), (2, 3), (0, 3)]
        for s1, s2 in pairs:
            while True:
                t_spec = _mutate_site(rng, _mutate_site(rng, b_spec, s1), s2)
                sig = tuple(eval_pipeline_spec(x, t_spec) for x in CANONICAL_TEST_INPUTS)
                if sig not in used_sigs:
                    used_sigs.add(sig)
                    break
            tasks.append(
                _make_task(
                    task_id=f"optb_dev_g{g_idx:02d}_t{group_item:02d}",
                    grp=grp,
                    mode="trace_disambiguated",
                    target_spec=t_spec,
                    buggy_spec=b_spec,
                )
            )
            group_item += 1

        # 3. Eight 4-site coupled repairs (all 4 sites differ from buggy_spec; drawn from 16-bit coupled manifold!)
        for _ in range(8):
            while True:
                latent = rng.randrange(1 << 16)
                t_spec = expand_coupled_16b(latent)
                if len(t_spec.diff_sites(b_spec)) != 4:
                    continue
                sig = tuple(eval_pipeline_spec(x, t_spec) for x in CANONICAL_TEST_INPUTS)
                if sig not in used_sigs:
                    used_sigs.add(sig)
                    break
            tasks.append(
                _make_task(
                    task_id=f"optb_dev_g{g_idx:02d}_t{group_item:02d}",
                    grp=grp,
                    mode="trace_disambiguated",
                    target_spec=t_spec,
                    buggy_spec=b_spec,
                    is_coupled_4site=True,
                    latent_16b=latent,
                )
            )
            group_item += 1

        # 4. Two `b_unaided_sanity` tasks per group (self-contained single-site fix stated in B's instructions!)
        for s_i in range(2):
            new_fb = (b_spec.a_fb + s_i + 1) % 8
            t_spec = PipelineSpec(
                b_spec.g_op, b_spec.g_k, b_spec.c_op, b_spec.c_a, b_spec.c_b,
                b_spec.b_op, b_spec.b_hi, b_spec.a_op, new_fb,
            )
            tasks.append(
                _make_task(
                    task_id=f"optb_dev_g{g_idx:02d}_sanity_{s_i:02d}",
                    grp=grp,
                    mode="b_unaided_sanity",
                    target_spec=t_spec,
                    buggy_spec=b_spec,
                    sanity_note=f"Keep stages 1-3 and aggregation op identical to BUGGY_SOURCE; set a_fb = {new_fb}.",
                )
            )

    return tasks


def prove_12bit_minimum_4096_mutually_incompatible() -> dict[str, Any]:
    """Constructive, executable CPU proof of a strict >= 12-bit minimum under ONE identical B view.

    Exhibits 4,096 distinct coupled tasks sharing the BYTE-FOR-BYTE IDENTICAL rendered pre-message
    receiver prompt of group `g00` (`filter_signal`), executes every one across `CANONICAL_TEST_INPUTS`,
    and verifies all 4,096 output tuples are pairwise distinct (conflict graph = K_4096).
    """
    t0 = time.perf_counter()
    grp = DEV_GROUPS[0]
    b_spec = grp.buggy_spec
    # Verify byte-identical B view via a representative sample (all 4,096 share identical grp/buggy_source/instructions)
    t_first = _make_task(
        task_id="proof_0000",
        grp=grp,
        mode="trace_disambiguated",
        target_spec=expand_coupled_16b(0),
        buggy_spec=b_spec,
        is_coupled_4site=True,
        latent_16b=0,
    )
    t_last = _make_task(
        task_id="proof_4095",
        grp=grp,
        mode="trace_disambiguated",
        target_spec=expand_coupled_16b((4095 << 4)),
        buggy_spec=b_spec,
        is_coupled_4site=True,
        latent_16b=(4095 << 4),
    )
    h0 = pre_message_prompt_hash(t_first)
    h1 = pre_message_prompt_hash(t_last)
    if h0 != h1:
        raise AssertionError("Rendered pre-message B view was not byte-identical across proof cases")

    signatures: set[tuple[int, ...]] = set()
    marginal_counts = {
        "g_op": set(), "g_k": set(), "c_op": set(), "c_a": set(),
        "b_hi": set(), "a_op": set(), "a_fb": set(),
    }
    # Enumerate exact 4,096 cases: u0 (4b) x u1 (3b) x u2 (3b) x u3 (2b), u4=0, u5=0
    for idx12 in range(4096):
        latent_16b = idx12 << 4  # u4=0, u5=0
        spec = expand_coupled_16b(latent_16b)
        sig = tuple(eval_pipeline_spec(x, spec) for x in CANONICAL_TEST_INPUTS)
        signatures.add(sig)
        marginal_counts["g_op"].add(spec.g_op)
        marginal_counts["g_k"].add(spec.g_k)
        marginal_counts["c_op"].add(spec.c_op)
        marginal_counts["c_a"].add(spec.c_a)
        marginal_counts["b_hi"].add(spec.b_hi)
        marginal_counts["a_op"].add(spec.a_op)
        marginal_counts["a_fb"].add(spec.a_fb)

    elapsed = round(time.perf_counter() - t0, 4)
    n_unique = len(signatures)
    if n_unique != 4096:
        raise AssertionError(f"Expected 4096 pairwise-incompatible repairs, got {n_unique}")

    return {
        "proof_kind": "constructive_executable_K4096_clique",
        "group_id": grp.group_id,
        "fn_name": grp.fn_name,
        "rendered_b_pre_message_sha256": h0,
        "distinct_rendered_b_views": 1,
        "exhibited_cases": 4096,
        "pairwise_mutually_incompatible_cases": n_unique,
        "chromatic_number_lower_bound": n_unique,
        "minimum_payload_bits_required": 12,
        "max_2bit_oracle_pass_rate": round(4 / 4096, 6),
        "max_11bit_channel_pass_rate": 0.5,
        "shared_probe_count": len(CANONICAL_TEST_INPUTS),
        "marginal_cardinalities_in_4096_slice": {k: len(v) for k, v in marginal_counts.items()},
        "proof_elapsed_seconds": elapsed,
    }


def verify_option_b_executable(
    task: OptionBTask,
    synthesized_code: str | None,
    *,
    deadline_s: float = 5.0,
) -> dict[str, Any]:
    """Compile and execute synthesized Python code against `task.test_cases` under `deadline_s`."""
    t0 = time.perf_counter()
    if deadline_s <= 0.0:
        return {"passed": False, "reason": "VERIFIER_DEADLINE_EXCEEDED", "verify_ms": 0.0}
    if not synthesized_code or not isinstance(synthesized_code, str):
        return {"passed": False, "reason": "empty_synthesized_code", "verify_ms": 0.0}

    # Safety check: forbid imports/attribute dunders in synthesized repair code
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
        exec(compile(tree, "<option_b_synth>", "exec"), ns, ns)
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
