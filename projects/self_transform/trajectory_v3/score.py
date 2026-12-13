"""Score a complete trajectory evaluation. Exit 0 pass, 1 fail, 2 invalid."""
import hashlib
import json
import math
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

PRIMARY = ("range", "binding")
SKILLS = PRIMARY + ("retain",)
ARMS = ("icl", "seed", "coord", "lora", "anchor")
COMPARATORS = ("base", "coord", "seed")
ALPHA = Fraction(1, 40)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def unique_object(items):
    obj = dict(items)
    require(len(obj) == len(items), "duplicate JSON key")
    return obj


def finite_number(value):
    n = float(value)
    require(math.isfinite(n), "nonfinite number")
    return n


def read_array(path):
    data = Path(path).read_bytes()
    rows = json.loads(data.decode("utf-8"), object_pairs_hook=unique_object,
                      parse_constant=finite_number, parse_float=finite_number)
    require(isinstance(rows, list), "expected a JSON array")
    return rows, hashlib.sha256(data).hexdigest()


def string(row, key, location, allow_empty=False):
    value = row.get(key)
    require(isinstance(value, str) and (allow_empty or value.strip()),
            f"{location}: invalid {key}")
    value.encode("utf-8")
    return value


def test_sets(mode, rows):
    require(mode in ("dev", "sealed"), "mode must be dev or sealed")
    size = 12 if mode == "dev" else 32
    expected = {(s, "support"): 4 for s in PRIMARY}
    expected.update({(s, "test"): size for s in PRIMARY})
    expected["retain", "test"] = 16
    counts = Counter()
    ids = set()
    tests = {skill: {} for skill in SKILLS}
    for i, row in enumerate(rows):
        loc = f"case[{i}]"
        require(isinstance(row, dict), f"{loc}: expected an object")
        cid, skill, split, _, answer = (
            string(row, k, loc) for k in ("id", "skill", "split", "prompt", "answer"))
        require(cid not in ids, f"{loc}: duplicate id")
        ids.add(cid)
        require((skill, split) in expected, f"{loc}: invalid skill or split")
        counts[skill, split] += 1
        if split == "test":
            tests[skill][cid] = answer
    require(counts == expected, "wrong case counts for mode")
    return tests


def index_predictions(tests, rows):
    ids = set().union(*tests.values())
    groups = {("base", None): {}}
    groups.update({(a, s): {} for a in ARMS for s in PRIMARY})
    for i, row in enumerate(rows):
        loc = f"prediction[{i}]"
        require(isinstance(row, dict), f"{loc}: expected an object")
        cid = string(row, "id", loc)
        require(cid in ids, f"{loc}: expected a test id")
        arm = string(row, "arm", loc)
        fields = {"id", "arm", "output"}
        specialist = None
        if arm != "base":
            fields.add("specialist")
            specialist = string(row, "specialist", loc)
        require(set(row) == fields and (arm, specialist) in groups,
                f"{loc}: invalid fields, arm or specialist")
        group = groups[arm, specialist]
        require(cid not in group, f"{loc}: duplicate prediction")
        group[cid] = string(row, "output", loc, allow_empty=True)
    for (arm, specialist), group in groups.items():
        require(group.keys() == ids, f"missing predictions for {arm}/{specialist}")
    return groups


def correct_ids(tests, group):
    result = {}
    for skill, answers in tests.items():
        def normalize(value):
            value = value.strip()
            return value.casefold() if skill == "retain" else value
        result[skill] = {cid for cid, ans in answers.items()
                         if normalize(group[cid]) == normalize(ans)}
    return result


def paired(candidate, reference, n):
    fixes = len(candidate - reference)
    breaks = len(reference - candidate)
    return dict(fixes=fixes, breaks=breaks, ties=n-fixes-breaks,
                net=fixes-breaks, delta_rate=(fixes-breaks)/n)


def sign_p(fixes, breaks):
    """Exact one-sided upper tail under the paired sign-test null."""
    n = fixes + breaks
    return Fraction(sum(math.comb(n, k) for k in range(fixes, n+1)), 2**n)


def holm(pvalues):
    adjusted = {}
    previous = Fraction(0)
    for rank, key in enumerate(sorted(pvalues, key=pvalues.get)):
        scaled = pvalues[key] * (len(pvalues) - rank)
        previous = min(Fraction(1), max(previous, scaled))
        adjusted[key] = previous
    return adjusted


def score(mode, cases, predictions):
    tests = test_sets(mode, cases)
    groups = index_predictions(tests, predictions)
    hits = {key: correct_ids(tests, group) for key, group in groups.items()}
    base = hits["base", None]

    def summary(group):
        result = {}
        for skill, rows in tests.items():
            n = len(rows)
            correct = len(group[skill])
            result[skill] = dict(correct=correct, total=n, rate=correct/n)
            if group is not base:
                result[skill].update(paired(group[skill], base[skill], n))
        return result

    specialists = {s: {a: summary(hits[a, s]) for a in ARMS} for s in PRIMARY}
    checks = {}
    report = dict(mode=mode, valid=True, base=summary(base),
                  specialists=specialists, checks=checks,
                  prediction_count=len(predictions), case_count=len(cases))
    if mode == "dev":
        checks["base.retain"] = len(base["retain"]) >= 14
        for s, arms in specialists.items():
            checks[f"{s}.base_range"] = 1 <= 10*len(base[s])/len(tests[s]) <= 8
            for arm, minimum in (("lora", 2), ("icl", 2), ("anchor", 1)):
                checks[f"{s}.{arm}.gain"] = arms[arm][s]["net"] >= minimum
            checks[f"{s}.anchor.retain"] = arms["anchor"]["retain"]["breaks"] == 0
    else:
        comparisons = {s: {} for s in PRIMARY}
        pvalues = {}
        for s, arms in specialists.items():
            for arm in COMPARATORS:
                reference = base if arm == "base" else hits[arm, s]
                diff = paired(hits["anchor", s][s], reference[s], len(tests[s]))
                comparisons[s][arm] = diff
                pvalues[s, arm] = sign_p(diff["fixes"], diff["breaks"])
                checks[f"{s}.anchor_vs_{arm}.gain"] = diff["net"] >= 2
            lora_gain = arms["lora"][s]["net"]
            checks[f"{s}.lora.gain"] = lora_gain >= 2
            checks[f"{s}.anchor.half_lora"] = 2*arms["anchor"][s]["net"] >= lora_gain
            for other in SKILLS:
                if other != s:
                    checks[f"{s}.anchor.{other}"] = arms["anchor"][other]["breaks"] == 0
        for key, adjusted in holm(pvalues).items():
            s, arm = key
            comparisons[s][arm].update(p=float(pvalues[key]), p_holm=float(adjusted))
            checks[f"{s}.anchor_vs_{arm}.holm"] = adjusted <= ALPHA
        report.update(anchor_vs=comparisons, holm_alpha=float(ALPHA))
    report["passed"] = all(checks.values())
    return report


def main(args):
    try:
        require(len(args) == 3 and args[0] in ("dev", "sealed"),
                "usage: python score.py dev|sealed cases.json predictions.json")
        cases, chash = read_array(args[1])
        predictions, phash = read_array(args[2])
        report = score(args[0], cases, predictions)
        report.update(cases_sha256=chash, predictions_sha256=phash)
    except (OSError, ValueError, RecursionError, OverflowError) as exc:
        print(json.dumps(dict(valid=False, passed=False, error=str(exc))))
        return 2
    print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
