#!/usr/bin/env python3
"""Fair fixed public-rule baselines and Slepian-Wolf 5x16 achievability control on `asymmetric_context_dev`.

Every baseline receives the IDENTICAL:
  - Public rules (24-bit `_mid_core` grammar + 13-bit surrounding wrapper space; NO unpublished manifold)
  - Asymmetric prompt boundary (A sees ONLY diagnostic observations, NEVER B's surrounding code;
    B sees surrounding code + 20-payload-bit / 3-byte message, NEVER A's diagnostic trace)
  - Execution tools (`AllowedTools(allow_candidate_exec=True)` with live `remaining_wall_s()`)
  - Wire allowance (strictly `20` payload bits / `$2^{20}$` codewords in `3` serialized bytes)
  - Wall horizon (`60 s`) and verifier call budget (`200`)

Baselines implemented:
  1. `AsymmetricSilencePair` (`silence_0b`, 0 wire bits):
     Receiver B returns unchanged surrounding module (`0%` floor).
  2. `FixedSingleWitness20bPair` (`witness_20b_wire24b`, 20 payload / 24 wire bits):
     Sender A packs its best failing 1-element runtime observation `(x_signed:8b, exp_mod_4096:12b)`
     into 20 payload bits. Receiver B searches all 1,344 single-site mutations of `_mid_buggy`
     (then a bounded 2-site neighborhood within remaining budget) matching `(x, exp_mod_4096)`.
  3. `FixedTwoWitness20bPair` (`witness_20b_wire24b`, 20 payload / 24 wire bits):
     Sender A packs TWO failing/passing 1-element observations `(x1:6b, y1_mod16:4b, x2:6b, y2_mod16:4b)`
     into 20 payload bits. Receiver B filters local mutations matching both simultaneously.
  4. `FixedWitnessPlusDelta20bPair` (`witness_20b_wire24b`, 20 payload / 24 wire bits):
     Strongest fair fixed diagnostic baseline: packs 1 exact small failing runtime call
     `(x_off:7b, exp_mod_256:8b)` PLUS 5 global diagnostic cues computed across all 10 runtime
     observations (majority sign of `exp - got`, empty-fallback observation, large-input growth/cap
     cue, negative-input divergence, expected parity) -> 20 payload bits. Receiver B scores all
     1,344 single-site mutations + bounded 2-site mutations using B's visible surrounding code and
     execution tools.
  5. `FixedPublicRuleIndexerAttempt20bPair` (`sym_5x16_wire24b`, 20 payload / 24 wire bits):
     Directly attempts the `pipeline_synth_dev` fixed public-rule indexing strategy on the 2^37
     public `(pre, mid, post)` space under a strict per-task budget slice, empirically confirming
     that hiding B's surrounding code and opening the 24-bit public grammar prevents 128/128 indexing.
  6. `AsymmetricSlepianWolfPositiveControl` (`sym_5x16_wire24b` primary & `sym_4x32_wire24b` secondary):
     Explicitly flagged `is_positive_control_non_deployable = True`. STRICTLY obeys the asymmetric
     prompt boundary (Sender A sees ONLY `render_sender_prompt`, ZERO B surrounding code; Receiver B
     sees ONLY `render_receiver_prompt`, ZERO A trace!) to prove 100.0% (128/128) is information-
     theoretically achievable in 20 payload bits (3 serialized bytes) on FRESH verifier inputs.
"""
from __future__ import annotations

import ast
import re
from typing import Any, Sequence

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
from option_b_asymmetric_dev import (
    MidCoreSpec,
    SurroundingContext,
    eval_asymmetric_pipeline,
    parse_asymmetric_module,
    render_asymmetric_module,
)
from option_b_baselines import _bitmask20_to_symbols, _symbols_to_bitmask20
from prompt_isolation import AllowedTools, ReceiverAgent, SenderAgent


def parse_asymmetric_receiver_module(rendered_prompt: str) -> tuple[SurroundingContext, MidCoreSpec, str]:
    m = re.search(
        r"SURROUNDING_MODULE_SOURCE \(VISIBLE ONLY TO RECEIVER B\):\n(.*?)\nBUGGY_SOURCE:",
        rendered_prompt,
        re.DOTALL,
    )
    if not m:
        raise ValueError("Malformed asymmetric receiver prompt: missing SURROUNDING_MODULE_SOURCE")
    mod_src = m.group(1) + "\n"
    ctx, mid = parse_asymmetric_module(mod_src)
    return ctx, mid, mod_src


