#!/usr/bin/env python3
"""Post-run summary of the frozen v2 run, from the scored records only (no rescoring).

    python3 -B summarize_main.py SCORED_RECORDS.jsonl OUT.json

Per set and arm: questions, certified (Scorecard A), certified yes / no, claims, and outcome classes:
  answered_certified, answered_not_certified (with reason), undecided (finished without an answer),
  wall_limit (solve reached the 300 s limit or was SIGKILLed), oom (solve or check scope ended by the
  cgroup OOM killer: systemd stops the scope, so the wrapper sees exit 143 and no GNU time line).
Also: the promotion rule of PROTOCOL.md §10 recomputed on all primary questions and on the holdout alone,
per-question holdout table, and host load at job start per run.
"""
import json
import statistics
import sys
from collections import Counter, defaultdict

ARMS = ("sixbit", "roundingsat", "cgss", "roundingsat-nolog", "cgss-nolog")
BASE = ("roundingsat", "cgss")
PRIMARY = ("A08", "B1", "HOLDOUT")


def outcome(r):
    if r.get("cert_A"):
        return "answered_certified"
    if r.get("answer"):
        if r["arm"].endswith("-nolog") and r["answer"] == "no":
            return "answered_claim_only"
        c = r.get("check") or {}
        if c.get("error") == "checker produced no verdict":
            return "answered_check_oom"
        return "answered_not_certified"
    if r.get("solve_exit") == 143 and r.get("peak_rss_bytes") is None:
        return "solve_oom"
    if (r.get("solve_wall_s") or 0) >= 299 or r.get("killed"):
        return "wall_limit"
    return "undecided"


def promotion(R, sets):
    q = defaultdict(dict)
    for r in R:
        if r["set"] in sets:
            q[(r["set"], r["group"], r["rule"], r["budget"])][r["arm"]] = r
    A = {a: sum(bool(x.get(a, {}).get("cert_A")) for x in q.values()) for a in ARMS}
    best = max(BASE, key=lambda a: A[a])
    only = sum(1 for x in q.values() if x.get("sixbit", {}).get("cert_A") and not any(x.get(b, {}).get("cert_A") for b in BASE))
    only_base = sum(1 for x in q.values() if not x.get("sixbit", {}).get("cert_A") and any(x.get(b, {}).get("cert_A") for b in BASE))
    return {"questions": len(q), "certified_A": A, "best_baseline": best, "only_sixbit": only,
            "only_a_baseline": only_base, "P1": A["sixbit"] > A[best] and only >= 1,
            "F1_no_proof_claims": {a: sum(1 for x in q.values() if x.get(a, {}).get("answer") == "no"
                                          or x.get(a, {}).get("cert_A")) for a in ("roundingsat-nolog", "cgss-nolog")}}


def main():
    R = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
    res = {"records": len(R), "per_set": {}, "outcomes": {}}
    for s in PRIMARY + ("TB",):
        res["per_set"][s] = {}
        for a in ARMS:
            rs = [r for r in R if r["set"] == s and r["arm"] == a]
            res["per_set"][s][a] = {
                "questions": len(rs), "certified": sum(bool(r.get("cert_A")) for r in rs),
                "certified_yes": sum(bool(r.get("cert_A")) and r.get("answer") == "yes" for r in rs),
                "certified_no": sum(bool(r.get("cert_A")) and r.get("answer") == "no" for r in rs),
                "outcomes": dict(Counter(outcome(r) for r in rs))}
    for a in ARMS:
        res["outcomes"][a] = dict(Counter(outcome(r) for r in R if r["arm"] == a))
    res["promotion_primary"] = promotion(R, PRIMARY)
    res["promotion_holdout_only"] = promotion(R, ("HOLDOUT",))
    res["promotion_tb_secondary"] = promotion(R, ("TB",))
    ht = defaultdict(dict)
    for r in R:
        if r["set"] == "HOLDOUT":
            ht[f'{r["group"]}.{r["rule"]}.{r["budget"]}'][r["arm"]] = (
                (r.get("answer") or "-") + ("*" if r.get("cert_A") else "") + f' {r.get("solve_wall_s", 0):.1f}s')
    res["holdout_table"] = dict(sorted(ht.items()))
    loads = [float(r["host_load_start"][0]) for r in R if r.get("host_load_start")]
    res["host_load_start_1min"] = {"min": min(loads), "median": statistics.median(loads), "max": max(loads),
                                   "over_12": sum(l > 12 for l in loads)}
    res["per_run_load"] = {r["tag"]: r.get("host_load_start", [None])[0] for r in R}
    json.dump(res, open(sys.argv[2], "w"), indent=1)
    print(json.dumps({k: res[k] for k in ("promotion_primary", "promotion_holdout_only", "promotion_tb_secondary",
                                          "outcomes", "host_load_start_1min")}, indent=1))


if __name__ == "__main__":
    main()
