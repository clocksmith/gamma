"""Score the planted rule and carried-history controls without importing the builder."""
import argparse
import hashlib
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

RULES = ("fixed", "evolving")
POLICIES = ("reset", "retain")


def require(check, message):
    if not check:
        raise ValueError(message)


def summarize(values):
    ordered = sorted(values)
    count = len(values)
    k = max(i for i in range(count // 2 + 1)
            if sum(math.comb(count, j) for j in range(i)) / 2**count <= .025)
    wins = sum(x > 0 for x in values)
    losses = sum(x < 0 for x in values)
    n = wins + losses
    p = sum(math.comb(n, j) for j in range(wins, n + 1)) / 2**n
    return dict(n=count, median=statistics.median(ordered), interval=[ordered[k-1], ordered[-k]],
                wins=wins, ties=count-n, p_greater=p)


def score(cases_path, frozen_hash, receipts_path):
    require(hashlib.sha256(cases_path.read_bytes()).hexdigest() == frozen_hash, "Input digest differs")
    cases = json.loads(cases_path.read_text())["cases"]
    ids = {case["id"]:case["family"] for case in cases}
    require(len(cases) == len(ids) == 24 and Counter(ids.values()) == {"diagonal":12, "rotated":12}, "Input panel")
    receipts = json.loads(receipts_path.read_text())["rows"]
    rows = {(r["id"],r["control"]):r for r in receipts}
    require(len(rows) == len(receipts) == 48, "Missing or duplicate measurements")
    effects = defaultdict(list)
    misses = []
    for case_id, family in ids.items():
        controls = [rows[case_id, name] for name in ("rule", "history_only")]
        require(controls[0]["parent_digest"] == controls[1]["parent_digest"] and
                controls[0]["parent_loss"] == controls[1]["parent_loss"], "Unmatched frozen parent")
        for row in controls:
            control, cells = row["control"], row["cells"]
            parent_bytes = json.dumps(row["parent"], sort_keys=True, separators=(",", ":")).encode()
            require(hashlib.sha256(parent_bytes).hexdigest() == row["parent_digest"], "Parent hash differs")
            require(row["parent_gradient_calls"] == 3 and row["parent_loss_calls"] == 1, "Prefix budget")
            require(row["family"] == family, "Family mismatch")
            for rule in RULES:
                for policy in POLICIES:
                    cell = cells[rule+"_"+policy]
                    require(cell["gradient_calls"] == cell["loss_calls"] == 1, "Cell budget")
                    require(math.isfinite(cell["loss"]) and cell["loss"] > 0, "Invalid loss")
            def add(label, before, after):
                gain = (cells[before]["loss"] - cells[after]["loss"]) / cells[before]["loss"]
                for group in (family, "all"):
                    effects[control,group,label].append(gain)
                return gain
            for policy in POLICIES:
                gain = add("rule_"+policy,"fixed_"+policy,"evolving_"+policy)
                if (control == "rule" and gain < .70) or (control == "history_only" and abs(gain) > 1e-12):
                    misses.append([case_id,control,"rule_"+policy,gain])
            for rule in RULES:
                gain = add("history_"+rule,rule+"_reset",rule+"_retain")
                if control == "history_only" and gain < .10:
                    misses.append([case_id,control,"history_"+rule,gain])
    stats = {"/".join(key):summarize(vals) for key,vals in sorted(effects.items())}
    for control in ("rule", "history_only"):
        for group in ("all","diagonal","rotated"):
            pair = [stats[f"{control}/{group}/rule_{p}"] for p in POLICIES]
            a,b = sorted(pair, key=lambda s:s["p_greater"])
            a["holm_p"] = min(1.,2*a["p_greater"])
            b["holm_p"] = max(a["holm_p"],b["p_greater"])
    detected = all(stats[f"rule/all/rule_{p}"]["holm_p"] <= .025 and
                   stats[f"rule/all/rule_{p}"]["median"] >= .02 for p in POLICIES)
    return {"passed":not misses and detected,"misses":misses,"stats":stats,"holdout_sha256":frozen_hash,
            "receipts_sha256":hashlib.sha256(receipts_path.read_bytes()).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases",type=Path)
    parser.add_argument("sha256")
    parser.add_argument("receipts",type=Path)
    args = parser.parse_args()
    print(json.dumps(score(args.cases,args.sha256,args.receipts),indent=2,sort_keys=True))