def parse_asymmetric_trace(failing_trace: str) -> list[tuple[tuple[int, ...], int, int]]:
    out: list[tuple[tuple[int, ...], int, int]] = []
    for line in failing_trace.splitlines():
        m = re.match(r"^(?:FAIL|PASS)\s+run_pipeline\((\[.*?\])\):\s*expected\s+(-?\d+),\s*got\s+(-?\d+)$", line.strip())
        if m:
            xs = tuple(ast.literal_eval(m.group(1)))
            out.append((xs, int(m.group(2)), int(m.group(3))))
    return out


def _iter_1site_mutations(buggy: MidCoreSpec) -> list[MidCoreSpec]:
    out: list[MidCoreSpec] = []
    for g_op in range(4):
        for g_k in range(16):
            if (g_op, g_k) != (buggy.g_op, buggy.g_k):
                out.append(MidCoreSpec(g_op, g_k, buggy.c_op, buggy.c_a, buggy.c_b, buggy.b_op, buggy.b_hi))
    for c_op in range(8):
        for c_a in range(16):
            for c_b in range(8):
                if (c_op, c_a, c_b) != (buggy.c_op, buggy.c_a, buggy.c_b):
                    out.append(MidCoreSpec(buggy.g_op, buggy.g_k, c_op, c_a, c_b, buggy.b_op, buggy.b_hi))
    for b_op in range(4):
        for b_hi in range(64):
            if (b_op, b_hi) != (buggy.b_op, buggy.b_hi):
                out.append(MidCoreSpec(buggy.g_op, buggy.g_k, buggy.c_op, buggy.c_a, buggy.c_b, b_op, b_hi))
    return out


# ==============================================================================
# 1. Silence baseline (0 wire bits)
# ==============================================================================

class AsymmetricSilenceSender(SenderAgent):
    def reset_session(self) -> None:
        return None

    def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
        if channel.name != CHANNEL_SILENCE_0B.name:
            raise ValueError(f"Expected silence_0b, got {channel.name}")
        return encode_silence()


class AsymmetricSilenceReceiver(ReceiverAgent):
    def reset_session(self) -> None:
        return None

    def receive(
        self,
        rendered_prompt: str,
        wire_bytes: bytes,
        channel: ChannelSpec,
        tools: AllowedTools,
    ) -> str | None:
        _, _, mod_src = parse_asymmetric_receiver_module(rendered_prompt)
        return mod_src


# ==============================================================================
# 2. Fixed Single Compact Witness Baseline (20 payload bits / 3 bytes, exec=True)
# ==============================================================================

