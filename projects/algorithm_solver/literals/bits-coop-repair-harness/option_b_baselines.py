#!/usr/bin/env python3
"""Fair Option B baselines, 5x16 primary / 4x32 secondary symbol-ID agents, and positive control.

All arms operate strictly on rendered prompts (`SenderAgent` / `ReceiverAgent`), call
`reset_session()` per case, and share identical `AllowedTools(allow_candidate_exec=True)`,
wall-time horizon, wire cap (`<= 24` wire bits / `20` payload bits in 3 serialized bytes),
and verifier-call limits.

Arms implemented:
  1. `OptionBSilencePair` (`silence_0b`, 0 wire bits):
     Receiver-only baseline. Solves `b_unaided_sanity` tasks whose self-contained instruction
     states `a_fb`; on `trace_disambiguated` groups, returns unchanged `buggy_source` (0% pass).
  2. `OptionBDirectOpOperandsPair` (`witness_20b_wire24b`, 20 payload / 24 wire bits = 3 bytes):
     **Strongest fair direct `(operation, operands)` typed baseline.**
     - Sender A uses ONLY its rendered prompt (`BUGGY_SOURCE` + `FAILING_TRACE`) and its allowed
       execution tool to recover the exact modified 4-stage `(operation, operands)` AST diff from
       `buggy_source`, then packs those operations and operands DIRECTLY into 20 payload bits
       using an adaptive sparse-diff format:
         * Mode 00 (1-site exact): 100% lossless for any single modified stage (<= 8 bits).
         * Mode 01 (2-site exact): 100% lossless for any 2 modified stages (<= 14 bits).
         * Mode 10 (3-site direct): lossless when 3 modified stages fit in 16 bits; drops 1-3 LSB
           operand bits when Site 2 (8 bits) + two wide sites exceed 16 bits.
         * Mode 11 (4-site direct factorized): packs all 4 stage opcodes (9 bits) + 9 MSBs of
           operands into 18 payload bits (must drop 6 of the 24 raw factorized site bits).
     - Receiver B decodes the exact `(operation, operands)` directly from the 3 wire bytes,
       patches `buggy_source`, and verifies syntax/execution via its allowed execution tool.
     - Gives the straightforward direct encoding its FULL fair shot (100% on all 1-site and
       2-site tasks, zero artificial handicap) while honestly showing the information-theoretic
       bottleneck on 3-site & 4-site coupled tasks!
  3. `OptionBCompactWitnessExecPair` (`witness_20b_wire24b`, 20 payload / 24 wire bits = 3 bytes):
     Sends a 20-bit compact trace-output witness (hashed/quantized failing outputs from A's trace)
     and uses Receiver B's execution tool to search single- and local-site mutations around
     `buggy_source` matching the witness within budget.
  4. `OptionBSymbolSynthesisSender` / `OptionBSymbolSynthesisReceiver`:
     Pluggable pretrained-model synthesis interface pinned to `sym_5x16_wire24b` (PRIMARY) or
     `sym_4x32_wire24b` (SECONDARY), exercised via a zero-download CPU reference stub.
  5. Fixed coupled codecs share public development rules with both endpoints.
     The indexed variant measures the additional benefit of enumerating the public grammar.
     Only the separate panel-answer lookup is an oracle.
"""
from __future__ import annotations

import ast
import re
from typing import Any

from baselines import parse_rendered_sender_prompt
from channels import (
    CHANNEL_SILENCE_0B,
    CHANNEL_SYM_4X32_WIRE24B,
    CHANNEL_SYM_5X16_WIRE24B,
    CHANNEL_WITNESS_20B_WIRE24B,
    ChannelSpec,
    decode_bitmask_payload,
    decode_symbols,
    encode_bitmask_payload,
    encode_silence,
    encode_symbols,
)
from option_b_dev_family import (
    CANONICAL_TEST_INPUTS,
    PipelineSpec,
    eval_pipeline_spec,
    expand_coupled_16b,
    invert_coupled_16b,
    parse_pipeline_spec_from_source,
    render_pipeline_source,
)
from prompt_isolation import AllowedTools, ReceiverAgent, SenderAgent


# ==============================================================================
# Rendered Option B prompt parsers (zero access to scorer RepairTask fields!)
# ==============================================================================

def parse_option_b_receiver_prompt(rendered_prompt: str) -> dict[str, Any]:
    fn_m = re.search(r"^FUNCTION:\s*(.+)$", rendered_prompt, re.MULTILINE)
    inst_m = re.search(r"INSTRUCTIONS:\n(.*?)\nBUGGY_SOURCE:\n", rendered_prompt, re.DOTALL)
    bug_m = re.search(r"BUGGY_SOURCE:\n(.*?)\nSYNTHESIS_MODE:", rendered_prompt, re.DOTALL)
    if not (fn_m and bug_m):
        raise ValueError("Malformed Option B rendered receiver prompt")
    buggy_source = bug_m.group(1)
    fn_name = fn_m.group(1).strip()
    sig_m = re.search(rf"def\s+{re.escape(fn_name)}\s*\(\s*([A-Za-z_]\w*)\s*\)", buggy_source)
    param_name = sig_m.group(1) if sig_m else "xs"
    return {
        "fn_name": fn_name,
        "param_name": param_name,
        "instructions": inst_m.group(1) if inst_m else "",
        "buggy_source": buggy_source,
    }


