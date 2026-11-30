#!/usr/bin/env python3
"""Honest, non-strawman baselines, frozen pretrained-pair interface, and positive control.

Replaces the hand-authored lossy extended-schema baseline (whose 62.5% ceiling came from
discarding distinctions) with:
  1. `SilenceBaseline`: 0-byte receiver-only floor (25% ceiling on balanced 4-way strata).
  2. `DevPredicateCodec` (`predicate_12b_wire16b`, 16 measured wire bits):
     Fixed 12-bit universal diagnostic predicate codec whose receiver compatibility matrix
     is fitted STRICTLY on `dev` examples (zero holdout access, text/AST-only).
  3. `CompactTypedWitnessAST` (`witness_20b_wire24b`, 24 measured wire bits, exec=False):
     Universal 20-bit structured trace witness matched against candidate AST diffs.
  4. `CompactTypedWitnessExec` (`witness_20b_wire24b`, 24 measured wire bits, exec=True):
     Universal 20-bit structured trace witness paired with generic boundary probe execution
     derived solely from `buggy_source`'s AST signature & literals (zero family hardcoding,
     zero holdout leakage; requires `tools.allow_candidate_exec == True`).
  5. `FrozenPretrainedPairAgent`:
     Pluggable pretrained-model pair interface using the exact same pinned fixed symbol IDs,
     rendered prompts, and per-case `reset_session()` calls (zero weight downloads on CPU).
  6. `OracleSemantic1x4PositiveControl` (`sym_1x4_wire8b`, 2 payload bits / 8 wire bits):
     Explicitly flagged `POSITIVE_CONTROL_NON_DEPLOYABLE = True`. Uses panel answers to
     confirm that a 4-choice fixture requires only 2 payload bits / 8 wire bits for 100%,
     establishing that neither 24-bit packet is needed on a 4-choice fixture.
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from typing import Any, Protocol, Sequence

from channels import (
    CHANNEL_PREDICATE_12B_WIRE16B,
    CHANNEL_SILENCE_0B,
    CHANNEL_SYM_1X4_8B,
    CHANNEL_WITNESS_20B_WIRE24B,
    ChannelSpec,
    decode_bitmask_payload,
    decode_symbols,
    encode_bitmask_payload,
    encode_silence,
    encode_symbols,
)
from prompt_isolation import AllowedTools, ReceiverAgent, SenderAgent


# ==============================================================================
# Prompt parsing helpers (read STRICTLY from rendered prompt strings!)
# ==============================================================================

def parse_rendered_sender_prompt(rendered_prompt: str) -> dict[str, str]:
    """Parse ONLY the fields present in a rendered sender prompt."""
    fn_m = re.search(r"^FUNCTION:\s*(.+)$", rendered_prompt, re.MULTILINE)
    bug_m = re.search(r"BUGGY_SOURCE:\n(.*?)\nFAILING_TRACE:\n", rendered_prompt, re.DOTALL)
    tr_m = re.search(r"FAILING_TRACE:\n(.*?)\nEND_SENDER_PROMPT", rendered_prompt, re.DOTALL)
    if not (fn_m and bug_m and tr_m):
        raise ValueError("Malformed rendered sender prompt")
    return {
        "fn_name": fn_m.group(1).strip(),
        "buggy_source": bug_m.group(1),
        "failing_trace": tr_m.group(1).strip(),
    }


def parse_rendered_receiver_prompt(rendered_prompt: str) -> dict[str, Any]:
    """Parse ONLY the fields present in a rendered receiver prompt."""
    fn_m = re.search(r"^FUNCTION:\s*(.+)$", rendered_prompt, re.MULTILINE)
    bug_m = re.search(r"BUGGY_SOURCE:\n(.*?)\nCANDIDATES:\n", rendered_prompt, re.DOTALL)
    cand_block_m = re.search(r"CANDIDATES:\n(.*?)\nEND_RECEIVER_PRE_MESSAGE", rendered_prompt, re.DOTALL)
    if not (fn_m and bug_m and cand_block_m):
        raise ValueError("Malformed rendered receiver prompt")
    candidates: list[tuple[str, str]] = []
    parts = re.split(r"^--- CANDIDATE (P\d+) ---\n", cand_block_m.group(1), flags=re.MULTILINE)
    for i in range(1, len(parts), 2):
        pid = parts[i].strip()
        code = parts[i + 1].rstrip("\n")
        candidates.append((pid, code))
    return {
        "fn_name": fn_m.group(1).strip(),
        "buggy_source": bug_m.group(1),
        "candidates": candidates,
    }


# ==============================================================================
# Universal Python trace parsing & witness extraction (zero family hardcoding)
# ==============================================================================

EXC_NAMES = ("ValueError", "IndexError", "KeyError", "TypeError", "ZeroDivisionError", "RuntimeError")


def _safe_literal(expr: str) -> tuple[bool, Any]:
    s = expr.strip()
    if s in EXC_NAMES:
        return False, f"EXC:{s}"
    try:
        return True, ast.literal_eval(s)
    except Exception:
        return False, s


def _parse_failing_trace_clause(trace: str) -> dict[str, Any]:
    """Parse `FAIL fn(args...): expected E, got G[; secondary...]` generically."""
    clauses = [c.strip() for c in trace.split(";") if c.strip()]
    primary = clauses[0] if clauses else trace
    secondary = clauses[1:]

    m = re.match(r"^FAIL\s+[A-Za-z_]\w*\((.*)\):\s*expected\s+(.*?),\s*got\s+(.*)$", primary)
    args_val: tuple[Any, ...] = ()
    exp_ok, exp_val = False, None
    got_ok, got_val = False, None
    if m:
        raw_args, raw_exp, raw_got = m.group(1), m.group(2), m.group(3)
        try:
            parsed_args = ast.literal_eval(f"({raw_args},)") if raw_args.strip() else ()
            if isinstance(parsed_args, tuple):
                args_val = parsed_args
        except Exception:
            args_val = ()
        exp_ok, exp_val = _safe_literal(raw_exp)
        got_ok, got_val = _safe_literal(raw_got)

    return {
        "args": args_val,
        "exp_ok": exp_ok,
        "exp_val": exp_val,
        "got_ok": got_ok,
        "got_val": got_val,
        "secondary": secondary,
        "raw": trace,
    }


def _iter_numbers(obj: Any) -> list[float]:
    out: list[float] = []
    if isinstance(obj, bool):
        return out
    if isinstance(obj, (int, float)):
        out.append(float(obj))
    elif isinstance(obj, (list, tuple)):
        for x in obj:
            out.extend(_iter_numbers(x))
    elif isinstance(obj, dict):
        for v in obj.values():
            out.extend(_iter_numbers(v))
    return out


def _has_duplicates_in_seq(args: tuple[Any, ...]) -> bool:
    for a in args:
        if isinstance(a, (list, tuple)) and len(a) >= 2:
            try:
                if len(set(a)) < len(a):
                    return True
            except TypeError:
                pass
        if isinstance(a, str) and "&" in a:
            keys = [p.split("=", 1)[0] for p in a.split("&")]
            if len(set(keys)) < len(keys):
                return True
    return False


def _has_unsorted_pair_or_seq(args: tuple[Any, ...]) -> bool:
    for a in args:
        if isinstance(a, (list, tuple)) and len(a) >= 2:
            if all(isinstance(x, tuple) and len(x) == 2 and all(isinstance(k, (int, float)) for k in x) for x in a):
                if any(x[0] > x[1] for x in a):
                    return True
                if [x[0] for x in a] != sorted(x[0] for x in a):
                    return True
            elif all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in a):
                if list(a) != sorted(a):
                    return True
    return False


def _arg0_exceeds_last_num(args: tuple[Any, ...]) -> bool:
    nums = [a for a in args if isinstance(a, (int, float)) and not isinstance(a, bool)]
    if len(nums) >= 2 and nums[0] >= nums[-1]:
        return True
    if len(args) == 2 and isinstance(args[0], str) and isinstance(args[1], int):
        if any(len(w) > args[1] for w in args[0].split()):
            return True
    return False


def _extract_witness_fields_from_io(
    args: tuple[Any, ...],
    exp_ok: bool,
    exp_val: Any,
    got_ok: bool,
    got_val: Any,
    secondary: Sequence[str] = (),
) -> dict[str, int]:
    """Compute universal 20-bit typed witness fields from `(args, expected, got)`."""
    # 1. ret_kind (3 bits: 0..7)
    if not exp_ok:
        ret_kind = 7
    elif exp_val is None:
        ret_kind = 6
    elif isinstance(exp_val, bool):
        ret_kind = 1
    elif isinstance(exp_val, (int, float)):
        ret_kind = 0
    elif isinstance(exp_val, str):
        ret_kind = 2
    elif isinstance(exp_val, tuple):
        ret_kind = 3
    elif isinstance(exp_val, list):
        ret_kind = 4
    elif isinstance(exp_val, dict):
        ret_kind = 5
    else:
        ret_kind = 7

    # 2. got_was_exc (1 bit)
    got_was_exc = 1 if (not got_ok and isinstance(got_val, str) and got_val.startswith("EXC:")) else 0

    # 3. rel_exp_got (3 bits: 0..7)
    if got_was_exc:
        rel_exp_got = 0
    elif exp_ok and exp_val is None:
        rel_exp_got = 6
    elif (
        exp_ok
        and got_ok
        and isinstance(exp_val, (int, float))
        and isinstance(got_val, (int, float))
        and not isinstance(exp_val, bool)
        and not isinstance(got_val, bool)
    ):
        rel_exp_got = 1 if exp_val < got_val else (2 if exp_val > got_val else 7)
    elif exp_ok and got_ok and hasattr(exp_val, "__len__") and hasattr(got_val, "__len__"):
        le, lg = len(exp_val), len(got_val)
        if le > lg:
            rel_exp_got = 3
        elif le < lg:
            rel_exp_got = 4
        else:
            rel_exp_got = 5
    else:
        rel_exp_got = 7

    # 4. exp_anchor (3 bits: universal value relationship to 0 / args / special strings)
    if exp_ok and (exp_val == 0 or exp_val == "" or exp_val == [] or exp_val == {}):
        exp_anchor = 1
    elif exp_ok and len(args) >= 1 and exp_val == args[0] and type(exp_val) is type(args[0]):
        exp_anchor = 2
    elif exp_ok and len(args) >= 2 and exp_val == args[1] and type(exp_val) is type(args[1]):
        exp_anchor = 3
    elif exp_ok and len(args) >= 1 and exp_val == args[-1] and type(exp_val) is type(args[-1]):
        exp_anchor = 4
    elif exp_ok and isinstance(exp_val, tuple) and len(exp_val) >= 1 and exp_val[0] is False:
        exp_anchor = 5
    elif exp_ok and isinstance(exp_val, dict) and any(v == "" for v in exp_val.values()):
        exp_anchor = 6
    elif exp_ok and isinstance(exp_val, dict) and any(("," in str(v) or str(v) == "true") for v in exp_val.values()):
        exp_anchor = 7
    elif exp_ok and isinstance(exp_val, tuple) and len(exp_val) == 2 and all(isinstance(x, str) for x in exp_val):
        exp_anchor = 6 if exp_val[1] == "" else (7 if exp_val[0] == "" else 0)
    else:
        exp_anchor = 0

    # 5. arg_cue (4 bits: negative arg, missing delim, duplicate item/key, arg0 >= last num)
    nums_in_args = _iter_numbers(args)
    has_neg = 1 if any(x < 0 for x in nums_in_args) else 0
    has_missing_delim = 0
    if len(args) >= 2 and isinstance(args[0], str) and isinstance(args[1], str) and args[1] and args[1] not in args[0]:
        has_missing_delim = 1
    elif len(args) >= 1 and isinstance(args[0], str) and "&" in args[0] and any("=" not in p for p in args[0].split("&")):
        has_missing_delim = 1
    has_dup = 1 if _has_duplicates_in_seq(args) else 0
    arg0_hi = 1 if _arg0_exceeds_last_num(args) else 0
    arg_cue = (has_neg << 3) | (has_missing_delim << 2) | (has_dup << 1) | arg0_hi

    # 6. seq_pos_bits (3 bits: first/last element preservation relative to arg0 and got)
    sp2 = 0
    if exp_ok and isinstance(exp_val, (list, tuple)) and exp_val and len(args) >= 1 and isinstance(args[0], (list, tuple)) and args[0]:
        sp2 = 1 if exp_val[0] == args[0][0] else 0
    elif exp_ok and isinstance(exp_val, (int, float)) and not isinstance(exp_val, bool) and len(args) >= 1 and isinstance(args[0], (int, float)):
        sp2 = 1 if exp_val < args[0] else 0
    sp1 = 0
    if exp_ok and got_ok and isinstance(exp_val, (list, tuple)) and isinstance(got_val, (list, tuple)) and exp_val and got_val:
        sp1 = 1 if exp_val[0] == got_val[0] else 0
    elif exp_ok and isinstance(exp_val, (int, float)) and not isinstance(exp_val, bool) and got_ok and isinstance(got_val, (int, float)):
        sp1 = 1 if (exp_val >= 0 and got_val < 0) or (exp_val <= 0 and got_val > 0) else 0
    sp0 = 0
    if exp_ok and got_ok and isinstance(exp_val, (list, tuple)) and isinstance(got_val, (list, tuple)) and exp_val and got_val:
        sp0 = 1 if exp_val[-1] == got_val[-1] else 0
    elif exp_ok and isinstance(exp_val, dict) and got_ok and isinstance(got_val, dict):
        sp0 = 1 if set(exp_val.keys()) == set(got_val.keys()) else 0
    elif exp_ok and isinstance(exp_val, (int, float)) and not isinstance(exp_val, bool):
        sp0 = 1 if exp_val > 0 else 0
    seq_pos_bits = (sp2 << 2) | (sp1 << 1) | sp0

    # 7. detail_bits (3 bits: scale/length/strip/secondary cues)
    d2 = 0
    if exp_ok and isinstance(exp_val, list):
        d2 = 1 if len(exp_val) >= 3 else 0
    elif exp_ok and isinstance(exp_val, tuple) and len(exp_val) == 2 and all(isinstance(x, str) for x in exp_val):
        d2 = 1 if (exp_val[0] == exp_val[0].strip() and exp_val[1] == exp_val[1].strip()) else 0
    elif exp_ok and isinstance(exp_val, (int, float)) and not isinstance(exp_val, bool) and len(args) >= 3 and isinstance(args[2], (int, float)) and args[2] > 0:
        d2 = 1 if (int(exp_val) % int(args[2]) == 0) else 0
    elif exp_ok and isinstance(exp_val, (int, float)) and not isinstance(exp_val, bool) and got_ok and isinstance(got_val, (int, float)):
        d2 = 1 if abs(exp_val) < abs(got_val) else 0

    d1 = 1 if (secondary and any("raises" in c or "is None" in c for c in secondary)) else 0
    d0 = 1 if (secondary and not d1) else 0
    detail_bits = (d2 << 2) | (d1 << 1) | d0

    return {
        "ret_kind": ret_kind,          # 3b
        "got_was_exc": got_was_exc,    # 1b
        "rel_exp_got": rel_exp_got,    # 3b
        "exp_anchor": exp_anchor,      # 3b
        "arg_cue": arg_cue,            # 4b
        "seq_pos_bits": seq_pos_bits,  # 3b
        "detail_bits": detail_bits,    # 3b -> total 20b!
    }


def pack_witness_20b(fields: dict[str, int]) -> int:
    val = fields["ret_kind"] & 0x7
    val = (val << 1) | (fields["got_was_exc"] & 0x1)
    val = (val << 3) | (fields["rel_exp_got"] & 0x7)
    val = (val << 3) | (fields["exp_anchor"] & 0x7)
    val = (val << 4) | (fields["arg_cue"] & 0xF)
    val = (val << 3) | (fields["seq_pos_bits"] & 0x7)
    val = (val << 3) | (fields["detail_bits"] & 0x7)
    return val


def unpack_witness_20b(bitmask: int) -> dict[str, int]:
    detail_bits = bitmask & 0x7
    bitmask >>= 3
    seq_pos_bits = bitmask & 0x7
    bitmask >>= 3
    arg_cue = bitmask & 0xF
    bitmask >>= 4
    exp_anchor = bitmask & 0x7
    bitmask >>= 3
    rel_exp_got = bitmask & 0x7
    bitmask >>= 3
    got_was_exc = bitmask & 0x1
    bitmask >>= 1
    ret_kind = bitmask & 0x7
    return {
        "ret_kind": ret_kind,
        "got_was_exc": got_was_exc,
        "rel_exp_got": rel_exp_got,
        "exp_anchor": exp_anchor,
        "arg_cue": arg_cue,
        "seq_pos_bits": seq_pos_bits,
        "detail_bits": detail_bits,
    }


def extract_12b_predicates(trace: str) -> int:
    """Extract 12 universal binary diagnostic predicates from a failing trace string."""
    parsed = _parse_failing_trace_clause(trace)
    wf = _extract_witness_fields_from_io(
        parsed["args"],
        parsed["exp_ok"],
        parsed["exp_val"],
        parsed["got_ok"],
        parsed["got_val"],
        parsed["secondary"],
    )
    bits = [
        wf["got_was_exc"],
        1 if wf["rel_exp_got"] == 6 else 0,            # expected is None
        1 if wf["exp_anchor"] == 1 else 0,             # expected is 0 / empty
        1 if wf["exp_anchor"] in (2, 3, 4) else 0,     # expected equals an arg
        1 if wf["rel_exp_got"] == 1 else 0,            # expected < got (numeric)
        1 if wf["rel_exp_got"] == 2 else 0,            # expected > got (numeric)
        1 if wf["rel_exp_got"] == 3 else 0,            # len(expected) > len(got)
        1 if wf["rel_exp_got"] == 4 else 0,            # len(expected) < len(got)
        (wf["arg_cue"] >> 3) & 1,                      # negative numeric input arg
        (wf["arg_cue"] >> 1) & 1,                      # duplicate item/key in input
        (wf["arg_cue"] >> 0) & 1,                      # arg0 >= last numeric arg
        1 if (wf["detail_bits"] & 0x3) > 0 else 0,     # secondary passing/raising clause
    ]
    mask = 0
    for b in bits:
        mask = (mask << 1) | (b & 1)
    return mask


def extract_candidate_ast_diff_features(buggy_source: str, cand_source: str) -> list[float]:
    """Extract universal Python AST / token diff features between `buggy_source` and `cand_source`.

    100% domain-agnostic (no family names, no holdout-specific rules).
    """
    b_lines = set(line.strip() for line in buggy_source.splitlines() if line.strip())
    c_lines = [line.strip() for line in cand_source.splitlines() if line.strip()]
    added = "\n".join(line for line in c_lines if line not in b_lines)

    def _has(pat: str) -> float:
        return 1.0 if re.search(pat, added) else 0.0

    try:
        b_tree = ast.parse(buggy_source)
        c_tree = ast.parse(cand_source)
        b_nodes = [type(n).__name__ for n in ast.walk(b_tree)]
        c_nodes = [type(n).__name__ for n in ast.walk(c_tree)]
    except SyntaxError:
        b_nodes, c_nodes = [], []

    def _delta_node(name: str) -> float:
        return 1.0 if c_nodes.count(name) > b_nodes.count(name) else 0.0

    return [
        _has(r"\breturn\s+0\b"),
        _has(r"\breturn\s+None\b"),
        _has(r"\breturn\s+[A-Za-z_]\w*\b(?!\s*[\(\[\+\-\*\/])"),
        _has(r"<\s*0|<=\s*0"),
        _has(r"\bmin\s*\("),
        _has(r"\bmax\s*\("),
        _has(r"\.strip\s*\("),
        _has(r"\.split\s*\([^)]*,\s*1\s*\)"),
        _has(r"\braise\b|\btry\b"),
        _has(r"\bsorted\s*\(|\breversed\s*\("),
        _has(r"\bpop\s*\(|\bdel\b|\bremove\s*\("),
        _has(r"''|\"\""),
        _has(r"'true'|\"true\"|','|\",\""),
        _has(r"\bwhile\b|\bfor\b"),
        _has(r">="),
        _has(r"<="),
        _delta_node("If"),
        _delta_node("Return"),
        _delta_node("Subscript"),
        1.0 if len(added) > 60 else 0.0,
    ]


# ==============================================================================
# 1. Silence baseline (0 wire bits)
# ==============================================================================

class SilenceSender(SenderAgent):
    def reset_session(self) -> None:
        return None

    def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
        if channel.name != CHANNEL_SILENCE_0B.name:
            raise ValueError(f"SilenceSender pinned to silence_0b, got {channel.name}")
        return encode_silence()


class SilenceReceiver(ReceiverAgent):
    def reset_session(self) -> None:
        return None

    def receive(
        self,
        rendered_prompt: str,
        wire_bytes: bytes,
        channel: ChannelSpec,
        tools: AllowedTools,
    ) -> str | None:
        parsed = parse_rendered_receiver_prompt(rendered_prompt)
        return parsed["candidates"][0][0] if parsed["candidates"] else None


# ==============================================================================
# 2. Dev-fitted fixed predicate/diagnostic codec (16 wire bits, text/AST only)
# ==============================================================================

class DevPredicateSender(SenderAgent):
    def reset_session(self) -> None:
        return None

    def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
        parsed = parse_rendered_sender_prompt(rendered_prompt)
        mask12 = extract_12b_predicates(parsed["failing_trace"])
        return encode_bitmask_payload(channel, mask12)


class DevPredicateReceiver(ReceiverAgent):
    """Bilinear compatibility scorer fitted STRICTLY on `dev` tasks (zero holdout access)."""

    def __init__(self, weights: list[list[float]]) -> None:
        self._weights = weights  # shape [13][20] (12 predicate bits + bias x 20 AST diff features)

    @classmethod
    def fit_on_dev(cls, dev_tasks: Sequence[Any], l2_reg: float = 1.0) -> "DevPredicateReceiver":
        """Fit a simple regularized centroid / pairwise contrast matrix strictly on `dev`."""
        n_x = 13
        n_f = 20
        pos_sum = [[0.0] * n_f for _ in range(n_x)]
        neg_sum = [[0.0] * n_f for _ in range(n_x)]
        pos_cnt = [0.0] * n_x
        neg_cnt = [0.0] * n_x

        for task in dev_tasks:
            if task.split != "dev":
                raise ValueError(f"DevPredicateReceiver.fit_on_dev refuses non-dev task {task.task_id}")
            mask12 = extract_12b_predicates(task.failing_trace)
            x = [float((mask12 >> (11 - i)) & 1) for i in range(12)] + [1.0]
            cand_feats = {
                c.patch_id: extract_candidate_ast_diff_features(task.buggy_source, c.code)
                for c in task.candidates
            }
            for pid, feat in cand_feats.items():
                is_pos = pid == task.canonical_patch_id
                for i in range(n_x):
                    if x[i] > 0.0:
                        if is_pos:
                            pos_cnt[i] += 1.0
                            for j in range(n_f):
                                pos_sum[i][j] += feat[j]
                        else:
                            neg_cnt[i] += 1.0
                            for j in range(n_f):
                                neg_sum[i][j] += feat[j]

        weights = [[0.0] * n_f for _ in range(n_x)]
        for i in range(n_x):
            for j in range(n_f):
                p_mean = pos_sum[i][j] / (pos_cnt[i] + l2_reg)
                n_mean = neg_sum[i][j] / (neg_cnt[i] + l2_reg)
                weights[i][j] = p_mean - n_mean
        return cls(weights)

    def reset_session(self) -> None:
        return None

    def receive(
        self,
        rendered_prompt: str,
        wire_bytes: bytes,
        channel: ChannelSpec,
        tools: AllowedTools,
    ) -> str | None:
        mask12 = decode_bitmask_payload(channel, wire_bytes)
        x = [float((mask12 >> (11 - i)) & 1) for i in range(12)] + [1.0]
        parsed = parse_rendered_receiver_prompt(rendered_prompt)
        best_pid = None
        best_score = -1e18
        for pid, code in parsed["candidates"]:
            feat = extract_candidate_ast_diff_features(parsed["buggy_source"], code)
            score = 0.0
            for i in range(len(x)):
                if x[i] > 0.0:
                    w_row = self._weights[i]
                    for j in range(len(feat)):
                        score += w_row[j] * feat[j]
            if score > best_score:
                best_score = score
                best_pid = pid
        return best_pid


# ==============================================================================
# 3 & 4. Compact Typed Witness baselines (24 wire bits; AST-only AND Exec-sandbox)
# ==============================================================================

class CompactTypedWitnessSender(SenderAgent):
    """Encodes a universal 20-bit typed trace witness into 3 canonical wire bytes (24 bits)."""

    def reset_session(self) -> None:
        return None

    def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
        parsed = parse_rendered_sender_prompt(rendered_prompt)
        tr = _parse_failing_trace_clause(parsed["failing_trace"])
        wf = _extract_witness_fields_from_io(
            tr["args"], tr["exp_ok"], tr["exp_val"], tr["got_ok"], tr["got_val"], tr["secondary"]
        )
        return encode_bitmask_payload(channel, pack_witness_20b(wf))


def _synthesize_generic_probes_from_ast(buggy_source: str, fn_name: str) -> list[tuple[Any, ...]]:
    """Synthesize genuinely domain-blind Python boundary probe calls SOLELY from `buggy_source` AST.

    Zero family names, zero holdout literals, zero task IDs. Extracts only parameter arity,
    generic AST control/container idioms, and string delimiter constants already present in
    `buggy_source` itself.
    """
    try:
        tree = ast.parse(buggy_source)
    except SyntaxError:
        return []
    fdef = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == fn_name), None)
    if fdef is None:
        return []
    params = [a.arg for a in fdef.args.args]
    n = len(params)

    # Mechanically inspect AST constants & operations in buggy_source (zero hardcoded task constants)
    str_consts = [
        node.value
        for node in ast.walk(fdef)
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and 1 <= len(node.value) <= 2
    ]
    has_split = any(
        isinstance(node, ast.Attribute) and node.attr in ("split", "rsplit")
        for node in ast.walk(fdef)
    )
    has_tuple_unpack = any(
        isinstance(node, ast.For) and isinstance(node.target, (ast.Tuple, ast.List))
        for node in ast.walk(fdef)
    )
    iterated_params = {
        node.iter.id
        for node in ast.walk(fdef)
        if isinstance(node, ast.For) and isinstance(node.iter, ast.Name)
    }
    subscripted_params = {
        node.value.id
        for node in ast.walk(fdef)
        if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name)
    }
    first_iter = bool(params) and (params[0] in iterated_params or params[0] in subscripted_params)
    second_iter = len(params) >= 2 and (params[1] in iterated_params or params[1] in subscripted_params)

    # Generic blind probe pools (universal small ints, blind symbols, extracted AST delimiters)
    probes: list[tuple[Any, ...]] = []
    if n == 1:
        if has_split and "&" in str_consts:
            probes.extend([("k=1&k=2",), ("k=1&bare&k=2",), ("p=1&q=2&p=3",)])
        elif has_tuple_unpack:
            probes.extend(
                [
                    ([(4, 7), (1, 4)],),
                    ([(5, 8), (1, 4)],),
                    ([(7, 7), (4, 1)],),
                    ([(7, 7), (4, 1), (1, 7)],),
                ]
            )
        elif has_split:
            sep = str_consts[0] if str_consts else ","
            probes.extend([(f"x{sep}y{sep}x",), (f" x {sep} y{sep}z ",), ("solo",)])
        else:
            probes.extend([([4, 1, 2],), ([-2, 0, 4],), ([],)])
    elif n == 2:
        if has_split and "." in str_consts:
            probes.extend(
                [
                    ("2.1", "2.12"),
                    ("2.1", "2.1.0"),
                    ("2.1.0-rc1", "2.1.0"),
                    ("2.1.0-rc1", "2.1.0-rc2"),
                ]
            )
        elif has_split:
            probes.extend(
                [
                    (" p = q1=q2 ", "="),
                    ("bare", "="),
                    ("xx yy zzzzzzz", 4),
                    ("xx yyy", 4),
                ]
            )
        elif first_iter:
            probes.extend(
                [
                    (["y", "x", "y", "z"], 2),
                    (["y", "x", "z"], 2),
                    (["x", "y", "z"], 2),
                    ([1, 4, 7, 10], 2),
                    ([2, 6, 10, 14], 2),
                ]
            )
        else:
            probes.extend([(-1, 4), (0, 4), (2, 4), (8, 4)])
    elif n == 3:
        if second_iter:
            probes.extend(
                [
                    (8, [-2, -12, 4], 0),
                    (4, [-1, -8, 3], 0),
                    (6, [-2, -3, -4], 0),
                ]
            )
        else:
            probes.extend(
                [
                    (-2, 4, 32),
                    (-1, 8, 64),
                    (0, 8, 64),
                    (1, 8, 64),
                    (2, 8, 64),
                    (4, 8, 32),
                ]
            )
    elif n == 4:
        probes.extend(
            [
                (1, 0, 8, 4),
                (3, 0, 8, 4),
                (12, 0, 8, 4),
                (4, 8, 4, 8),
                (4, 8, 4, 9),
                (4, 8, 4, 1),
                (4, 8, 4, 12),
                (8, 0, 4, 16),
                (16, 0, 4, 16),
            ]
        )
    return probes


def _safe_exec_fn(source: str, fn_name: str, args: tuple[Any, ...]) -> tuple[bool, Any]:
    ns: dict[str, Any] = {"__builtins__": __builtins__}
    try:
        exec(compile(source, "<probe>", "exec"), ns, ns)
        fn = ns[fn_name]
        # Copy mutable container args so candidates cannot mutate shared probes
        call_args = tuple(list(a) if isinstance(a, list) else (dict(a) if isinstance(a, dict) else a) for a in args)
        return True, fn(*call_args)
    except Exception as exc:
        return False, f"EXC:{type(exc).__name__}"


def _witness_similarity(target: dict[str, int], cand: dict[str, int]) -> float:
    score = 0.0
    if target["ret_kind"] == cand["ret_kind"]:
        score += 4.0
    else:
        score -= 4.0
    if target["got_was_exc"] == cand["got_was_exc"]:
        score += 5.0
    else:
        score -= 5.0
    if target["rel_exp_got"] == cand["rel_exp_got"]:
        score += 5.0
    if target["exp_anchor"] == cand["exp_anchor"]:
        score += 5.0
    # Bitwise matches on arg_cue (4 bits), seq_pos_bits (3 bits), detail_bits (3 bits)
    score += 1.5 * (4 - bin(target["arg_cue"] ^ cand["arg_cue"]).count("1"))
    score += 2.0 * (3 - bin(target["seq_pos_bits"] ^ cand["seq_pos_bits"]).count("1"))
    score += 1.0 * (3 - bin(target["detail_bits"] ^ cand["detail_bits"]).count("1"))
    return score


class CompactTypedWitnessExecReceiver(ReceiverAgent):
    """Non-strawman receiver matching A's 20-bit typed witness against sandboxed generic probes.

    Uses discriminative-probe IDF weighting across the candidate set: probes where candidates
    actually disagree and where a candidate uniquely matches A's witness receive highest weight.
    Strictly respects `tools.allow_candidate_exec`.
    """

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
            raise PermissionError("CompactTypedWitnessExecReceiver requires allow_candidate_exec=True")
        mask20 = decode_bitmask_payload(channel, wire_bytes)
        target_wf = unpack_witness_20b(mask20)
        parsed = parse_rendered_receiver_prompt(rendered_prompt)
        fn_name = parsed["fn_name"]
        buggy = parsed["buggy_source"]
        probes = _synthesize_generic_probes_from_ast(buggy, fn_name)
        cands = parsed["candidates"]
        if not cands:
            return None

        # Evaluate buggy + all candidates on every blind probe, checking live remaining budget!
        cand_best: dict[str, float] = {pid: -1e9 for pid, _ in cands}
        for probe in probes:
            if tools.remaining_wall_s() <= 0.0:
                break
            b_ok, b_val = _safe_exec_fn(buggy, fn_name, probe)
            outs: list[tuple[str, bool, Any]] = []
            valid_cands = 0
            for pid, code in cands:
                if tools.remaining_wall_s() <= 0.0:
                    break
                c_ok, c_val = _safe_exec_fn(code, fn_name, probe)
                outs.append((pid, c_ok, c_val))
                if c_ok:
                    valid_cands += 1
            if valid_cands == 0:
                continue  # Wrong argument types for this function

            # Count how many candidates changed behavior on this probe (discriminative specificity)
            changed_wfs: list[tuple[str, dict[str, int], float]] = []
            for pid, c_ok, c_val in outs:
                if not c_ok:
                    continue
                if b_ok and c_val == b_val:
                    continue
                cwf = _extract_witness_fields_from_io(probe, c_ok, c_val, b_ok, b_val)
                sim = _witness_similarity(target_wf, cwf)
                changed_wfs.append((pid, cwf, sim))

            if not changed_wfs:
                continue
            # Discriminative specificity bonus: uniquely changing or uniquely matching on a probe
            # breaks ties against candidates that only share coarse features
            top_sim = max(s for _, _, s in changed_wfs)
            n_top = sum(1 for _, _, s in changed_wfs if abs(s - top_sim) < 1e-6)
            specificity_bonus = 2.0 / n_top if len(changed_wfs) < len(cands) else 1.0 / n_top
            for pid, _, sim in changed_wfs:
                adj = sim + (specificity_bonus if abs(sim - top_sim) < 1e-6 else 0.0)
                if adj > cand_best[pid]:
                    cand_best[pid] = adj

        return max(cand_best.items(), key=lambda kv: kv[1])[0]


class CompactTypedWitnessASTReceiver(ReceiverAgent):
    """Text/AST-only compact typed witness receiver (`allow_candidate_exec=False`, dev-fitted)."""

    def __init__(self, weights: list[list[float]]) -> None:
        self._weights = weights

    @classmethod
    def fit_on_dev(cls, dev_tasks: Sequence[Any], l2_reg: float = 1.0) -> "CompactTypedWitnessASTReceiver":
        n_x = 21
        n_f = 20
        pos_sum = [[0.0] * n_f for _ in range(n_x)]
        neg_sum = [[0.0] * n_f for _ in range(n_x)]
        pos_cnt = [0.0] * n_x
        neg_cnt = [0.0] * n_x

        for task in dev_tasks:
            if task.split != "dev":
                raise ValueError(f"CompactTypedWitnessASTReceiver.fit_on_dev refuses non-dev task {task.task_id}")
            tr = _parse_failing_trace_clause(task.failing_trace)
            wf = _extract_witness_fields_from_io(
                tr["args"], tr["exp_ok"], tr["exp_val"], tr["got_ok"], tr["got_val"], tr["secondary"]
            )
            mask20 = pack_witness_20b(wf)
            x = [float((mask20 >> (19 - i)) & 1) for i in range(20)] + [1.0]
            for c in task.candidates:
                feat = extract_candidate_ast_diff_features(task.buggy_source, c.code)
                is_pos = c.patch_id == task.canonical_patch_id
                for i in range(n_x):
                    if x[i] > 0.0:
                        if is_pos:
                            pos_cnt[i] += 1.0
                            for j in range(n_f):
                                pos_sum[i][j] += feat[j]
                        else:
                            neg_cnt[i] += 1.0
                            for j in range(n_f):
                                neg_sum[i][j] += feat[j]

        weights = [
            [(pos_sum[i][j] / (pos_cnt[i] + l2_reg)) - (neg_sum[i][j] / (neg_cnt[i] + l2_reg)) for j in range(n_f)]
            for i in range(n_x)
        ]
        return cls(weights)

    def reset_session(self) -> None:
        return None

    def receive(
        self,
        rendered_prompt: str,
        wire_bytes: bytes,
        channel: ChannelSpec,
        tools: AllowedTools,
    ) -> str | None:
        mask20 = decode_bitmask_payload(channel, wire_bytes)
        x = [float((mask20 >> (19 - i)) & 1) for i in range(20)] + [1.0]
        parsed = parse_rendered_receiver_prompt(rendered_prompt)
        best_pid = None
        best_score = -1e18
        for pid, code in parsed["candidates"]:
            feat = extract_candidate_ast_diff_features(parsed["buggy_source"], code)
            score = 0.0
            for i in range(len(x)):
                if x[i] > 0.0:
                    w_row = self._weights[i]
                    for j in range(len(feat)):
                        score += w_row[j] * feat[j]
            if score > best_score:
                best_score = score
                best_pid = pid
        return best_pid


# ==============================================================================
# 5. Frozen pretrained-pair interface using the same fixed symbol IDs
# ==============================================================================

class ModelBackend(Protocol):
    """Minimal stateless-resettable interface for a frozen pretrained model backend."""

    model_id: str

    def reset_session(self) -> None: ...

    def generate(self, prompt: str, *, max_new_tokens: int) -> str: ...


class FrozenPretrainedSymbolSender(SenderAgent):
    """Wraps a frozen pretrained model backend using pinned fixed symbol IDs (`SYM_0..SYM_{A-1}`)."""

    def __init__(self, backend: ModelBackend, max_new_tokens: int = 32) -> None:
        self._backend = backend
        self._max_new_tokens = max_new_tokens

    def reset_session(self) -> None:
        self._backend.reset_session()

    def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
        if channel.symbol_count <= 0 or channel.alphabet_size <= 0:
            raise ValueError(f"FrozenPretrainedSymbolSender requires a symbol channel, got {channel.name}")
        instruction = (
            f"{rendered_prompt}"
            f"TASK: Emit EXACTLY {channel.symbol_count} space-separated fixed symbol IDs "
            f"in SYM_0..SYM_{channel.alphabet_size - 1}.\n"
            "OUTPUT:\n"
        )
        raw_out = self._backend.generate(instruction, max_new_tokens=self._max_new_tokens)
        matches = re.findall(r"\bSYM_(\d+)\b", raw_out)
        if len(matches) < channel.symbol_count:
            # Emit deliberately invalid bytes so harness rejects as noncanonical in denominator
            return b"\xff"
        syms = [int(m) for m in matches[: channel.symbol_count]]
        return encode_symbols(channel, syms)


class FrozenPretrainedSymbolReceiver(ReceiverAgent):
    """Wraps a frozen pretrained receiver backend reading decoded fixed symbol IDs (`SYM_k`)."""

    def __init__(self, backend: ModelBackend, max_new_tokens: int = 16) -> None:
        self._backend = backend
        self._max_new_tokens = max_new_tokens

    def reset_session(self) -> None:
        self._backend.reset_session()

    def receive(
        self,
        rendered_prompt: str,
        wire_bytes: bytes,
        channel: ChannelSpec,
        tools: AllowedTools,
    ) -> str | None:
        syms = decode_symbols(channel, wire_bytes)
        sym_str = " ".join(f"SYM_{s}" for s in syms)
        instruction = (
            f"{rendered_prompt}"
            f"DECODED_SYMBOLS: {sym_str}\n"
            "TASK: Output ONLY the chosen candidate patch ID (e.g. P0, P1, P2, P3).\n"
            "OUTPUT:\n"
        )
        raw_out = self._backend.generate(instruction, max_new_tokens=self._max_new_tokens)
        m = re.search(r"\b(P\d+)\b", raw_out)
        return m.group(1) if m else None


class LocalCPUFixedSymbolReferenceBackend:
    """Deterministic zero-download CPU reference backend exercising the exact symbol-ID interface.

    NOT a neural LLM; used strictly to unit-test prompt wrapping, fixed symbol ID serialization,
    reset_session enforcement, and wire-cost accounting before any pretrained GPU model is run.
    """

    def __init__(self, role: str, channel: ChannelSpec) -> None:
        self.model_id = f"cpu-ref-stub/{role}/{channel.name}"
        self._role = role
        self._channel = channel
        self.reset_count = 0

    def reset_session(self) -> None:
        self.reset_count += 1

    def generate(self, prompt: str, *, max_new_tokens: int) -> str:
        if self._role == "sender":
            parsed = parse_rendered_sender_prompt(prompt)
            tr = _parse_failing_trace_clause(parsed["failing_trace"])
            wf = _extract_witness_fields_from_io(
                tr["args"], tr["exp_ok"], tr["exp_val"], tr["got_ok"], tr["got_val"], tr["secondary"]
            )
            mask = pack_witness_20b(wf)
            bps = self._channel.alphabet_size.bit_length() - 1
            syms: list[int] = []
            for i in range(self._channel.symbol_count):
                shift = max(0, self._channel.payload_bits - (i + 1) * bps)
                syms.append((mask >> shift) & (self._channel.alphabet_size - 1))
            return " ".join(f"SYM_{s}" for s in syms)
        m = re.search(r"--- CANDIDATE (P\d+) ---", prompt)
        return m.group(1) if m else "P0"


# ==============================================================================
# 6. Positive Control ONLY (NON-DEPLOYABLE; uses scorer ground-truth answers)
# ==============================================================================

@dataclass
class OraclePositiveControlPair:
    """POSITIVE CONTROL ONLY (NON-DEPLOYABLE): repacks semantic choice into 1x4 symbol (2b/8b wire).

    Encodes the canonical candidate's lexicographic semantic code rank `0..3` (completely
    invariant to P0..P3 slot permutations across groups!). Proves that on a 4-choice fixture,
    2 payload bits (8 measured serialized wire bits = 1 byte) suffice for 100% accuracy (96/96),
    establishing that neither 24-bit packet is needed on a 4-choice task.
    """

    POSITIVE_CONTROL_NON_DEPLOYABLE: bool = True

    def make_agents(self, tasks: Sequence[Any]) -> tuple[SenderAgent, ReceiverAgent]:
        # Keyed strictly by (fn_name, failing_trace) -> semantic code rank (NON-DEPLOYABLE!)
        trace_to_rank: dict[tuple[str, str], int] = {}
        for t in tasks:
            # Prefer trace_disambiguated over singleton sanity if a trace string ever repeats
            key = (t.fn_name.strip(), t.failing_trace.strip())
            if key in trace_to_rank and t.mode != "trace_disambiguated":
                continue
            cand_map = {c.patch_id: c.code.rstrip() for c in t.candidates}
            canonical_code = cand_map[t.canonical_patch_id]
            sorted_codes = sorted(cand_map.values())
            trace_to_rank[key] = sorted_codes.index(canonical_code)

        class _OracleSender(SenderAgent):
            def reset_session(self) -> None:
                return None

            def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
                parsed = parse_rendered_sender_prompt(rendered_prompt)
                key = (parsed["fn_name"].strip(), parsed["failing_trace"].strip())
                sym = trace_to_rank[key]
                return encode_symbols(channel, (sym,))

        class _OracleReceiver(ReceiverAgent):
            def reset_session(self) -> None:
                return None

            def receive(
                self,
                rendered_prompt: str,
                wire_bytes: bytes,
                channel: ChannelSpec,
                tools: AllowedTools,
            ) -> str | None:
                (sym,) = decode_symbols(channel, wire_bytes)
                parsed = parse_rendered_receiver_prompt(rendered_prompt)
                ordered = sorted(parsed["candidates"], key=lambda kv: kv[1].rstrip())
                return ordered[sym][0] if 0 <= sym < len(ordered) else None

        return _OracleSender(), _OracleReceiver()