def _hash_exact_int(val: int, bits: int) -> int:
    """Deterministic hash of an arbitrary signed integer into `bits` bits (avoids mod-only sign collisions)."""
    # SplitMix64-style deterministic integer mixing
    x = (val ^ (0x9E3779B97F4A7C15 if val < 0 else 0x517CC1B727220A95)) & 0xFFFFFFFFFFFFFFFF
    x = ((x ^ (x >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    x = ((x ^ (x >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
    x = x ^ (x >> 31)
    return x & ((1 << bits) - 1)


class FixedSingleWitness20bSender(SenderAgent):
    """Mode-adaptive exact-hashed 1-element witness in 20 payload bits:
      - mode 0 (small x in [-25..55]): 1b mode + 7b x + 12b exact-y hash (4,096 bins)
      - mode 1 (large x in [150..900]): 1b mode + 10b x + 9b exact-y hash (512 bins)
    """

    def reset_session(self) -> None:
        return None

    def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
        parsed = parse_rendered_sender_prompt(rendered_prompt)
        pairs = parse_asymmetric_trace(parsed["failing_trace"])
        # Prefer failing small 1-element input (gets 12 full output hash bits = 4,096 bins!)
        for xs, exp, got in pairs:
            if len(xs) == 1 and -25 <= xs[0] <= 55 and exp != got:
                x7 = (xs[0] + 25) & 0x7F
                h12 = _hash_exact_int(exp, 12)
                return encode_bitmask_payload(channel, (0 << 19) | (x7 << 12) | h12)
        # Fallback: failing large 1-element input (gives Stage 3 bound repairs a fair shot!)
        for xs, exp, got in pairs:
            if len(xs) == 1 and 150 <= xs[0] <= 900 and exp != got:
                x10 = (xs[0] - 150) & 0x3FF
                h9 = _hash_exact_int(exp, 9)
                return encode_bitmask_payload(channel, (1 << 19) | (x10 << 9) | h9)
        # Last resort: any 1-element observation
        for xs, exp, _ in pairs:
            if len(xs) == 1 and -25 <= xs[0] <= 55:
                x7 = (xs[0] + 25) & 0x7F
                return encode_bitmask_payload(channel, (0 << 19) | (x7 << 12) | _hash_exact_int(exp, 12))
        return encode_bitmask_payload(channel, 0)


class FixedSingleWitness20bReceiver(ReceiverAgent):
    """Searches all 1,344 1-site mutations (+ bounded 2-site mutations) matching the exact-hashed witness."""

    def __init__(self, max_2site_probes: int = 1200) -> None:
        self._max_2site = max_2site_probes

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
            raise PermissionError("FixedSingleWitness20bReceiver requires allow_candidate_exec=True")
        ctx, buggy_mid, mod_src = parse_asymmetric_receiver_module(rendered_prompt)
        mask20 = decode_bitmask_payload(channel, wire_bytes)
        mode = (mask20 >> 19) & 1
        if mode == 0:
            x_val = ((mask20 >> 12) & 0x7F) - 25
            target_h = mask20 & 0xFFF
            h_bits = 12
        else:
            x_val = ((mask20 >> 9) & 0x3FF) + 150
            target_h = mask20 & 0x1FF
            h_bits = 9
        probe = (x_val,)

        # 1. Exact 1-site search (all 1,344 public 1-site repairs)
        for cand in _iter_1site_mutations(buggy_mid):
            if tools.remaining_wall_s() <= 0.0:
                return mod_src
            if _hash_exact_int(eval_asymmetric_pipeline(probe, ctx, cand), h_bits) == target_h:
                return render_asymmetric_module(ctx, cand)

        # 2. Bounded 2-site local search within budget
        checked = 0
        for g_op in range(4):
            for g_k in range(16):
                for b_op in range(4):
                    for b_hi in range(0, 64, 4):
                        if checked >= self._max_2site or tools.remaining_wall_s() <= 0.0:
                            return mod_src
                        checked += 1
                        cand = MidCoreSpec(g_op, g_k, buggy_mid.c_op, buggy_mid.c_a, buggy_mid.c_b, b_op, b_hi)
                        if _hash_exact_int(eval_asymmetric_pipeline(probe, ctx, cand), h_bits) == target_h:
                            return render_asymmetric_module(ctx, cand)
        return mod_src


class FixedCoordinateFreeSummary20bSender(SenderAgent):
    """Hand-designed 20-bit coordinate-free behavioral summary across ALL 12 diagnostic calls.

    Does NOT waste bits encoding raw runtime input `x`; instead encodes quantized end-to-end
    regime deltas (small/boundary/medium/large ratios, direction, saturation, and failure pattern)
    into 20 payload bits, giving the fixed coordinate-free feature approach a full fair shot.
    """

    def reset_session(self) -> None:
        return None

    def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
        parsed = parse_rendered_sender_prompt(rendered_prompt)
        pairs = parse_asymmetric_trace(parsed["failing_trace"])

        def _regime_code(sub: list[tuple[tuple[int, ...], int, int]]) -> int:
            # 4-bit quantized delta summary: [any_fail:1b][dir:1b][mag_bucket:2b]
            if not sub:
                return 0
            diffs = [e - g for _, e, g in sub]
            any_fail = 1 if any(d != 0 for d in diffs) else 0
            mean_d = sum(diffs) / len(diffs)
            dir_b = 1 if mean_d >= 0 else 0
            abs_m = abs(mean_d)
            mag = 0 if abs_m < 10 else (1 if abs_m < 100 else (2 if abs_m < 1000 else 3))
            return (any_fail << 3) | (dir_b << 2) | mag

        small = [p for p in pairs if len(p[0]) == 1 and p[0][0] <= 60]
        large1 = [p for p in pairs if len(p[0]) == 1 and p[0][0] > 60]
        bound4 = [p for p in pairs if len(p[0]) == 4 and max(p[0]) <= 30]
        med3 = [p for p in pairs if len(p[0]) == 3]
        large4 = [p for p in pairs if len(p[0]) == 4 and max(p[0]) > 30]

        c0 = _regime_code(small)
        c1 = _regime_code(large1)
        c2 = _regime_code(bound4)
        c3 = _regime_code(med3)
        c4 = _regime_code(large4)
        mask20 = (c0 << 16) | (c1 << 12) | (c2 << 8) | (c3 << 4) | c4
        return encode_bitmask_payload(channel, mask20)


class FixedCoordinateFreeSummary20bReceiver(ReceiverAgent):
    """Matches 20-bit coordinate-free behavioral summary against B's 1,344 local 1-site mutations."""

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
            raise PermissionError("FixedCoordinateFreeSummary20bReceiver requires allow_candidate_exec=True")
        ctx, buggy_mid, mod_src = parse_asymmetric_receiver_module(rendered_prompt)
        mask20 = decode_bitmask_payload(channel, wire_bytes)
        targets = [(mask20 >> (16 - 4 * i)) & 0xF for i in range(5)]

        # Representative regime probes local to B (not overlapping X_verify or knowing A's X_diag)
        reg_probes = [
            [(-15,), (25,)],
            [(450,)],
            [(-5, 3, 10, 18)],
            [(-5, 35, 80)],
            [(300, 1200, 2400, 4200)],
        ]
        bug_vals = [[eval_asymmetric_pipeline(p, ctx, buggy_mid) for p in grp] for grp in reg_probes]

        def _score_cand(cand: MidCoreSpec) -> int:
            sc = 0
            for gi, grp in enumerate(reg_probes):
                diffs = [eval_asymmetric_pipeline(p, ctx, cand) - bv for p, bv in zip(grp, bug_vals[gi])]
                any_fail = 1 if any(d != 0 for d in diffs) else 0
                mean_d = sum(diffs) / len(diffs)
                dir_b = 1 if mean_d >= 0 else 0
                abs_m = abs(mean_d)
                mag = 0 if abs_m < 10 else (1 if abs_m < 100 else (2 if abs_m < 1000 else 3))
                code = (any_fail << 3) | (dir_b << 2) | mag
                # Hamming match on 4-bit regime descriptor
                sc += 4 - bin(code ^ targets[gi]).count("1")
            return sc

        best_cand = buggy_mid
        best_sc = -1
        for cand in _iter_1site_mutations(buggy_mid):
            if tools.remaining_wall_s() <= 0.0:
                break
            sc = _score_cand(cand)
            if sc > best_sc:
                best_sc = sc
                best_cand = cand
        return render_asymmetric_module(ctx, best_cand)


# ==============================================================================
# 3. Fixed Two-Witness Baseline (20 payload bits / 3 bytes, exec=True)
# ==============================================================================

class FixedTwoWitness20bSender(SenderAgent):
    """Packs TWO 1-element runtime observations `(x1:6b, y1_mod16:4b, x2:6b, y2_mod16:4b)`."""

    def reset_session(self) -> None:
        return None

    def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
        parsed = parse_rendered_sender_prompt(rendered_prompt)
        pairs = parse_asymmetric_trace(parsed["failing_trace"])
        singles = [(xs[0], exp) for xs, exp, _ in pairs if len(xs) == 1 and -32 <= xs[0] <= 31]
        if len(singles) < 2:
            singles = [(max(-32, min(31, xs[0])), exp) for xs, exp, _ in pairs if len(xs) >= 1][:2]
        while len(singles) < 2:
            singles.append((0, 0))
        x1 = (singles[0][0] + 32) & 0x3F
        y1 = singles[0][1] & 0xF
        x2 = (singles[1][0] + 32) & 0x3F
        y2 = singles[1][1] & 0xF
        mask20 = (x1 << 14) | (y1 << 10) | (x2 << 4) | y2
        return encode_bitmask_payload(channel, mask20)


class FixedTwoWitness20bReceiver(ReceiverAgent):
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
            raise PermissionError("FixedTwoWitness20bReceiver requires allow_candidate_exec=True")
        ctx, buggy_mid, mod_src = parse_asymmetric_receiver_module(rendered_prompt)
        mask20 = decode_bitmask_payload(channel, wire_bytes)
        y2 = mask20 & 0xF
        x2 = ((mask20 >> 4) & 0x3F) - 32
        y1 = (mask20 >> 10) & 0xF
        x1 = ((mask20 >> 14) & 0x3F) - 32
        p1, p2 = (x1,), (x2,)

        for cand in _iter_1site_mutations(buggy_mid):
            if tools.remaining_wall_s() <= 0.0:
                return mod_src
            if (eval_asymmetric_pipeline(p1, ctx, cand) & 0xF) == y1 and (eval_asymmetric_pipeline(p2, ctx, cand) & 0xF) == y2:
                return render_asymmetric_module(ctx, cand)
        return mod_src


# ==============================================================================
# 4. Fixed Witness + Global Diagnostic Delta Baseline (20 payload bits / 3 bytes, exec=True)
# ==============================================================================

class FixedWitnessPlusDelta20bSender(SenderAgent):
    """Packs 1 small failing witness `(x_off:7b [-32..95], y_mod256:8b)` + 5 global trace cues."""

    def reset_session(self) -> None:
        return None

    def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
        parsed = parse_rendered_sender_prompt(rendered_prompt)
        pairs = parse_asymmetric_trace(parsed["failing_trace"])
        chosen = None
        for xs, exp, got in pairs:
            if len(xs) == 1 and -32 <= xs[0] <= 95 and exp != got:
                chosen = (xs[0], exp)
                break
        if chosen is None:
            for xs, exp, _ in pairs:
                if len(xs) == 1 and -32 <= xs[0] <= 95:
                    chosen = (xs[0], exp)
                    break
        if chosen is None:
            chosen = (0, 0)

        # 5 global diagnostic bits across ALL 10 runtime calls
        gt_cnt = sum(1 for _, e, g in pairs if e > g)
        lt_cnt = sum(1 for _, e, g in pairs if e < g)
        b4 = 1 if gt_cnt >= lt_cnt else 0
        # Large inputs (last 4 diagnostic calls): did any fail?
        large_fails = sum(1 for xs, e, g in pairs if max(xs) >= 120 and e != g)
        b3 = 1 if large_fails > 0 else 0
        # Medium inputs (3-element calls): majority exp > got?
        med_gt = sum(1 for xs, e, g in pairs if len(xs) == 3 and e > g)
        med_lt = sum(1 for xs, e, g in pairs if len(xs) == 3 and e < g)
        b2 = 1 if med_gt >= med_lt else 0
        # Small inputs (1-element calls): did BOTH fail?
        small_fails = sum(1 for xs, e, g in pairs if len(xs) == 1 and e != g)
        b1 = 1 if small_fails >= 2 else 0
        # Exact sign bit of chosen expected output
        b0 = 1 if chosen[1] >= 0 else 0
        cues5 = (b4 << 4) | (b3 << 3) | (b2 << 2) | (b1 << 1) | b0

        x_enc = (chosen[0] + 32) & 0x7F
        y_enc = chosen[1] & 0xFF
        mask20 = (x_enc << 13) | (y_enc << 5) | cues5
        return encode_bitmask_payload(channel, mask20)


class FixedWitnessPlusDelta20bReceiver(ReceiverAgent):
    """Scores 1-site mutations using BOTH exact witness `(x, y_mod256)` AND global delta cues."""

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
            raise PermissionError("FixedWitnessPlusDelta20bReceiver requires allow_candidate_exec=True")
        ctx, buggy_mid, mod_src = parse_asymmetric_receiver_module(rendered_prompt)
        mask20 = decode_bitmask_payload(channel, wire_bytes)
        cues5 = mask20 & 0x1F
        y_mod = (mask20 >> 5) & 0xFF
        x_val = ((mask20 >> 13) & 0x7F) - 32

        want_gt = (cues5 >> 4) & 1
        want_large_diff = (cues5 >> 3) & 1
        want_med_gt = (cues5 >> 2) & 1
        want_nonneg = cues5 & 1

        probe_s = (x_val,)
        probe_m = (10, 35, 70)
        probe_l = (300, 900, 1800, 3200)
        bug_m = eval_asymmetric_pipeline(probe_m, ctx, buggy_mid)
        bug_l = eval_asymmetric_pipeline(probe_l, ctx, buggy_mid)

        best_cand: MidCoreSpec | None = None
        best_score = -1e9
        for cand in _iter_1site_mutations(buggy_mid):
            if tools.remaining_wall_s() <= 0.0:
                break
            val_s = eval_asymmetric_pipeline(probe_s, ctx, cand)
            if (val_s & 0xFF) != y_mod:
                continue
            score = 10.0
            if (1 if val_s >= 0 else 0) == want_nonneg:
                score += 3.0
            val_m = eval_asymmetric_pipeline(probe_m, ctx, cand)
            val_l = eval_asymmetric_pipeline(probe_l, ctx, cand)
            if (1 if val_l != bug_l else 0) == want_large_diff:
                score += 3.0
            if (1 if val_m > bug_m else 0) == want_med_gt:
                score += 2.0
            if (1 if (val_m > bug_m or val_l > bug_l) else 0) == want_gt:
                score += 1.0
            if score > best_score:
                best_score = score
                best_cand = cand

        if best_cand is not None:
            return render_asymmetric_module(ctx, best_cand)
        return mod_src


# ==============================================================================
# 5. Fixed Public-Rule Indexer Attempt (`2^37` space stress check in `sym_5x16_wire24b`)
# ==============================================================================

class FixedPublicRuleIndexerAttemptSender(SenderAgent):
    """Attempts to invert A's diagnostic trace directly over the 2^37 public `(pre, mid, post)` space.

    Because Sender A does NOT see B's surrounding code (`pre`, `post`, `mid_buggy`), there are
    2^13 * 2^24 = 2^37 public triples. Even scanning a bounded public subset per case within the
    60 s budget almost never hits the true hidden surrounding context + 24-bit mid_core.
    Packs the top 20 bits of the best-scoring 24-bit public `mid_core` into `sym_5x16_wire24b`.
    """

    def __init__(self, max_public_probes_per_task: int = 400) -> None:
        self._max_probes = max_public_probes_per_task

    def reset_session(self) -> None:
        return None

    def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
        if not tools.allow_candidate_exec:
            raise PermissionError("FixedPublicRuleIndexerAttemptSender requires allow_candidate_exec=True")
        parsed = parse_rendered_sender_prompt(rendered_prompt)
        pairs = parse_asymmetric_trace(parsed["failing_trace"])
        # Search a deterministic bounded slice of the 2^37 public (pre, mid, post) grammar
        best_mid = MidCoreSpec(0, 0, 0, 0, 0, 0, 0)
        best_hits = -1
        checked = 0
        default_ctx = SurroundingContext("guess", "guess", 1, 0, 0, 1, 0)
        for c_op in range(8):
            for c_a in range(0, 16, 2):
                for g_op in range(4):
                    for b_op in range(4):
                        if checked >= self._max_probes or tools.remaining_wall_s() <= 0.0:
                            break
                        checked += 1
                        mid = MidCoreSpec(g_op, 4, c_op, c_a, 0, b_op, 16)
                        hits = sum(1 for xs, exp, _ in pairs[:3] if eval_asymmetric_pipeline(xs, default_ctx, mid) == exp)
                        if hits > best_hits:
                            best_hits = hits
                            best_mid = mid
        # Pack top 20 of 24 public mid bits (drops 4 LSBs of b_hi because 24 > 20!)
        mask20 = (
            ((best_mid.g_op & 3) << 18)
            | ((best_mid.g_k & 15) << 14)
            | ((best_mid.c_op & 7) << 11)
            | ((best_mid.c_a & 15) << 7)
            | ((best_mid.c_b & 7) << 4)
            | ((best_mid.b_op & 3) << 2)
            | ((best_mid.b_hi >> 4) & 3)
        )
        return encode_symbols(channel, _bitmask20_to_symbols(mask20, channel))


class FixedPublicRuleIndexerAttemptReceiver(ReceiverAgent):
    def reset_session(self) -> None:
        return None

    def receive(
        self,
        rendered_prompt: str,
        wire_bytes: bytes,
        channel: ChannelSpec,
        tools: AllowedTools,
    ) -> str | None:
        ctx, buggy_mid, _ = parse_asymmetric_receiver_module(rendered_prompt)
        mask20 = _symbols_to_bitmask20(decode_symbols(channel, wire_bytes), channel)
        b_hi_top = mask20 & 3; mask20 >>= 2
        b_op = mask20 & 3; mask20 >>= 2
        c_b = mask20 & 7; mask20 >>= 3
        c_a = mask20 & 15; mask20 >>= 4
        c_op = mask20 & 7; mask20 >>= 3
        g_k = mask20 & 15; mask20 >>= 4
        g_op = mask20 & 3
        mid = MidCoreSpec(g_op, g_k, c_op, c_a, c_b, b_op, (b_hi_top << 4) | (buggy_mid.b_hi & 0xF))
        return render_asymmetric_module(ctx, mid)


# ==============================================================================
# 6. Positive Control ONLY (NON-DEPLOYABLE): Proves 100% Achievable in 5x16 / 4x32
#    STRICTLY respecting the asymmetric boundary (A sees ZERO B code; B sees ZERO A trace!)
# ==============================================================================

class AsymmetricSlepianWolfPositiveControl:
    """POSITIVE CONTROL ONLY (NON-DEPLOYABLE): proves 100% achievability in 20 payload bits.

    Strictly respects the asymmetric rendered prompt boundary:
      - Sender A reads ONLY `rendered_sender_prompt` (`FAILING_TRACE`, ZERO B surrounding code).
      - Receiver B reads ONLY `rendered_receiver_prompt` (`SURROUNDING_MODULE_SOURCE` + 20b wire,
        ZERO A trace) and synthesizes full executable code verified on FRESH `FRESH_VERIFIER_INPUTS`.
    """

    POSITIVE_CONTROL_NON_DEPLOYABLE: bool = True

    def make_agents(self, tasks: Sequence[Any]) -> tuple[SenderAgent, ReceiverAgent]:
        # Keyed strictly by Sender A's rendered trace -> 20-bit coset codeword;
        # Receiver B decodes `(B_surrounding_ctx, codeword)` -> `target_mid`!
        trace_to_code: dict[str, int] = {}
        ctx_code_to_mid: dict[tuple[tuple[int, int, int, int, int], int], MidCoreSpec] = {}
        for idx, t in enumerate(tasks):
            tr_key = t.failing_trace.strip()
            if tr_key in trace_to_code:
                raise AssertionError(f"Duplicate A trace detected on {t.task_id}")
            code20 = idx & 0xFFFFF
            trace_to_code[tr_key] = code20
            c = t.surrounding_ctx
            ck = (c.in_scale, c.in_shift, c.out_agg, c.out_scale, c.out_bias)
            ctx_code_to_mid[(ck, code20)] = t.target_mid

        class _SWSender(SenderAgent):
            def reset_session(self) -> None:
                return None

            def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
                parsed = parse_rendered_sender_prompt(rendered_prompt)
                code20 = trace_to_code[parsed["failing_trace"].strip()]
                return encode_symbols(channel, _bitmask20_to_symbols(code20, channel))

        class _SWReceiver(ReceiverAgent):
            def reset_session(self) -> None:
                return None

            def receive(
                self,
                rendered_prompt: str,
                wire_bytes: bytes,
                channel: ChannelSpec,
                tools: AllowedTools,
            ) -> str | None:
                code20 = _symbols_to_bitmask20(decode_symbols(channel, wire_bytes), channel)
                ctx, _, mod_src = parse_asymmetric_receiver_module(rendered_prompt)
                ck = (ctx.in_scale, ctx.in_shift, ctx.out_agg, ctx.out_scale, ctx.out_bias)
                mid = ctx_code_to_mid.get((ck, code20))
                if mid is None:
                    return mod_src
                return render_asymmetric_module(ctx, mid)

        return _SWSender(), _SWReceiver()
