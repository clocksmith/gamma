"""Score independently attested runs under the frozen uncapped Six-Bit protocol."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile

PRIMARY = "sixbit_hybrid"
ARMS = (PRIMARY, "sixbit_earlier", "peel", "roundingsat", "wmaxcdcl_pl",
        "evalmaxsat", "canzar", "uwrmaxsat2026")
CERTIFIED = {PRIMARY, "roundingsat", "wmaxcdcl_pl", "evalmaxsat"}
DEADLINES = (10, 60, 180)
ANSWERS = {"yes", "no"}
STATUSES = ("yes", "no", "timeout", "memory", "partial_log", "verification_failure")
GIB4 = 4 * 1024**3
SEED = 20261207


def require(condition, message):
    if not condition:
        raise ValueError(message)


def integer(value):
    return type(value) is int and value >= 0


def digest(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value) is not None


def unique_fields(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, f"duplicate JSON field {key!r}")
        obj[key] = value
    return obj


def load(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields)


def check_manifest(manifest):
    require(manifest["schema"] == "sixbit-uncapped-score-v1", "wrong manifest schema")
    require(digest(manifest["execution_manifest_sha256"]), "missing execution freeze")
    require(digest(manifest["referee_key_sha256"]), "missing receipt-key freeze")
    arms = manifest["arms"]
    require(set(arms) == set(ARMS), "incorrect frozen arm roster")
    for arm, checkers in arms.items():
        require(isinstance(checkers, dict) and set(checkers) <= ANSWERS,
                f"invalid checker map for {arm}")
        require(all(digest(v) for v in checkers.values()), f"invalid checker pin for {arm}")
        require(arm != "canzar" or "no" not in checkers, "Canzar is a witness control")
    groups = manifest["groups"]
    require(isinstance(groups, dict) and len(groups) == 24, "expected 24 distinct groups")
    keys = []
    for group, budgets in sorted(groups.items()):
        require(group and isinstance(budgets, list) and len(budgets) == 3 and
                all(integer(b) for b in budgets) and budgets == list(range(budgets[0], budgets[0]+3)),
                f"invalid rank/rank+1/rank+2 in {group!r}")
        keys.extend((group, b) for b in budgets)
    return keys


def check_row(row, checkers):
    status = row["status"]
    require(status in STATUSES, "unknown terminal status")
    for name in ("elapsed_ms", "verify_ms", "cpu_ms", "peak_rss_bytes", "certificate_bytes"):
        require(integer(row[name]), f"invalid resource measurement {name}")
    require(row["verify_ms"] <= row["elapsed_ms"], "verification exceeds elapsed time")
    if status in ANSWERS:
        require(row["accepted"] is True and row["source_binding_accepted"] is True,
                "missing independent acceptance")
        require(status in checkers and row["checker_sha256"] == checkers[status],
                "verdict outside pinned qualification")
        require(all(digest(row[name]) for name in
                    ("certificate_sha256", "instance_sha256", "replay_record_sha256")),
                "missing replay evidence")
        require(row["peak_rss_bytes"] <= GIB4, "accepted over memory limit")
    else:
        require(row["accepted"] is False, "unsettled result marked accepted")


def percentile(ordered, numerator):
    # Type 7 linear interpolation at p = numerator / 1000.
    left, rem = divmod((len(ordered) - 1) * numerator, 1000)
    return ordered[left] + rem / 1000 * (ordered[min(left+1, len(ordered)-1)] - ordered[left])


def bootstrap(group_diffs):
    rng = random.Random(SEED)
    samples = sorted(sum(group_diffs[rng.randrange(24)] for _ in range(24))
                     for _ in range(10_000))
    return [percentile(samples, 25), percentile(samples, 975)]


def score(manifest, receipt):
    keys = check_manifest(manifest)
    require(receipt["schema"] == "sixbit-uncapped-receipt-v1", "wrong receipt schema")
    problems = []
    if receipt["matched_execution_accepted"] is not True:
        problems.append("referee did not accept matched execution")
    for arm, checkers in manifest["arms"].items():
        if "yes" not in checkers or (arm in CERTIFIED and "no" not in checkers):
            problems.append(f"{arm}: missing required qualification")
    rows = {arm: {} for arm in ARMS}
    truths = {group: {"yes": [], "no": []} for group in manifest["groups"]}
    resources = {}
    valid_keys = set(keys)
    for row in receipt["runs"]:
        arm = row["arm"]
        key = (row["group"], row["budget"])
        require(arm in rows and integer(key[1]) and key in valid_keys, "run outside frozen panel")
        require(key not in rows[arm], f"duplicate run for {(arm, key)}")
        check_row(row, manifest["arms"][arm])
        rows[arm][key] = row
        if row["status"] in ANSWERS:
            truths[key[0]][row["status"]].append(key[1])
        elif row["status"] == "verification_failure":
            problems.append(f"{arm} {key}: verification failure")
    for group, truth in truths.items():
        if truth["yes"] and truth["no"] and min(truth["yes"]) <= max(truth["no"]):
            problems.append(f"{group}: contradictory checked verdicts")

    totals, counts, checked = {}, {}, {}
    for arm, arm_rows in rows.items():
        missing = len(keys) - len(arm_rows)
        if missing:
            problems.append(f"{arm}: {missing} missing runs")
        counts[arm] = dict(Counter({s: 0 for s in STATUSES}, missing=missing))
        resources[arm] = []
        for (group, budget), row in sorted(arm_rows.items()):
            counts[arm][row["status"]] += 1
            resources[arm].append({f: row[f] for f in ("group", "budget", "status", "elapsed_ms",
                                  "verify_ms", "cpu_ms", "peak_rss_bytes", "certificate_bytes")})
        totals[arm], checked[arm] = {}, {}
        for seconds in DEADLINES:
            solved = {key: r["status"] for key, r in arm_rows.items()
                      if r["status"] in ANSWERS and r["elapsed_ms"] <= seconds*1000}
            checked[arm][seconds] = solved
            totals[arm][seconds] = {"yes": list(solved.values()).count("yes"),
                                    "no": list(solved.values()).count("no"), "total": len(solved)}

    pairs = {}
    comparisons = {}
    for arm in ARMS:
        pairs[arm] = {}
        for other in ARMS:
            if other == arm:
                continue
            pairs[arm][other] = {}
            for seconds in DEADLINES:
                own, opp = checked[arm][seconds], checked[other][seconds]
                wins = own.keys() - opp.keys()
                pairs[arm][other][seconds] = {s: sum(own[k] == s for k in wins) for s in ("yes", "no")}
        if arm == PRIMARY:
            continue
        diff = {s: totals[PRIMARY][s]["total"] - totals[arm][s]["total"] for s in DEADLINES}
        grouped = [sum(int((g, b) in checked[PRIMARY][60]) - int((g, b) in checked[arm][60])
                       for b in manifest["groups"][g]) for g in sorted(manifest["groups"])]
        interval = bootstrap(grouped)
        comparisons[arm] = {"difference": diff, "paired_95pct_60s": interval}
        if diff[60] < 8 or min(diff[10], diff[180]) < 0 or interval[0] <= 0:
            problems.append(f"{arm}: missed decision bar")
    strongest = {}
    for s in DEADLINES:
        qualified = [a for a in ARMS if a != PRIMARY and "yes" in manifest["arms"][a]
                     and (a not in CERTIFIED or "no" in manifest["arms"][a])]
        top = max((totals[a][s]["total"] for a in qualified), default=None)
        strongest[s] = {"arms": [a for a in qualified if totals[a][s]["total"] == top], "total": top}
    return {"claim_passes": not problems, "problems": problems, "coverage": totals,
            "terminal_counts": counts, "best_qualified_comparator": strongest,
            "primary_comparisons": comparisons, "pairwise_exclusive_wins": pairs,
            "run_resources": resources}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("manifest", "referee_key", "receipt", "signature"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--manifest-sha256", required=True, help="independently frozen digest")
    args = parser.parse_args()
    manifest_raw = args.manifest.read_bytes()
    require(sha256(manifest_raw).hexdigest() == args.manifest_sha256, "manifest pin mismatch")
    manifest = load(manifest_raw)
    check_manifest(manifest)
    public_key = args.referee_key.read_bytes()
    require(sha256(public_key).hexdigest() == manifest["referee_key_sha256"], "referee pin mismatch")
    raw = args.receipt.read_bytes()
    with tempfile.TemporaryDirectory() as tmp:
        key_path = Path(tmp) / "key.pem"
        key_path.write_bytes(public_key)
        verify = subprocess.run(["openssl", "dgst", "-sha256", "-verify", str(key_path),
                                 "-signature", str(args.signature.resolve())], input=raw,
                                capture_output=True, check=False)
    require(verify.returncode == 0, "receipt signature rejected")
    receipt = load(raw)
    require(receipt["manifest_sha256"] == args.manifest_sha256, "receipt is for another panel")
    report = score(manifest, receipt)
    report.update(manifest_sha256=args.manifest_sha256, receipt_sha256=sha256(raw).hexdigest())
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["claim_passes"] else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, TypeError, ValueError, OSError) as exc:
        print(f"invalid scoring input: {exc}", file=sys.stderr)
        sys.exit(2)
