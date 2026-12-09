#!/usr/bin/env python3
"""Independent check of one Six-Bit answer, using the zero-shared-code v1 verifiers only.

    python3 -B check_sixbit.py QUESTION.json OUT_DIR      -> prints {"accepted": bool, ...}

no + Peel certificate    -> sixbit-peel-v1/verify_peel.py (enforce_caps=True), lower bound > K
no + hybrid or ladder certificate -> capacity-hybrid-certificate-v1/verify_independent.py, lower bound > K (cap only)
no + block rank          -> forced-block rank recomputed by verify_independent.py helpers in both fields; K < rank
yes + dictionary         -> verify_independent.verify_dictionary_w2 with the rule's eligible set; size <= K
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIT = HERE.parents[1] / "algorithm_solver/literals"
sys.path.insert(0, str(LIT / "sixbit-peel-v1"))
sys.path.insert(0, str(LIT / "capacity-hybrid-certificate-v1"))
import verify_independent as VI  # noqa: E402

FIELDS = ((1_000_000_007, 2), (998_244_353, 3))


def rank_in(programs, prime, base):
    letters = sorted(set("".join(programs)))
    col = {c: i for i, c in enumerate(letters)}
    rows = []
    for blk in VI.compute_forced_blocks_w2(programs):
        v, w = [0] * len(letters), 1
        for ch in blk:
            v[col[ch]] = (v[col[ch]] + w) % prime
            w = w * base % prime
        rows.append(v)
    return len(VI.rref_rows(rows, prime))


def check_dictionary(programs, d, rule):
    """W2 legality entry by entry, then exact spelling of every program."""
    if not isinstance(d, list) or len(set(d)) != len(d) or not all(isinstance(t, str) and t for t in d):
        raise ValueError("dictionary must be distinct non-empty strings")
    whole = set(programs)
    for t in d:
        if t in whole:
            raise ValueError(f"whole program as entry: {t[:40]!r}")
        if rule == "W2_cap160" and len(t.encode("utf-8")) > VI.MAX_BYTES_W2:
            raise ValueError("entry over the 160-byte cap")
        if len(t) > 1 and sum(1 for p in programs if t in p) < 2:
            raise ValueError(f"multi-character entry in fewer than two files: {t[:40]!r}")
        if len(t) == 1 and not any(t in p for p in programs):
            raise ValueError("unused single character")
    from collections import defaultdict
    by_first = defaultdict(list)
    for t in d:
        by_first[t[0]].append(t)
    for i, p in enumerate(programs):
        if not VI.spells_text(p, by_first):
            raise ValueError(f"dictionary does not spell program {i}")
    return True


def main():
    q = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out = Path(sys.argv[2])
    ans = json.loads((out / "answer.json").read_text())
    programs, rule, K = q["programs"], q["rule"], q["budget"]
    t0 = time.perf_counter()
    res = {"answer": ans.get("answer"), "evidence": ans.get("evidence"), "accepted": False}
    try:
        if ans.get("answer") == "no":
            cert = json.loads((out / "certificate.json").read_text())
            if ans["evidence"] == "block_rank":
                r = max(rank_in(programs, p, b) for p, b in FIELDS)
                res.update(accepted=K < r, lower_bound=r)
            elif ans["evidence"] == "peel":
                from verify_peel import verify_peel_certificate
                vr = verify_peel_certificate(programs, cert, expected_rule=rule, enforce_caps=True)
                res.update(accepted=bool(vr.get("valid") and vr.get("certified_lower_bound", 0) > K),
                           lower_bound=vr.get("certified_lower_bound"))
            elif ans["evidence"] in ("hybrid", "ladder") and rule == "W2_cap160":
                vr = VI.verify_certificate(programs, cert, enforce_caps=True)
                res.update(accepted=bool(vr.get("valid") and vr.get("certified_lower_bound", 0) > K),
                           lower_bound=vr.get("certified_lower_bound"))
            res["proof_bytes"] = (out / "certificate.json").stat().st_size
        elif ans.get("answer") == "yes":
            d = json.loads((out / "dictionary.json").read_text())
            res.update(accepted=check_dictionary(programs, d, rule) and len(d) <= K, dictionary_len=len(d))
    except Exception as exc:
        res.update(accepted=False, error=repr(exc)[:300])
    res["check_s"] = round(time.perf_counter() - t0, 3)
    print(json.dumps(res))


if __name__ == "__main__":
    main()
