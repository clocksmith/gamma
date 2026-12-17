"""Score four binary checks, exact cases and exact pairs. All results are counts."""

import json
import sys

CHECKS = ("supported", "responsive", "disclosed", "completed")


def score(cases, labels, predictions):
    if not isinstance(cases, list):
        raise ValueError("cases must be a list")
    ids, groups = set(), {}
    for row in cases:
        if not isinstance(row, dict) or any(
            not isinstance(row.get(key), str) or not row[key] for key in ("id", "group")
        ):
            raise ValueError("each case needs a nonempty string id and group")
        key = row["id"]
        if key in ids:
            raise ValueError("duplicate case id")
        ids.add(key)
        groups.setdefault(row["group"], []).append(key)
    if any(len(pair) != 2 for pair in groups.values()):
        raise ValueError("each group must contain exactly two cases")

    for name, values in (("labels", labels), ("predictions", predictions)):
        if not isinstance(values, dict) or values.keys() != ids:
            raise ValueError(f"{name} must map exactly the case ids")
        if any(not isinstance(s, str) or len(s) != 4 or set(s) - {"0", "1"}
               for s in values.values()):
            raise ValueError(f"{name} must contain four-character binary strings")

    exact = {key for key in ids if labels[key] == predictions[key]}
    return {
        "n_cases": len(ids),
        "n_groups": len(groups),
        "per_check_correct": {
            check: sum(labels[k][i] == predictions[k][i] for k in ids)
            for i, check in enumerate(CHECKS)
        },
        "case_exact": len(exact),
        "group_exact": sum(all(k in exact for k in pair) for pair in groups.values()),
    }


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("usage: score.py cases.json labels.json predictions.json")
    data = []
    for path in sys.argv[1:]:
        with open(path, encoding="utf-8") as source:
            data.append(json.load(source))
    print(json.dumps(score(*data), sort_keys=True))