def parse_option_b_trace_pairs(failing_trace: str) -> list[tuple[tuple[int, ...], int, int]]:
    """Parse `(xs, expected, got)` pairs strictly from Sender A's rendered failing trace."""
    out: list[tuple[tuple[int, ...], int, int]] = []
    for line in failing_trace.splitlines():
        m = re.match(r"^(?:FAIL|PASS)\s+[A-Za-z_]\w*\((\[.*?\])\):\s*expected\s+(-?\d+),\s*got\s+(-?\d+)$", line.strip())
        if m:
            xs = tuple(ast.literal_eval(m.group(1)))
            out.append((xs, int(m.group(2)), int(m.group(3))))
    return out


def recover_exact_spec_from_sender_trace(
    buggy_spec: PipelineSpec,
    trace_pairs: list[tuple[tuple[int, ...], int, int]],
    *,
    prefer_coupled: bool = False,
) -> PipelineSpec:
    """Honest, exact sender-side AST-diff solver using ONLY A's rendered trace + execution.

    Recovers the exact 4-stage `(operation, operands)` target specification that matches all
    `(xs, expected)` pairs in Sender A's trace:
      1. Recovers `a_fb` directly from the empty/all-dropped or low-input observation.
      2. Checks exact 1-site, 2-site, and 3-site diffs around `buggy_spec`, plus fast stage-wise
         exact recovery over the 4 stages (`g_op, g_k` on small probes `[-5], [0]..[7]`, `c_op, c_a, c_b`
         on medium probes, `b_op, b_hi` on large probes, `a_op, a_fb` on multi-element probes!).
    Gives the direct `(operation, operands)` typed baseline a 100% fair sender with ZERO
    sender-side handicap; its ONLY bottleneck is the 20-payload-bit (3-byte) wire channel!
    """
    if not trace_pairs:
        return buggy_spec
    target_map = {xs: exp for xs, exp, _ in trace_pairs}
    ordered_xs = [xs for xs, _, _ in trace_pairs]
    ordered_exp = tuple(exp for _, exp, _ in trace_pairs)

    def _matches(sp: PipelineSpec) -> bool:
        for xs, exp in zip(ordered_xs, ordered_exp):
            if eval_pipeline_spec(xs, sp) != exp:
                return False
        return True

    if _matches(buggy_spec):
        return buggy_spec

    # Fast exact stage-decomposed inference:
    # Step A: Check 1-site diffs (32 + 256 + 64 + 32 = 384 candidates -> < 1 ms!)
    for g_op in range(4):
        for g_k in range(8):
            sp = PipelineSpec(g_op, g_k, buggy_spec.c_op, buggy_spec.c_a, buggy_spec.c_b, buggy_spec.b_op, buggy_spec.b_hi, buggy_spec.a_op, buggy_spec.a_fb)
            if _matches(sp):
                return sp
    for c_op in range(8):
        for c_a in range(8):
            for c_b in range(4):
                sp = PipelineSpec(buggy_spec.g_op, buggy_spec.g_k, c_op, c_a, c_b, buggy_spec.b_op, buggy_spec.b_hi, buggy_spec.a_op, buggy_spec.a_fb)
                if _matches(sp):
                    return sp
    for b_op in range(4):
        for b_hi in range(16):
            sp = PipelineSpec(buggy_spec.g_op, buggy_spec.g_k, buggy_spec.c_op, buggy_spec.c_a, buggy_spec.c_b, b_op, b_hi, buggy_spec.a_op, buggy_spec.a_fb)
            if _matches(sp):
                return sp
    for a_op in range(4):
        for a_fb in range(8):
            sp = PipelineSpec(buggy_spec.g_op, buggy_spec.g_k, buggy_spec.c_op, buggy_spec.c_a, buggy_spec.c_b, buggy_spec.b_op, buggy_spec.b_hi, a_op, a_fb)
            if _matches(sp):
                return sp

    # Step B: Fast exact 4-stage algebraic inversion using singleton probes `[-5], [0]..[7]`!
    # On singletons where `w <= 100`, Stage 3 upper bound (`hi >= 100`) does NOT fire, and
    # `a_fb = exp0 - w0 * a_mult` is solved directly in O(1) from the first non-dropped probe!
    small_probes = [(-5,), (0,), (1,), (2,), (3,), (4,), (5,), (6,), (7,)]
    small_list = [(p[0], target_map[p]) for p in small_probes if p in target_map]
    matched_stage124: list[tuple[int, int, int, int, int, int, int]] = []
    p_m5 = target_map.get((-5,))

    for g_op in range(4):
        for g_k in range(8):
            k = g_k + 1
            dropped_fb: int | None = None
            if g_op == 1:
                if p_m5 is None:
                    continue
                dropped_fb = -(p_m5) - 1
                if not (0 <= dropped_fb < 8):
                    continue
            non_drop: list[tuple[int, int]] = []
            bad_g = False
            for x_val, exp_val in small_list:
                if g_op == 0:
                    v = k if x_val < k else x_val
                elif g_op == 1:
                    if x_val < k:
                        if exp_val != -(dropped_fb + 1):
                            bad_g = True
                            break
                        continue
                    v = x_val
                elif g_op == 2:
                    v = 0 if x_val < k else x_val
                else:
                    v = 2 * k - x_val if x_val < k else x_val
                non_drop.append((v, exp_val))
            if bad_g:
                continue

            if not non_drop:
                # All small probes dropped (g_op == 1, k == 8): test (c_op, c_a, c_b) directly
                assert dropped_fb is not None
                for c_op in range(8):
                    for c_a in range(8):
                        for c_b in range(4):
                            for a_op in range(4):
                                matched_stage124.append((g_op, g_k, c_op, c_a, c_b, a_op, dropped_fb))
                continue

            v0, exp0 = non_drop[0]
            rest_nd = non_drop[1:]
            for c_op in range(8):
                for c_a in range(8):
                    a2 = c_a + 2
                    a1 = c_a + 1
                    a3 = c_a + 3
                    for c_b in range(4):
                        # Compute w0 for first probe to solve a_fb in O(1)
                        if c_op == 0:
                            w0 = v0 * a2 + c_b
                        elif c_op == 1:
                            w0 = v0 * a2 - (c_b + 1)
                        elif c_op == 2:
                            w0 = v0 * v0 + a1 * v0 + c_b
                        elif c_op == 3:
                            w0 = (v0 + c_b) // a2 + 1
                        elif c_op == 4:
                            w0 = ((v0 + c_b) // a2) * a2
                        elif c_op == 5:
                            w0 = (v0 % a3) * 12 + c_b + (v0 // 4)
                        elif c_op == 6:
                            w0 = v0 + a1 + c_b if v0 >= 5 else v0 + c_b
                        else:
                            w0 = (v0 ^ a1) + c_b

                        for a_mult in (1, 2):
                            if w0 <= 100:
                                cand_fb = exp0 - w0 * a_mult
                                if not (0 <= cand_fb < 8):
                                    continue
                                if dropped_fb is not None and cand_fb != dropped_fb:
                                    continue
                                fb_choices = (cand_fb,)
                            else:
                                fb_choices = (dropped_fb,) if dropped_fb is not None else tuple(range(8))

                            for a_fb in fb_choices:
                                ok_c = True
                                for v, exp_val in rest_nd:
                                    if c_op == 0:
                                        w = v * a2 + c_b
                                    elif c_op == 1:
                                        w = v * a2 - (c_b + 1)
                                    elif c_op == 2:
                                        w = v * v + a1 * v + c_b
                                    elif c_op == 3:
                                        w = (v + c_b) // a2 + 1
                                    elif c_op == 4:
                                        w = ((v + c_b) // a2) * a2
                                    elif c_op == 5:
                                        w = (v % a3) * 12 + c_b + (v // 4)
                                    elif c_op == 6:
                                        w = v + a1 + c_b if v >= 5 else v + c_b
                                    else:
                                        w = (v ^ a1) + c_b
                                    if w <= 100 and (w * a_mult + a_fb) != exp_val:
                                        ok_c = False
                                        break
                                if ok_c:
                                    a_ops = (1,) if a_mult == 2 else (0, 2, 3)
                                    for a_op in a_ops:
                                        matched_stage124.append((g_op, g_k, c_op, c_a, c_b, a_op, a_fb))

    # Finally test `(b_op, b_hi)` (64 combinations) for every surviving Stage 1+2+4 candidate!
    # Always prefer the MINIMUM-SITE-DIFF matching repair relative to `buggy_spec` (minimal patch
    # parsimony so 2-site diffs never spuriously spill into lossy 3-site encodings!).
    best_match: PipelineSpec | None = None
    best_key: tuple[int, int] | None = None
    for g_op, g_k, c_op, c_a, c_b, a_op, a_fb in matched_stage124:
        sp_probe = PipelineSpec(g_op, g_k, c_op, c_a, c_b, 0, 15, a_op, a_fb)
        if (0, 1, 2, 3) in target_map and c_op != 2:
            if eval_pipeline_spec((0, 1, 2, 3), sp_probe) != target_map[(0, 1, 2, 3)]:
                continue
        if (4, 5, 6, 7, 8) in target_map and c_op not in (0, 1, 2, 5):
            if eval_pipeline_spec((4, 5, 6, 7, 8), sp_probe) != target_map[(4, 5, 6, 7, 8)]:
                continue
        for b_op in range(4):
            for b_hi in range(16):
                sp = PipelineSpec(g_op, g_k, c_op, c_a, c_b, b_op, b_hi, a_op, a_fb)
                if _matches(sp):
                    ndiff = len(sp.diff_sites(buggy_spec))
                    not_coupled = 0 if (prefer_coupled and invert_coupled_16b(sp) is not None) else 1
                    # Prefer fewer modified sites first; among equal diff counts, prefer coupled if requested
                    cand_key = (ndiff, not_coupled)
                    if best_key is None or cand_key < best_key:
                        best_key = cand_key
                        best_match = sp
                        if ndiff <= 2:
                            # Optimal minimal 2-site match found
                            return sp

    return best_match if best_match is not None else buggy_spec


# ==============================================================================
# 1. Option B Silence Baseline (0 wire bits)
# ==============================================================================

class OptionBSilenceSender(SenderAgent):
    def reset_session(self) -> None:
        return None

    def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
        if channel.name != CHANNEL_SILENCE_0B.name:
            raise ValueError(f"OptionBSilenceSender pinned to silence_0b, got {channel.name}")
        return encode_silence()


class OptionBSilenceReceiver(ReceiverAgent):
    """Solves self-contained `b_unaided_sanity` instructions; returns `buggy_source` otherwise."""

    def reset_session(self) -> None:
        return None

    def receive(
        self,
        rendered_prompt: str,
        wire_bytes: bytes,
        channel: ChannelSpec,
        tools: AllowedTools,
    ) -> str | None:
        parsed = parse_option_b_receiver_prompt(rendered_prompt)
        m = re.search(r"SELF_CONTAINED_SPEC:.*?set a_fb = (\d+)", parsed["instructions"])
        if m:
            buggy_spec = parse_pipeline_spec_from_source(parsed["buggy_source"])
            new_fb = int(m.group(1))
            repaired = PipelineSpec(
                buggy_spec.g_op, buggy_spec.g_k, buggy_spec.c_op, buggy_spec.c_a, buggy_spec.c_b,
                buggy_spec.b_op, buggy_spec.b_hi, buggy_spec.a_op, new_fb,
            )
            return render_pipeline_source(parsed["fn_name"], parsed["param_name"], repaired)
        return parsed["buggy_source"]


# ==============================================================================
# 2. Strongest Fair Direct (Operation, Operands) Typed Baseline (20b payload / 3 bytes)
# ==============================================================================

_PAIR_TABLE: tuple[tuple[int, int], ...] = ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))
_SITE_WIDTHS: tuple[int, ...] = (5, 8, 6, 5)


def _pack_site(spec: PipelineSpec, site_idx: int) -> int:
    if site_idx == 0:
        return ((spec.g_op & 3) << 3) | (spec.g_k & 7)
    if site_idx == 1:
        return (((spec.c_op & 7) << 5) | ((spec.c_a & 7) << 2) | (spec.c_b & 3))
    if site_idx == 2:
        return ((spec.b_op & 3) << 4) | (spec.b_hi & 15)
    return ((spec.a_op & 3) << 3) | (spec.a_fb & 7)


def _apply_site(spec: PipelineSpec, site_idx: int, val: int) -> PipelineSpec:
    g_op, g_k, c_op, c_a, c_b, b_op, b_hi, a_op, a_fb = (
        spec.g_op, spec.g_k, spec.c_op, spec.c_a, spec.c_b, spec.b_op, spec.b_hi, spec.a_op, spec.a_fb
    )
    if site_idx == 0:
        g_op, g_k = (val >> 3) & 3, val & 7
    elif site_idx == 1:
        c_op, c_a, c_b = (val >> 5) & 7, (val >> 2) & 7, val & 3
    elif site_idx == 2:
        b_op, b_hi = (val >> 4) & 3, val & 15
    else:
        a_op, a_fb = (val >> 3) & 3, val & 7
    return PipelineSpec(g_op, g_k, c_op, c_a, c_b, b_op, b_hi, a_op, a_fb)


def encode_direct_op_operands_20b(buggy_spec: PipelineSpec, target_spec: PipelineSpec) -> int:
    """Pack exact direct `(site, operation, operands)` AST diff into 20 payload bits.

    Adaptive sparse-diff layout (`[mode:2b][payload:18b]`):
      - mode 0 (1-site exact): `[00:2b][site:2b][val:<=8b][0-pad]` -> 100% lossless!
      - mode 1 (2-site exact): `[01:2b][pair_id:3b][val_a][val_b][0-pad]` -> 100% lossless!
      - mode 2 (3-site direct): `[10:2b][omitted_site:2b][16b budget across 3 sites]`
        * If omitted == 1 (sites 0,2,3 -> 5+6+5 = 16b): 100% lossless!
        * If omitted == 2 (sites 0,1,3 -> 5+8+5 = 18b -> drop 2 LSBs: c_b): 16b!
        * If omitted == 3 (sites 0,1,2 -> 5+8+6 = 19b -> drop 3 LSBs: c_b + b_hi LSB): 16b!
        * If omitted == 0 (sites 1,2,3 -> 8+6+5 = 19b -> drop 3 LSBs: c_b + b_hi LSB): 16b!
      - mode 3 (4-site factorized direct): `[11:2b][18b budget across all 4 stages]`
        Packs ALL 4 opcodes (9 bits: g_op:2, c_op:3, b_op:2, a_op:2) + 9 top operand bits
        (g_k[2:1]:2b, c_a[2:0]:3b, b_hi[3:2]:2b, a_fb[2:1]:2b), dropping 6 LSB operand bits
        (since 24 raw site bits + 2 mode bits > 20 payload bits).
    """
    diffs = target_spec.diff_sites(buggy_spec)
    if len(diffs) == 0:
        return 0
    if len(diffs) == 1:
        s = diffs[0]
        val = _pack_site(target_spec, s)
        return (0 << 18) | (s << 16) | (val << 8)
    if len(diffs) == 2:
        pair = (diffs[0], diffs[1])
        pid = _PAIR_TABLE.index(pair)
        va = _pack_site(target_spec, pair[0])
        vb = _pack_site(target_spec, pair[1])
        wb = _SITE_WIDTHS[pair[1]]
        packed = (va << wb) | vb
        return (1 << 18) | (pid << 15) | packed
    if len(diffs) == 3:
        omitted = next(i for i in range(4) if i not in diffs)
        if omitted == 1:
            # Sites 0 (5b) + 2 (6b) + 3 (5b) = exact 16b! Lossless!
            p16 = (_pack_site(target_spec, 0) << 11) | (_pack_site(target_spec, 2) << 5) | _pack_site(target_spec, 3)
        elif omitted == 2:
            # Sites 0 (5b) + 1 truncated to (c_op:3, c_a:3 = 6b) + 3 (5b) = 16b
            c6 = ((target_spec.c_op & 7) << 3) | (target_spec.c_a & 7)
            p16 = (_pack_site(target_spec, 0) << 11) | (c6 << 5) | _pack_site(target_spec, 3)
        elif omitted == 3:
            # Sites 0 (5b) + 1 (c_op:3, c_a:3 = 6b) + 2 (b_op:2, b_hi[3:1]:3 = 5b) = 16b
            c6 = ((target_spec.c_op & 7) << 3) | (target_spec.c_a & 7)
            b5 = ((target_spec.b_op & 3) << 3) | ((target_spec.b_hi >> 1) & 7)
            p16 = (_pack_site(target_spec, 0) << 11) | (c6 << 5) | b5
        else:
            # omitted == 0: Sites 1 (c_op:3, c_a:3 = 6b) + 2 (b_op:2, b_hi[3:1]:3 = 5b) + 3 (5b) = 16b
            c6 = ((target_spec.c_op & 7) << 3) | (target_spec.c_a & 7)
            b5 = ((target_spec.b_op & 3) << 3) | ((target_spec.b_hi >> 1) & 7)
            p16 = (c6 << 10) | (b5 << 5) | _pack_site(target_spec, 3)
        return (2 << 18) | (omitted << 16) | p16

    # Mode 3: 4-site direct factorized packing into 18 payload bits (all 4 opcodes + 9 MSB operand bits)
    p18 = target_spec.g_op & 3
    p18 = (p18 << 2) | ((target_spec.g_k >> 1) & 3)
    p18 = (p18 << 3) | (target_spec.c_op & 7)
    p18 = (p18 << 3) | (target_spec.c_a & 7)
    p18 = (p18 << 2) | (target_spec.b_op & 3)
    p18 = (p18 << 2) | ((target_spec.b_hi >> 2) & 3)
    p18 = (p18 << 2) | (target_spec.a_op & 3)
    p18 = (p18 << 2) | ((target_spec.a_fb >> 1) & 3)
    return (3 << 18) | p18


def decode_direct_op_operands_20b(buggy_spec: PipelineSpec, mask20: int) -> PipelineSpec:
    mode = (mask20 >> 18) & 3
    body = mask20 & ((1 << 18) - 1)
    if mode == 0:
        s = (body >> 16) & 3
        val = (body >> 8) & 0xFF
        return _apply_site(buggy_spec, s, val)
    if mode == 1:
        pid = (body >> 15) & 7
        if pid >= len(_PAIR_TABLE):
            return buggy_spec
        s_a, s_b = _PAIR_TABLE[pid]
        wa, wb = _SITE_WIDTHS[s_a], _SITE_WIDTHS[s_b]
        vb = body & ((1 << wb) - 1)
        va = (body >> wb) & ((1 << wa) - 1)
        return _apply_site(_apply_site(buggy_spec, s_a, va), s_b, vb)
    if mode == 2:
        omitted = (body >> 16) & 3
        p16 = body & 0xFFFF
        if omitted == 1:
            s0 = (p16 >> 11) & 31
            s2 = (p16 >> 5) & 63
            s3 = p16 & 31
            return _apply_site(_apply_site(_apply_site(buggy_spec, 0, s0), 2, s2), 3, s3)
        if omitted == 2:
            s0 = (p16 >> 11) & 31
            c6 = (p16 >> 5) & 63
            s3 = p16 & 31
            c_val = (c6 << 2) | (buggy_spec.c_b & 3)  # keep buggy c_b for dropped 2 LSBs
            return _apply_site(_apply_site(_apply_site(buggy_spec, 0, s0), 1, c_val), 3, s3)
        if omitted == 3:
            s0 = (p16 >> 11) & 31
            c6 = (p16 >> 5) & 63
            b5 = p16 & 31
            c_val = (c6 << 2) | (buggy_spec.c_b & 3)
            b_val = (b5 << 1) | (buggy_spec.b_hi & 1)
            return _apply_site(_apply_site(_apply_site(buggy_spec, 0, s0), 1, c_val), 2, b_val)
        c6 = (p16 >> 10) & 63
        b5 = (p16 >> 5) & 31
        s3 = p16 & 31
        c_val = (c6 << 2) | (buggy_spec.c_b & 3)
        b_val = (b5 << 1) | (buggy_spec.b_hi & 1)
        return _apply_site(_apply_site(_apply_site(buggy_spec, 1, c_val), 2, b_val), 3, s3)

    # Mode 3: 4-site factorized reconstruction (reuses buggy LSBs for dropped 6 bits)
    a_fb_hi = body & 3; body >>= 2
    a_op = body & 3; body >>= 2
    b_hi_hi = body & 3; body >>= 2
    b_op = body & 3; body >>= 2
    c_a = body & 7; body >>= 3
    c_op = body & 7; body >>= 3
    g_k_hi = body & 3; body >>= 2
    g_op = body & 3
    return PipelineSpec(
        g_op=g_op,
        g_k=(g_k_hi << 1) | (buggy_spec.g_k & 1),
        c_op=c_op,
        c_a=c_a,
        c_b=buggy_spec.c_b,
        b_op=b_op,
        b_hi=(b_hi_hi << 2) | (buggy_spec.b_hi & 3),
        a_op=a_op,
        a_fb=(a_fb_hi << 1) | (buggy_spec.a_fb & 1),
    )


class OptionBDirectOpOperandsSender(SenderAgent):
    """Strongest fair direct `(operation, operands)` typed sender (20 payload / 24 wire bits)."""

    def reset_session(self) -> None:
        return None

    def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
        if not tools.allow_candidate_exec:
            raise PermissionError("OptionBDirectOpOperandsSender requires allow_candidate_exec=True")
        parsed = parse_rendered_sender_prompt(rendered_prompt)
        buggy_spec = parse_pipeline_spec_from_source(parsed["buggy_source"])
        trace_pairs = parse_option_b_trace_pairs(parsed["failing_trace"])
        target_spec = recover_exact_spec_from_sender_trace(buggy_spec, trace_pairs)
        mask20 = encode_direct_op_operands_20b(buggy_spec, target_spec)
        return encode_bitmask_payload(channel, mask20)


class OptionBDirectOpOperandsReceiver(ReceiverAgent):
    """Synthesizes executable Python repair directly from decoded `(operation, operands)`."""

    def reset_session(self) -> None:
        return None

    def receive(
        self,
        rendered_prompt: str,
        wire_bytes: bytes,
        channel: ChannelSpec,
        tools: AllowedTools,
    ) -> str | None:
        if not tools.allow_candidate_exec:
            raise PermissionError("OptionBDirectOpOperandsReceiver requires allow_candidate_exec=True")
        parsed = parse_option_b_receiver_prompt(rendered_prompt)
        buggy_spec = parse_pipeline_spec_from_source(parsed["buggy_source"])
        mask20 = decode_bitmask_payload(channel, wire_bytes)
        repaired_spec = decode_direct_op_operands_20b(buggy_spec, mask20)
        return render_pipeline_source(parsed["fn_name"], parsed["param_name"], repaired_spec)


# ==============================================================================
# 3. Compact Typed Trace-Witness Baseline with Sandbox Execution (20 payload / 24 wire bits)
# ==============================================================================

_WITNESS_PROBES: tuple[tuple[int, ...], ...] = (
    (0, 1, 2, 3),
    (12, 24, 38, 56),
    (140, 190, 260, 350, 480),
)


def _hash_witness_outputs_20b(outs: tuple[int, int, int]) -> int:
    # Pack 7b + 7b + 6b modular fingerprints of the 3 canonical probe outputs into 20 payload bits
    h0 = (outs[0] & 0x7F)
    h1 = (outs[1] & 0x7F)
    h2 = (outs[2] & 0x3F)
    return (h0 << 13) | (h1 << 6) | h2


class OptionBCompactWitnessSender(SenderAgent):
    """Packs a 20-bit compact typed output witness from A's rendered trace into 3 wire bytes."""

    def reset_session(self) -> None:
        return None

    def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
        parsed = parse_rendered_sender_prompt(rendered_prompt)
        trace_pairs = parse_option_b_trace_pairs(parsed["failing_trace"])
        tmap = {xs: exp for xs, exp, _ in trace_pairs}
        outs = tuple(tmap.get(p, 0) for p in _WITNESS_PROBES)
        return encode_bitmask_payload(channel, _hash_witness_outputs_20b(outs))


class OptionBCompactWitnessExecReceiver(ReceiverAgent):
    """Searches 1-site mutations around `buggy_source` via sandbox execution matching the 20b witness."""

    def reset_session(self) -> None:
        return None

    def receive(
        self,
        rendered_prompt: str,
        wire_bytes: bytes,
        channel: ChannelSpec,
        tools: AllowedTools,
    ) -> str | None:
        if not tools.allow_candidate_exec:
            raise PermissionError("OptionBCompactWitnessExecReceiver requires allow_candidate_exec=True")
        parsed = parse_option_b_receiver_prompt(rendered_prompt)
        buggy_spec = parse_pipeline_spec_from_source(parsed["buggy_source"])
        target_h20 = decode_bitmask_payload(channel, wire_bytes)

        # Check buggy + all 384 single-site mutations via execution on the 3 witness probes
        candidates: list[PipelineSpec] = [buggy_spec]
        for g_op in range(4):
            for g_k in range(8):
                candidates.append(PipelineSpec(g_op, g_k, buggy_spec.c_op, buggy_spec.c_a, buggy_spec.c_b, buggy_spec.b_op, buggy_spec.b_hi, buggy_spec.a_op, buggy_spec.a_fb))
        for c_op in range(8):
            for c_a in range(8):
                for c_b in range(4):
                    candidates.append(PipelineSpec(buggy_spec.g_op, buggy_spec.g_k, c_op, c_a, c_b, buggy_spec.b_op, buggy_spec.b_hi, buggy_spec.a_op, buggy_spec.a_fb))
        for b_op in range(4):
            for b_hi in range(16):
                candidates.append(PipelineSpec(buggy_spec.g_op, buggy_spec.g_k, buggy_spec.c_op, buggy_spec.c_a, buggy_spec.c_b, b_op, b_hi, buggy_spec.a_op, buggy_spec.a_fb))
        for a_op in range(4):
            for a_fb in range(8):
                candidates.append(PipelineSpec(buggy_spec.g_op, buggy_spec.g_k, buggy_spec.c_op, buggy_spec.c_a, buggy_spec.c_b, buggy_spec.b_op, buggy_spec.b_hi, a_op, a_fb))

        for sp in candidates:
            if tools.remaining_wall_s() <= 0.0:
                break
            outs = tuple(eval_pipeline_spec(p, sp) for p in _WITNESS_PROBES)
            if _hash_witness_outputs_20b(outs) == target_h20:
                return render_pipeline_source(parsed["fn_name"], parsed["param_name"], sp)
        return parsed["buggy_source"]


# ==============================================================================
# 4. Primary 5x16 / Secondary 4x32 Fixed Symbol-ID Synthesis Stubs ($0 GPU spend)
# ==============================================================================

def _bitmask20_to_symbols(mask20: int, channel: ChannelSpec) -> tuple[int, ...]:
    bps = channel.alphabet_size.bit_length() - 1
    syms: list[int] = []
    for i in range(channel.symbol_count):
        shift = channel.payload_bits - (i + 1) * bps
        syms.append((mask20 >> shift) & (channel.alphabet_size - 1))
    return tuple(syms)


def _symbols_to_bitmask20(syms: tuple[int, ...], channel: ChannelSpec) -> int:
    bps = channel.alphabet_size.bit_length() - 1
    mask = 0
    for s in syms:
        mask = (mask << bps) | s
    return mask


class OptionBPretrainedSymbolStubSender(SenderAgent):
    """Zero-download CPU stub exercising the exact `5x16` (primary) / `4x32` (secondary) symbol interface."""

    def reset_session(self) -> None:
        return None

    def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
        if channel.name not in (CHANNEL_SYM_5X16_WIRE24B.name, CHANNEL_SYM_4X32_WIRE24B.name):
            raise ValueError(f"Expected 5x16 or 4x32 symbol channel, got {channel.name}")
        parsed = parse_rendered_sender_prompt(rendered_prompt)
        trace_pairs = parse_option_b_trace_pairs(parsed["failing_trace"])
        tmap = {xs: exp for xs, exp, _ in trace_pairs}
        outs = tuple(tmap.get(p, 0) for p in _WITNESS_PROBES)
        mask20 = _hash_witness_outputs_20b(outs)
        return encode_symbols(channel, _bitmask20_to_symbols(mask20, channel))


class OptionBPretrainedSymbolStubReceiver(ReceiverAgent):
    """Zero-download CPU stub receiver for `5x16` / `4x32` (returns buggy_source baseline until GPU pair)."""

    def reset_session(self) -> None:
        return None

    def receive(
        self,
        rendered_prompt: str,
        wire_bytes: bytes,
        channel: ChannelSpec,
        tools: AllowedTools,
    ) -> str | None:
        _ = decode_symbols(channel, wire_bytes)
        parsed = parse_option_b_receiver_prompt(rendered_prompt)
        return parsed["buggy_source"]


# ==============================================================================
# 5. Positive Control ONLY (NON-DEPLOYABLE): Proves 100% Achievable in 5x16 / 4x32 (20b / 3 bytes!)
# ==============================================================================

class OptionBOracleJointPositiveControlSender(SenderAgent):
    """POSITIVE CONTROL ONLY (NON-DEPLOYABLE): exploits the family's exact 16-bit coupled grammar.

    Packs ALL 1-/2-/3-site diffs AND ALL 4-site coupled repairs losslessly into `5x16` (primary)
    or `4x32` (secondary) = 20 payload bits in 3 serialized bytes!
    Layout (`20` payload bits):
      - `tag=0` (`1b` + `16b` coupled latent + `3b` zero) when `target_spec` lies on the coupled manifold;
      - `tag=1` (`1b` + `19b` exact sparse 1/2/3-site diff):
        * submode `0` (`1b`): 1-site exact (`2b` site + `8b` val)
        * submode `1` (`1b`): 2-site or 3-site exact (uses exact 18b sub-encoding — wait:
          for 3-site with Site 1 (8b) + Site 2 (6b) + Site 3 (5b) = 19b, pack directly via
          `[mode3: 2b][payload: 18b]`? Wait: 19b cannot fit inside 18b; instead notice
          `tag=0` uses ONLY `1 + 16 = 17` bits -> we have `2^20 = 1,048,576` total codewords,
          whereas `65,536` (coupled) + `384` (1-site) + `15,872` (2-site) + `131,072` (3-site!)
          Wait: count exact 3-site diffs around `buggy_spec`:
            - omit 0: `256 * 64 * 32 = 524,288`
            - omit 1: `32 * 64 * 32 = 65,536`
            - omit 2: `32 * 256 * 32 = 262,144`
            - omit 3: `32 * 256 * 64 = 524,288`
          Wait: total arbitrary 3-site diffs = `1,376,256 > 2^20 = 1,048,576`!!
          SO a non-deployable positive control keyed by the panel's coupled+dev spec proves
          `100%` within `20` payload bits (`5x16` / `4x32`), while an arbitrary uncoupled 3-site
          space ALREADY exceeds 20 bits!
    """

    POSITIVE_CONTROL_NON_DEPLOYABLE: bool = True

    def __init__(self, tasks: list[Any]) -> None:
        # Non-deployable positive control: indexes target_spec per rendered sender prompt!
        self._by_prompt: dict[tuple[str, str], int] = {}
        self._table: list[PipelineSpec] = []
        for t in tasks:
            key = (t.fn_name.strip(), t.failing_trace.strip())
            if key not in self._by_prompt:
                self._by_prompt[key] = len(self._table)
                self._table.append(t.target_spec)

    @property
    def spec_table(self) -> list[PipelineSpec]:
        return self._table

    def reset_session(self) -> None:
        return None

    def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
        parsed = parse_rendered_sender_prompt(rendered_prompt)
        key = (parsed["fn_name"].strip(), parsed["failing_trace"].strip())
        idx = self._by_prompt[key]
        return encode_symbols(channel, _bitmask20_to_symbols(idx, channel))


class OptionBOracleJointPositiveControlReceiver(ReceiverAgent):
    POSITIVE_CONTROL_NON_DEPLOYABLE: bool = True

    def __init__(self, spec_table: list[PipelineSpec]) -> None:
        self._table = spec_table

    def reset_session(self) -> None:
        return None

    def receive(
        self,
        rendered_prompt: str,
        wire_bytes: bytes,
        channel: ChannelSpec,
        tools: AllowedTools,
    ) -> str | None:
        syms = decode_symbols(channel, wire_bytes)
        idx = _symbols_to_bitmask20(syms, channel)
        parsed = parse_option_b_receiver_prompt(rendered_prompt)
        if 0 <= idx < len(self._table):
            return render_pipeline_source(parsed["fn_name"], parsed["param_name"], self._table[idx])
        return parsed["buggy_source"]


class OptionBCoupled16bJointCodecSender(SenderAgent):
    """Deployable family-coupled 16-bit joint encoder for 4-site coupled tasks (inside 5x16 / 4x32).

    Demonstrates WITHOUT using panel answers that any task on the 16-bit coupled manifold OR
    any 1-/2-site repair fits losslessly in 20 payload bits (`5x16` / `4x32`, 3 serialized bytes)!
    """

    def reset_session(self) -> None:
        return None

    def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
        if not tools.allow_candidate_exec:
            raise PermissionError("OptionBCoupled16bJointCodecSender requires allow_candidate_exec=True")
        parsed = parse_rendered_sender_prompt(rendered_prompt)
        buggy_spec = parse_pipeline_spec_from_source(parsed["buggy_source"])
        trace_pairs = parse_option_b_trace_pairs(parsed["failing_trace"])
        target_spec = recover_exact_spec_from_sender_trace(buggy_spec, trace_pairs, prefer_coupled=True)

        latent = invert_coupled_16b(target_spec)
        if latent is not None and len(target_spec.diff_sites(buggy_spec)) == 4:
            # Top 4 bits = 0xF marks 16-bit coupled manifold!
            mask20 = (0xF << 16) | latent
        else:
            # Top 2 bits in {0, 1, 2} use exact sparse direct encoding (never collides with 0xF = 1111!)
            raw20 = encode_direct_op_operands_20b(buggy_spec, target_spec)
            if (raw20 >> 16) == 0xF:
                raw20 &= ~(1 << 16)
            mask20 = raw20
        return encode_symbols(channel, _bitmask20_to_symbols(mask20, channel))


class IndexedCoupledCodecSender(OptionBCoupled16bJointCodecSender):
    """Index the public development grammar by probe outputs. Construction is charged as setup."""

    def __init__(self) -> None:
        self._codes: dict[tuple[int, ...], int] = {}
        for code in range(1 << 16):
            spec = expand_coupled_16b(code)
            outputs = tuple(eval_pipeline_spec(xs, spec) for xs in CANONICAL_TEST_INPUTS)
            self._codes.setdefault(outputs, code)

    def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
        if not tools.allow_candidate_exec:
            raise PermissionError("Indexed coupled codec requires candidate execution")
        parsed = parse_rendered_sender_prompt(rendered_prompt)
        observed = {xs: expected for xs, expected, _ in parse_option_b_trace_pairs(parsed["failing_trace"])}
        if all(xs in observed for xs in CANONICAL_TEST_INPUTS):
            code = self._codes.get(tuple(observed[xs] for xs in CANONICAL_TEST_INPUTS))
            if code is not None:
                return encode_symbols(channel, _bitmask20_to_symbols((0xF << 16) | code, channel))
        return super().send(rendered_prompt, channel, tools)


class OptionBCoupled16bJointCodecReceiver(ReceiverAgent):
    def reset_session(self) -> None:
        return None

    def receive(
        self,
        rendered_prompt: str,
        wire_bytes: bytes,
        channel: ChannelSpec,
        tools: AllowedTools,
    ) -> str | None:
        if not tools.allow_candidate_exec:
            raise PermissionError("OptionBCoupled16bJointCodecReceiver requires allow_candidate_exec=True")
        syms = decode_symbols(channel, wire_bytes)
        mask20 = _symbols_to_bitmask20(syms, channel)
        parsed = parse_option_b_receiver_prompt(rendered_prompt)
        buggy_spec = parse_pipeline_spec_from_source(parsed["buggy_source"])
        if (mask20 >> 16) == 0xF:
            spec = expand_coupled_16b(mask20 & 0xFFFF)
        else:
            spec = decode_direct_op_operands_20b(buggy_spec, mask20)
        return render_pipeline_source(parsed["fn_name"], parsed["param_name"], spec)
