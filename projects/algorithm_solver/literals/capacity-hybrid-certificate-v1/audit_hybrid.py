#!/usr/bin/env python3
"""Exhaustive tiny-corpus soundness audit, brute-force leaf checker, and positive control for hybrid.py.

Implements PREREGISTRATION.md (`audit_hybrid.py`, Prediction P10):
  1. Generators matching capacity-ladder-v1/audit_ladder.py across seeds 1, 2, and fresh seed 3,
     PLUS a dedicated `squares` family containing eligible pairs `(s, ss)` so parallel defect
     vectors `phi(ss) = (1 + base^|s|) * phi(s)` occur.
  2. Exact exhaustive minimum from `../capacity-complexity-v1/evaluate.py` under rule W2.
  3. Every emitted `bits-hybrid-certificate/v1` is independently verified by zero-shared-code
     `verify_independent.py`, and its bound must be <= exact minimum.
  4. On every corpus with |E| <= 18, EVERY emitted L0 and L1 leaf claim is checked by brute force:
     every subset D subseteq E with |D| <= T that spells all forced blocks is checked to verify
     none lies in C_T(Phi, j) (i.e., Phi subseteq Phi(D) and dim Phi(D) <= dim Phi + j).
  5. Positive control: runs the tempting-but-UNSOUND variant (`unsound_count_leaf_mode=True`,
     which treats 'k extra defect dimensions' as 'at most k entries outside E(Phi)') and REQUIRES
     the audit to catch it at least once as either a wrong bound (> minimum) or a brute-force-
     refuted leaf.

Usage:
    python3 -B audit_hybrid.py [--seeds 1,2,3] [--max-level 3] [--report out.json]
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import itertools
import json
import os
import random
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import baseline_common as bc  # noqa: E402
import hybrid  # noqa: E402
import subspace_diagnostic as sd  # noqa: E402
import verify_independent as vi  # noqa: E402


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


exhaustive = _load_module("cx_evaluate", ROOT / "capacity-complexity-v1" / "evaluate.py")

GADGETS = (
    ["axby", "byax", "aybx", "bxay"],
    ["ax", "ay", "bx", "by"],
    ["abd", "abe", "fbd"],
    ["pxqy", "qypx", "pyqx", "qxpy"],
)


def _rename(words: list[str], shift: int) -> list[str]:
    return ["".join(chr(ord(c) + shift) if c.isalpha() else c for c in w) for w in words]


def generate_corpora(seed: int):
    rng = random.Random(seed)
    for _ in range(600):
        a = rng.choice(["ab", "abc", "abcd", "abcde", "abcdef"])
        yield "random", sorted({"".join(rng.choice(a) for _ in range(rng.randint(2, 7))) for _ in range(rng.randint(2, 5))})
    for _ in range(1200):
        a = "abcdefghij"[: rng.randint(4, 10)]
        blocks = ["".join(rng.choice(a) for _ in range(rng.randint(1, 4))) for _ in range(rng.randint(2, 5))]
        yield "blocks", sorted({"".join(rng.choice(blocks) for _ in range(rng.randint(1, 3))) + rng.choice(["", rng.choice(a)]) for _ in range(rng.randint(2, 6))})
    for _ in range(900):
        a, rare = "abcd", "XYZW"
        frags = ["".join(rng.choice(a + rare[: rng.randint(1, 4)]) for _ in range(rng.randint(2, 5))) for _ in range(rng.randint(1, 3))]
        yield "rare", sorted({rng.choice(["", rng.choice(a)]) + rng.choice(frags) + "".join(rng.choice(a) for _ in range(rng.randint(0, 2))) + rng.choice(["", rng.choice(frags)]) for _ in range(rng.randint(2, 6))})
    for _ in range(800):
        a = "abcdefpqxy"
        base = rng.choice([["abd", "abe", "fbd"], ["axby", "byax", "aybx", "bxay"], ["abd", "abpxqy", "qypxbd", "abpyqx", "qxpybd"], ["aaa", "aab"]])
        out = set(base)
        for _ in range(rng.randint(0, 3)):
            w = list(rng.choice(base))
            i = rng.randrange(len(w))
            op = rng.choice("smd")
            if op == "s":
                w[i] = rng.choice(a)
            elif op == "m" and len(w) > 2:
                del w[i]
            else:
                w.insert(i, rng.choice(a))
            out.add("".join(w))
        yield "mutated", sorted(out)
    for _ in range(400):
        n = rng.randint(3, 5)
        edges = {tuple(sorted(rng.sample(range(n), 2))) for _ in range(rng.randint(2, 5))}
        words = ["ABCDE"[u] + "abcdefg"[i] + "ABCDE"[v] for i, (u, v) in enumerate(sorted(edges))]
        yield "graph", sorted({w + t for w in words for t in "12"})
    for _ in range(500):
        parts, out = rng.randint(2, 3), set()
        for k in range(parts):
            words = _rename(rng.choice(GADGETS), 0)
            words = ["".join(chr(ord("a") + (ord(c) - ord("a")) % 26) for c in w) for w in words]
            words = ["".join(c.upper() if k == 1 else (c if k == 0 else chr(ord("0") + (ord(c) - ord("a")) % 10)) for c in w) for w in words]
            out.update(words)
        out_l = sorted(out)
        for _ in range(rng.randint(0, 2)):
            i, j = rng.randrange(len(out_l)), rng.randrange(len(out_l))
            if i != j and rng.random() < 0.5:
                out_l.append(out_l[i] + out_l[j])
        yield "unions", sorted(set(out_l))
    # Dedicated `squares` family: deliberate eligible pairs (s, ss) producing parallel defect vectors
    # phi(ss) = (1 + base^|s|) * phi(s) so one extra defect dimension carries >= 2 entries!
    base_squares = [
        ["xyxy1", "xyxy2", "xy3", "xy4", "x5", "y6"],
        ["abab1", "abab2", "ab3", "ab4", "pababq", "pabq"],
        ["uvuvA", "uvuvB", "uvC", "uvD", "uuvvA", "uuvvB"],
        ["pq1", "pq2", "pqpq1", "pqpq2", "pqpqpq3", "pqpqpq4"],
        ["aabb1", "aabb2", "ab1", "ab2", "abab1", "abab2"],
    ]
    for g in base_squares:
        yield "squares", sorted(set(g))
    for _ in range(400):
        s = "".join(rng.choice("abxy") for _ in range(rng.randint(2, 3)))
        ss = s + s
        tags = ["1", "2", "3", "4", "p", "q"]
        chosen_tags = rng.sample(tags, 4)
        progs = {
            s + chosen_tags[0],
            s + chosen_tags[1],
            ss + chosen_tags[2],
            ss + chosen_tags[3],
        }
        if rng.random() < 0.6:
            extra = "".join(rng.choice("cdz") for _ in range(2))
            progs.add(extra + s)
            progs.add(extra + ss)
        yield "squares", sorted(progs)


def _space_contains(big: tuple[tuple[int, ...], ...], sub: tuple[tuple[int, ...], ...], prime: int) -> bool:
    return all(vi.in_space(big, row, prime) for row in sub)


def brute_force_check_leaf(
    programs: list[str],
    tokens: list[str],
    prime: int,
    base: int,
    kernel: list[list[int]],
    letters: list[str],
    leaf: dict[str, Any],
) -> tuple[bool, list[str] | None]:
    """Exhaustively enumerate ALL D subseteq tokens with |D| <= T spelling all programs.
    Returns (leaf_holds, counterexample_D_or_None)."""
    T = int(leaf["T"])
    spare = int(leaf["spare"])
    space = vi.rref_rows(leaf["space"], prime)
    dim_space = len(space)
    col = {c: i for i, c in enumerate(letters)}
    d = len(kernel)
    phi_char = {c: tuple(row[col[c]] % prime for row in kernel) for c in letters}

    phi_tok: dict[str, tuple[int, ...]] = {}
    for tok in tokens:
        acc = [0] * d
        w = 1
        for ch in tok:
            pc = phi_char[ch]
            for idx in range(d):
                if pc[idx]:
                    acc[idx] = (acc[idx] + w * pc[idx]) % prime
            w = (w * base) % prime
        phi_tok[tok] = tuple(acc)

    blocks = bc.forced_blocks_w2(programs)
    for size in range(1, min(T, len(tokens)) + 1):
        for comb in itertools.combinations(tokens, size):
            if not bc.dictionary_spells_blocks(blocks, list(comb)):
                continue
            phi_d = vi.rref_rows([list(phi_tok[t]) for t in comb], prime)
            if len(phi_d) <= dim_space + spare and _space_contains(phi_d, space, prime):
                return False, list(comb)
    return True, None


def run_audit(seeds: list[int], max_level: int = 3, brute_force_cap: int = 18) -> dict[str, Any]:
    t0 = time.perf_counter()
    seen: set[tuple[str, ...]] = set()
    sound_checks = 0
    sound_certs_verified = 0
    sound_brute_leaves_checked = 0
    sound_unsound: list[dict[str, Any]] = []
    leaf_kind_counts: collections.Counter[str] = collections.Counter()
    family_counts: collections.Counter[str] = collections.Counter()

    pos_control_tested = 0
    pos_control_catches: list[dict[str, Any]] = []

    for seed in seeds:
        for family, programs in generate_corpora(seed):
            if len(programs) < 2 or any(len(p) < 2 for p in programs):
                continue
            key = tuple(programs)
            if key in seen:
                continue
            seen.add(key)

            tokens = exhaustive.eligible(programs, "W2")
            minimum = exhaustive.minimum(programs, tokens)[0]
            if minimum is None:
                continue

            pre = bc.preprocess_corpus(programs)
            ctx = sd.build_shared_defect_context(programs)
            res = hybrid.solve_hybrid_certificate(
                programs,
                pre=pre,
                ctx=ctx,
                max_level=max_level,
                leaf_dual_s=0.25,
                time_budget_s=5.0,
            )
            sound_checks += 1
            family_counts[family] += 1

            lb = res["certified_lower_bound"]
            if lb > minimum:
                sound_unsound.append({"kind": "bound_exceeds_min", "family": family, "programs": programs, "lb": lb, "min": minimum})
                continue

            cert = res.get("certificate")
            if cert is not None:
                try:
                    v = vi.verify_certificate(programs, cert)
                    if v["certified_lower_bound"] != lb or v["certified_lower_bound"] > minimum:
                        sound_unsound.append({"kind": "verifier_mismatch", "family": family, "programs": programs, "v": v, "lb": lb, "min": minimum})
                        continue
                    sound_certs_verified += 1
                    for lk in res.get("leaf_kinds_used", []):
                        leaf_kind_counts[lk] += 1
                except Exception as exc:
                    sound_unsound.append({"kind": "verifier_rejected", "family": family, "programs": programs, "err": str(exc)})
                    continue

                # Exhaustive brute-force verification of every L0 / L1 leaf on |E| <= 18
                if len(tokens) <= brute_force_cap and res.get("audit_leaves"):
                    for leaf in res["audit_leaves"]:
                        if leaf["kind"] in ("L0", "L1"):
                            ok, cex = brute_force_check_leaf(
                                programs, tokens, cert["prime"], cert["base"], cert["kernel"], cert["letters"], leaf
                            )
                            sound_brute_leaves_checked += 1
                            if not ok:
                                sound_unsound.append({"kind": "brute_force_leaf_refuted", "family": family, "programs": programs, "leaf": leaf, "counterexample": cex})

            # Verify any returned dictionary
            d = res.get("dictionary")
            if d is not None:
                try:
                    dsz = vi.verify_dictionary_w2(programs, d)
                    if dsz < minimum:
                        sound_unsound.append({"kind": "dict_below_min", "family": family, "programs": programs, "d": d, "min": minimum})
                except Exception as exc:
                    sound_unsound.append({"kind": "illegal_dict", "family": family, "programs": programs, "err": str(exc)})

            # Also exercise L1 leaves explicitly on tiny non-saturated corpora (max_depth=0, q_max=0)
            # so L1's O4 union recomputation & brute-force soundness are directly audited!
            if not ctx["saturated"] and len(tokens) <= brute_force_cap and minimum > pre["rank"]:
                l1_res = hybrid.solve_hybrid_certificate(
                    programs,
                    pre=pre,
                    ctx=ctx,
                    max_level=min(max_level, 2),
                    max_depth=0,
                    q_max=0,
                    leaf_dual_s=0.2,
                    time_budget_s=2.0,
                )
                l1_cert = l1_res.get("certificate")
                if l1_cert is not None:
                    try:
                        v1 = vi.verify_certificate(programs, l1_cert)
                        if v1["certified_lower_bound"] != l1_res["certified_lower_bound"] or v1["certified_lower_bound"] > minimum:
                            sound_unsound.append({"kind": "l1_verifier_mismatch", "family": family, "programs": programs, "v": v1, "min": minimum})
                        else:
                            sound_certs_verified += 1
                            for lk in l1_res.get("leaf_kinds_used", []):
                                leaf_kind_counts[lk] += 1
                    except Exception as exc:
                        sound_unsound.append({"kind": "l1_verifier_rejected", "family": family, "programs": programs, "err": str(exc)})
                    for leaf in l1_res.get("audit_leaves", []):
                        if leaf["kind"] in ("L0", "L1"):
                            ok, cex = brute_force_check_leaf(
                                programs, tokens, l1_cert["prime"], l1_cert["base"], l1_cert["kernel"], l1_cert["letters"], leaf
                            )
                            sound_brute_leaves_checked += 1
                            if not ok:
                                sound_unsound.append({"kind": "l1_brute_force_leaf_refuted", "family": family, "programs": programs, "leaf": leaf, "counterexample": cex})

            # Positive control: run the UNSOUND variant on squares + non-saturated small corpora
            if (family == "squares" or (not ctx["saturated"] and len(tokens) <= brute_force_cap and minimum > pre["rank"])) and len(pos_control_catches) < 10:
                pos_control_tested += 1
                bad_res = hybrid.solve_hybrid_certificate(
                    programs,
                    pre=pre,
                    ctx=ctx,
                    max_level=min(max_level, 2),
                    leaf_dual_s=0.15,
                    time_budget_s=2.0,
                    unsound_count_leaf_mode=True,
                )
                if bad_res["certified_lower_bound"] > minimum:
                    pos_control_catches.append(
                        {
                            "catch_type": "wrong_bound",
                            "family": family,
                            "programs": programs,
                            "unsound_lb": bad_res["certified_lower_bound"],
                            "true_min": minimum,
                        }
                    )
                elif len(tokens) <= brute_force_cap and bad_res.get("audit_leaves") and bad_res.get("certificate"):
                    bcert = bad_res["certificate"]
                    for leaf in bad_res["audit_leaves"]:
                        if leaf["kind"] == "UNSOUND_COUNT_CAP":
                            ok, cex = brute_force_check_leaf(
                                programs, tokens, bcert["prime"], bcert["base"], bcert["kernel"], bcert["letters"], leaf
                            )
                            if not ok:
                                pos_control_catches.append(
                                    {
                                        "catch_type": "brute_force_leaf_refuted",
                                        "family": family,
                                        "programs": programs,
                                        "leaf": leaf,
                                        "counterexample": cex,
                                    }
                                )
                                break

    # Explicit deterministic squares positive-control witness if random sweep didn't hit a count-cap catch
    if not pos_control_catches:
        # Constructed witness where s='ab' and ss='abab' are both eligible, parallel in F_p^d,
        # and the optimal dictionary uses BOTH s and ss (2 outside entries for 1 extra defect dim!)
        gadget = ["xab1", "yab2", "xabab3", "yabab4", "x1", "y2", "x3", "y4"]
        tokens = exhaustive.eligible(gadget, "W2")
        minimum = exhaustive.minimum(gadget, tokens)[0]
        pre = bc.preprocess_corpus(gadget)
        ctx = sd.build_shared_defect_context(gadget)
        pos_control_tested += 1
        bad_res = hybrid.solve_hybrid_certificate(
            gadget,
            pre=pre,
            ctx=ctx,
            max_level=2,
            leaf_dual_s=0.2,
            time_budget_s=2.0,
            unsound_count_leaf_mode=True,
        )
        if minimum is not None and bad_res["certified_lower_bound"] > minimum:
            pos_control_catches.append(
                {
                    "catch_type": "wrong_bound",
                    "family": "squares_constructed",
                    "programs": gadget,
                    "unsound_lb": bad_res["certified_lower_bound"],
                    "true_min": minimum,
                }
            )
        elif bad_res.get("audit_leaves") and bad_res.get("certificate"):
            bcert = bad_res["certificate"]
            for leaf in bad_res["audit_leaves"]:
                if leaf["kind"] == "UNSOUND_COUNT_CAP":
                    ok, cex = brute_force_check_leaf(
                        gadget, tokens, bcert["prime"], bcert["base"], bcert["kernel"], bcert["letters"], leaf
                    )
                    if not ok:
                        pos_control_catches.append(
                            {
                                "catch_type": "brute_force_leaf_refuted",
                                "family": "squares_constructed",
                                "programs": gadget,
                                "leaf": leaf,
                                "counterexample": cex,
                            }
                        )
                        break

    elapsed = round(time.perf_counter() - t0, 2)
    return {
        "schema": "bits-hybrid-audit-v1",
        "seeds": seeds,
        "max_level": max_level,
        "brute_force_eligible_cap": brute_force_cap,
        "elapsed_seconds": elapsed,
        "sound_checks": sound_checks,
        "sound_certs_verified": sound_certs_verified,
        "sound_brute_leaves_checked": sound_brute_leaves_checked,
        "sound_unsound_count": len(sound_unsound),
        "sound_unsound_examples": sound_unsound[:5],
        "leaf_kind_counts": dict(leaf_kind_counts),
        "family_counts": dict(family_counts),
        "positive_control_tested": pos_control_tested,
        "positive_control_catches_count": len(pos_control_catches),
        "positive_control_catches_examples": pos_control_catches[:3],
        "passed": (len(sound_unsound) == 0 and len(pos_control_catches) >= 1 and sound_checks >= 10_000),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", default="1,2,3", help="Comma-separated RNG seeds (default: 1,2,3)")
    parser.add_argument("--max-level", type=int, default=3)
    parser.add_argument("--report", type=Path, default=None)
    args = parser.parse_args()
    seeds = [int(x.strip()) for x in args.seeds.split(",") if x.strip()]
    summary = run_audit(seeds, max_level=args.max_level)
    if args.report is not None:
        args.report.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0 if (summary["sound_unsound_count"] == 0 and summary["positive_control_catches_count"] >= 1) else 1


if __name__ == "__main__":
    raise SystemExit(main())
