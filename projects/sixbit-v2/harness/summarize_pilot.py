#!/usr/bin/env python3
"""Timing-noise pilot summary: per (arm, question), answers, certified flags and solve-wall CV over repeats.

    python3 -B summarize_pilot.py RECORDS.jsonl
"""
import json
import statistics
import sys
from collections import defaultdict


def main():
    g = defaultdict(list)
    for l in open(sys.argv[1]):
        r = json.loads(l)
        q = f'{r["group"]}.{r["rule"]}.{r["budget"]}'
        g[(r["arm"], q)].append(r)
    rows, cvs = [], []
    for (arm, q), rs in sorted(g.items()):
        w = [r["solve_wall_s"] for r in rs]
        cv = statistics.pstdev(w) / statistics.mean(w) if len(w) > 1 and statistics.mean(w) > 0 else None
        cut = all(x >= 110 for x in w)
        if cv is not None and not cut:
            cvs.append(cv)
        rows.append({"arm": arm, "question": q, "n": len(rs), "answers": [r.get("answer") for r in rs],
                     "certified": [r.get("cert_A") for r in rs], "solve_wall_s": w,
                     "cv": round(cv, 4) if cv is not None else None, "all_hit_limit": cut,
                     "peak_rss_mb": [round((r.get("peak_rss_bytes") or 0) / 2**20) for r in rs],
                     "check_wall_s": [r.get("check_wall_s") for r in rs],
                     "proof_bytes": [r.get("proof_bytes") for r in rs],
                     "load_start": [r.get("host_load_start", [None])[0] for r in rs]})
    out = {"rows": rows, "max_cv_finished": round(max(cvs), 4) if cvs else None,
           "median_cv_finished": round(statistics.median(cvs), 4) if cvs else None}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
