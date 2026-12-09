#!/usr/bin/env python3
"""Six-Bit arm for one budget question: is there an eligible dictionary of at most K entries?

Runs inside the shared limits wrapper (limits.py). Uses the frozen v1 solvers unchanged:
  * block rank (K < r): the answer is no, certified by the rank itself;
  * Peel (sixbit-peel-v1/peel_solver.py) at level K - r for an impossibility certificate;
  * the deficit ladder (capacity-ladder-v1/ladder.py) for a dictionary of at most K entries and, under
    the cap, a defect-tree certificate;
  * the hybrid solver (capacity-hybrid-certificate-v1/hybrid.py) for a dictionary, and under the
    160-byte cap also for an impossibility certificate. A capped-legal dictionary is also legal with
    no cap, so the hybrid's dictionary is used under both rules; its capped proofs are used only
    under the cap.
Config (the arm's four tuning options, PROTOCOL.md §5): order and share of time between Peel and hybrid.

    python3 -B sixbit_arm.py QUESTION.json OUT_DIR --wall S --config peel50|hybrid50|peel25|peel75

QUESTION.json: {"programs": [...], "rule": "W2_cap160"|"W2_uncapped", "budget": K}
Writes OUT_DIR/answer.json and, if any, OUT_DIR/certificate.json or OUT_DIR/dictionary.json.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIT = HERE.parents[1] / "algorithm_solver/literals"
sys.path.insert(0, str(LIT / "sixbit-peel-v1"))
sys.path.insert(0, str(LIT / "capacity-hybrid-certificate-v1"))

# (step order, share of the total time for the first step); later steps split what is left equally,
# the last one taking the remainder.
CONFIGS = {"peel50": (("peel", "ladder", "hybrid"), 0.5), "peel25": (("peel", "ladder", "hybrid"), 0.25),
           "peel75": (("peel", "ladder", "hybrid"), 0.75), "hybrid50": (("hybrid", "peel", "ladder"), 0.5)}


def block_rank(programs):
    from build_disjoint_suite import rank_summary
    return rank_summary(programs)[0]


def run_peel(programs, rule, j, budget_s):
    from peel_solver import solve_peel
    res = solve_peel(programs, rule=rule, start_level=j, max_level=j, time_budget_s=max(0.2, budget_s))
    return res


def run_ladder(programs, j, budget_s):
    sys.path.insert(0, str(LIT / "capacity-ladder-v1"))
    import ladder
    return ladder.analyze(programs, "W2", max_level=j, seconds=max(0.2, budget_s))


def run_hybrid(programs, budget, j, budget_s):
    from baseline_common import preprocess_corpus, run_lagrangian_dual
    from hybrid import solve_hybrid_certificate
    t0 = time.perf_counter()
    pre = preprocess_corpus(programs)
    lb, pots = 0, None
    lag = run_lagrangian_dual(pre, allowed_tids=None, target_refute_t=budget,
                              time_budget_s=min(4.0, max(0.5, budget_s * 0.15)), max_iters=200, extract_primal=False)
    if lag.get("certified_lower_bound", 0) > lb and lag.get("potentials"):
        lb, pots = lag["certified_lower_bound"], lag["potentials"]
    rem = max(0.2, budget_s - (time.perf_counter() - t0))
    return solve_hybrid_certificate(programs, pre=pre, global_dual_lb=lb, global_dual_pots=pots,
                                    start_level=j, max_level=j, max_depth=2, time_budget_s=rem)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("out")
    ap.add_argument("--wall", type=float, required=True)
    ap.add_argument("--config", choices=sorted(CONFIGS), default="peel50")
    a = ap.parse_args()
    t0 = time.perf_counter()
    q = json.loads(Path(a.question).read_text(encoding="utf-8"))
    programs, rule, K = q["programs"], q["rule"], q["budget"]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ans = {"arm": "sixbit", "config": a.config, "rule": rule, "budget": K, "answer": None, "evidence": None}

    def left():
        return a.wall - (time.perf_counter() - t0) - 1.0      # leave a second to write files

    def save():
        ans["solve_wall_s"] = round(time.perf_counter() - t0, 3)
        (out / "answer.json").write_text(json.dumps(ans))

    r = block_rank(programs)
    ans["rank"] = r
    if K < r:
        ans.update(answer="no", evidence="block_rank")
        (out / "certificate.json").write_text(json.dumps({"schema": "bits-rank-claim/v1", "rule": rule, "rank": r}))
        return save()
    letters = sorted(set("".join(programs)))
    if K >= len(letters) and not any(len(p) == 1 for p in programs):
        (out / "dictionary.json").write_text(json.dumps(letters))      # every character as its own entry
        ans.update(answer="yes", evidence="dictionary", dictionary_len=len(letters))
        return save()
    j = K - r
    order, share = CONFIGS[a.config]
    total = left()
    for i, step in enumerate(order):
        if i == 0:
            budget_s = total * share
        elif i < len(order) - 1:
            budget_s = left() / (len(order) - i)
        else:
            budget_s = left()
        if budget_s <= 0.3:
            continue
        res = None
        try:
            if step == "peel":
                res = run_peel(programs, rule, j, budget_s)
                cert = res.get("certificate")
                if cert is not None and res.get("certified_lower_bound", 0) > K:
                    (out / "certificate.json").write_text(json.dumps(cert, separators=(",", ":")))
                    ans.update(answer="no", evidence="peel", certified_lower_bound=res["certified_lower_bound"])
                    return save()
            elif step == "ladder":
                res = run_ladder(programs, j, budget_s)
                cert, d = res.get("certificate"), res.get("dictionary")
                if rule == "W2_cap160" and cert is not None and res.get("lowerBound", 0) > K:
                    (out / "certificate.json").write_text(json.dumps(cert, separators=(",", ":")))
                    ans.update(answer="no", evidence="ladder", certified_lower_bound=res["lowerBound"])
                    return save()
                if d is not None and len(d) <= K:
                    (out / "dictionary.json").write_text(json.dumps(d))
                    ans.update(answer="yes", evidence="dictionary", dictionary_len=len(d))
                    return save()
                res = {"stopped_reason": res.get("note")}
            else:
                res = run_hybrid(programs, K, j, budget_s)
                cert, d = res.get("certificate"), res.get("dictionary")
                if rule == "W2_cap160" and cert is not None and res.get("certified_lower_bound", 0) > K:
                    (out / "certificate.json").write_text(json.dumps(cert, separators=(",", ":")))
                    ans.update(answer="no", evidence="hybrid", certified_lower_bound=res["certified_lower_bound"])
                    return save()
                if d is not None and len(d) <= K:
                    (out / "dictionary.json").write_text(json.dumps(d))
                    ans.update(answer="yes", evidence="dictionary", dictionary_len=len(d))
                    return save()
        except MemoryError as exc:
            ans.setdefault("notes", []).append(f"{step}: MemoryError {exc}")
        ans.setdefault("notes", []).append(f"{step}: {res.get('stopped_reason') if isinstance(res, dict) else None}")
    save()


if __name__ == "__main__":
    main()
