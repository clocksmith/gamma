#!/usr/bin/env python3
"""Score the v2 comparison from run records only (PROTOCOL.md §6, §9, §10).

    python3 -B score.py RECORDS.jsonl OUT.json

Each record: {"set", "group", "rule", "budget", "arm", "answer": "yes"|"no"|null,
              "cert_A": bool, "cert_B": bool, "proof_bytes": int|null, "veripb_proof_bytes": int|null,
              "solve_wall_s", "check_wall_s", "peak_rss_bytes"}
Primary sets: A08, B1, HOLDOUT. Secondary: TB. cert_C (claims) = an answer reported, with "yes" still checked.
"""
import json
import statistics
import sys
from collections import defaultdict

PRIMARY = ("A08", "B1", "HOLDOUT")
ARMS = ("sixbit", "roundingsat", "cgss", "roundingsat-nolog", "cgss-nolog")
CERTIFIED_BASELINES = ("roundingsat", "cgss")


def qkey(r):
    return (r["set"], r["group"], r["rule"], r["budget"])


def main():
    rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
    by_q = defaultdict(dict)
    for r in rows:
        by_q[qkey(r)][r["arm"]] = r
    # soundness: certified yes at K and certified no at K' >= K on the same (set, group, rule)
    contradictions = []
    per_gr = defaultdict(list)
    for r in rows:
        if r.get("cert_A") and r.get("answer") in ("yes", "no"):
            per_gr[(r["set"], r["group"], r["rule"])].append((r["budget"], r["answer"], r["arm"]))
    for k, lst in per_gr.items():
        yes = [b for b, a, _ in lst if a == "yes"]
        no = [b for b, a, _ in lst if a == "no"]
        if yes and no and min(yes) <= max(no):
            contradictions.append({"key": k, "min_yes": min(yes), "max_no": max(no), "items": lst})

    def table(sets, card):
        out = {}
        for arm in ARMS:
            c = defaultdict(int)
            for q, arms in by_q.items():
                if q[0] not in sets:
                    continue
                c["questions"] += 1
                r = arms.get(arm)
                if r and r.get(card) and r.get("answer") in ("yes", "no"):
                    c["certified"] += 1
                    c[r["answer"]] += 1
            out[arm] = dict(c)
        return out

    def only_sixbit(sets, card):
        n = 0
        for q, arms in by_q.items():
            if q[0] in sets and arms.get("sixbit", {}).get(card) and not any(
                    arms.get(a, {}).get(card) for a in CERTIFIED_BASELINES):
                n += 1
        return n

    res = {"questions": len(by_q), "contradictions": contradictions, "scorecards": {}}
    for r in rows:
        r["cert_C"] = bool(r.get("claim")) and (r.get("answer") == "no" or bool(r.get("cert_A")))
    for card in ("cert_A", "cert_B", "cert_C"):
        res["scorecards"][card] = {
            "primary": table(PRIMARY, card),
            "per_set": {s: table((s,), card) for s in PRIMARY + ("TB",)},
            "only_sixbit_primary": only_sixbit(PRIMARY, card),
        }
    pa = res["scorecards"]["cert_A"]["primary"]
    best = max(CERTIFIED_BASELINES, key=lambda a: pa[a].get("certified", 0))
    p1 = pa["sixbit"].get("certified", 0) > pa[best].get("certified", 0) and \
        res["scorecards"]["cert_A"]["only_sixbit_primary"] >= 1
    ratios = []
    for q, arms in by_q.items():
        if q[0] not in PRIMARY:
            continue
        s = arms.get("sixbit")
        if not (s and s.get("cert_B") and s.get("answer") == "no" and s.get("veripb_proof_bytes")):
            continue
        for a in CERTIFIED_BASELINES:
            b = arms.get(a)
            if b and b.get("cert_B") and b.get("answer") == "no" and b.get("veripb_proof_bytes"):
                ratios.append(s["veripb_proof_bytes"] / b["veripb_proof_bytes"])
    p2 = len(ratios) >= 5 and statistics.median(ratios) < 1
    res["promotion"] = {"best_baseline": best, "P1_more_certified": p1, "P2_smaller_external_proofs": p2,
                        "P2_pairs": len(ratios), "P2_median_ratio": statistics.median(ratios) if ratios else None,
                        "rung3_pass": (p1 or p2) and not contradictions}
    pc = res["scorecards"]["cert_C"]["primary"]
    res["F1_fairness"] = {"sixbit_certified_A": pa["sixbit"].get("certified", 0),
                          **{f"{a}_claims_C": pc[a].get("certified", 0) for a in ("roundingsat-nolog", "cgss-nolog")}}
    res["F1_fairness"]["sixbit_beats_no_proof_arms"] = all(
        res["F1_fairness"]["sixbit_certified_A"] > v for k, v in res["F1_fairness"].items() if k.endswith("_claims_C"))
    loads = [float(r["host_load_start"][0]) for r in rows if r.get("host_load_start")]
    res["host_load_start_1min"] = {"max": max(loads, default=None), "flagged_over_12": sum(l > 12 for l in loads)}
    # timing on jointly certified questions
    walls = defaultdict(list)
    for q, arms in by_q.items():
        for arm, r in arms.items():
            if r.get("cert_A"):
                walls[(q[0], arm)].append(r["solve_wall_s"])
    res["median_solve_wall_certified"] = {f"{s}|{a}": statistics.median(v) for (s, a), v in sorted(walls.items())}
    json.dump(res, open(sys.argv[2], "w"), indent=1)
    print(json.dumps(res["promotion"]), json.dumps(res["F1_fairness"]), json.dumps(res["scorecards"]["cert_A"]["primary"]))


if __name__ == "__main__":
    main()
