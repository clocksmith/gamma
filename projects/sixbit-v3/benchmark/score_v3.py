#!/usr/bin/env python3
"""Score Six-Bit v3 Prospective Rung 3 Benchmark (`PROTOCOL-V3`).

Checks:
  - G1: Zero contradictions between any two certified answers across all arms.
  - G2: Certified impossibility ("no") coverage on unseen rank-inconclusive V01..V12,
        separated into W2_cap160 and W2_uncapped, under BOTH strict end-to-end
        (solve_wall_s + check_wall_s <= 300.0s) and split-clock conventions.
  - G3: Total certified coverage ("yes" + formally/externally verified "no").
  - Memory-sensitivity summary on V2_OOM_SENSITIVITY (40 GiB).

Usage:
  python3 score_v3.py <run_v3/records.jsonl> [run_v2_oom/records.jsonl] [--out summary.json]
"""
from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path


def load_records(path: Path) -> list[dict]:
    out = []
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def summarize_suite(records: list[dict], wall_s: float = 300.0) -> dict:
    by_q: dict[tuple, dict[str, dict]] = defaultdict(dict)
    arms = sorted({r["arm"] for r in records})
    for r in records:
        qk = (r["group"], r["rule"], r["budget"])
        by_q[qk][r["arm"]] = r

    # G1: check contradictions among accepted answers (excluding nolog claims which have accepted=False for "no")
    contradictions = []
    for qk, amap in sorted(by_q.items()):
        cert_ans = {arm: r["answer"] for arm, r in amap.items() if r.get("accepted") and r.get("answer") in ("yes", "no")}
        if len(set(cert_ans.values())) > 1:
            contradictions.append({"question": qk, "answers": cert_ans})

    per_arm = {}
    for arm in arms:
        arm_recs = [r for r in records if r["arm"] == arm]
        def stats_for(sub):
            e2e_yes = sum(1 for r in sub if r.get("e2e_accepted") and r["answer"] == "yes")
            e2e_no = sum(1 for r in sub if r.get("e2e_accepted") and r["answer"] == "no")
            split_yes = sum(1 for r in sub if r.get("accepted") and r["answer"] == "yes")
            split_no = sum(1 for r in sub if r.get("accepted") and r["answer"] == "no")
            claims_no = sum(1 for r in sub if r.get("claim") and r["answer"] == "no")
            killed = sum(1 for r in sub if r.get("solve_killed") or r.get("check_killed"))
            walls = [r["total_wall_s"] for r in sub if r.get("e2e_accepted")]
            rss_gb = [round((r.get("solve_peak_rss") or 0) / (1 << 30), 2) for r in sub if r.get("solve_peak_rss")]
            return {
                "n": len(sub),
                "e2e_total": e2e_yes + e2e_no,
                "e2e_yes": e2e_yes,
                "e2e_no": e2e_no,
                "split_total": split_yes + split_no,
                "split_yes": split_yes,
                "split_no": split_no,
                "claims_no": claims_no,
                "killed": killed,
                "median_e2e_s": round(statistics.median(walls), 3) if walls else None,
                "max_e2e_s": round(max(walls), 3) if walls else None,
                "max_rss_gib": max(rss_gb) if rss_gb else None,
            }
        per_arm[arm] = {
            "all": stats_for(arm_recs),
            "W2_cap160": stats_for([r for r in arm_recs if r["rule"] == "W2_cap160"]),
            "W2_uncapped": stats_for([r for r in arm_recs if r["rule"] == "W2_uncapped"]),
            "by_package": {
                pkg: stats_for([r for r in arm_recs if r.get("package") == pkg])
                for pkg in sorted({r.get("package") for r in arm_recs if r.get("package")})
            },
        }

    # Head-to-head comparison vs certified baselines
    sb = per_arm.get("sixbit-v3-lean", {}).get("all", {})
    rs = per_arm.get("roundingsat", {}).get("all", {})
    cg = per_arm.get("cgss", {}).get("all", {})
    gates = {
        "G1_zero_contradictions": len(contradictions) == 0,
        "G2_strict_more_e2e_no_than_rs": sb.get("e2e_no", 0) > rs.get("e2e_no", 0) if rs else None,
        "G2_strict_more_e2e_no_than_cgss": sb.get("e2e_no", 0) > cg.get("e2e_no", 0) if cg else None,
        "G3_strict_more_e2e_total_than_rs": sb.get("e2e_total", 0) > rs.get("e2e_total", 0) if rs else None,
        "G3_strict_more_e2e_total_than_cgss": sb.get("e2e_total", 0) > cg.get("e2e_total", 0) if cg else None,
    }
    return {
        "questions": len(by_q),
        "records": len(records),
        "contradictions": contradictions,
        "per_arm": per_arm,
        "gates": gates,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("v3_records", type=Path)
    ap.add_argument("oom_records", type=Path, nargs="?")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()

    v3 = summarize_suite(load_records(args.v3_records))
    out = {"V3_HOLDOUT": v3}
    if args.oom_records and args.oom_records.exists():
        oom_recs = load_records(args.oom_records)
        out["V2_OOM_SENSITIVITY"] = [
            {
                "tag": r["tag"], "arm": r["arm"], "answer": r["answer"],
                "accepted": r["accepted"], "e2e_accepted": r["e2e_accepted"],
                "solve_wall_s": r["solve_wall_s"], "check_wall_s": r.get("check_wall_s"),
                "peak_rss_gib": round((r.get("solve_peak_rss") or 0) / (1 << 30), 2),
                "killed": r.get("solve_killed"),
            }
            for r in sorted(oom_recs, key=lambda x: x["tag"])
        ]
    txt = json.dumps(out, indent=2)
    if args.out:
        args.out.write_text(txt, encoding="utf-8")
    print(txt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
