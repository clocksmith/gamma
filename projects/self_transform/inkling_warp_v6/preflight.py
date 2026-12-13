"""Development-only rejection screen. Input is a stream of labeled base decisions."""

import json
import sys
from collections import Counter


def screen(rows):
    errors = Counter()
    seen = set()
    for case in rows:
        if set(case) != {"block", "id", "gold", "answer"} or case["id"] in seen:
            raise ValueError("malformed or repeated case")
        seen.add(case["id"])
        if {case["gold"], case["answer"]} - {"YES", "NO"}:
            raise ValueError("expected a binary label")
        errors[case["block"]] += int(case["answer"] != case["gold"])
    if not seen:
        raise ValueError("empty qualification set")
    can_gain = sum(x > 0 for x in errors.values())
    ceiling = sum(errors.values())
    return {
        "items": len(seen),
        "blocks": len(errors),
        "base_correct": len(seen) - ceiling,
        "errors_by_block": dict(errors),
        "max_gain": ceiling,
        "blocks_with_headroom": can_gain,
        "raw_p_floor": 2.0 ** (-can_gain),
        "reject_on_development": ceiling < 3 or 2.0 ** (-can_gain) >= 0.025,
    }


if __name__ == "__main__":
    print(json.dumps(screen(map(json.loads, sys.stdin)), indent=2))
