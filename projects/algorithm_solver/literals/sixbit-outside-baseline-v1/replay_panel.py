#!/usr/bin/env python3
"""Recheck archived affirmative dictionaries and stronger BITS bounds without a solver."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from flow_model import check_witness
from matched_panel import PANEL, independent_rank
from summarize import read_outcomes

sys.path.insert(0, str(PANEL))
from verify_independent import verify_certificate


def replay(config, runs, cases):
    if len(runs) != config["corpora"]:
        raise ValueError("Incomplete run ledger")
    checks = Counter()
    for name, row in runs.items():
        programs = cases[name]["programs"]
        for engine in ("bits", "outside"):
            result = row[engine]
            dictionary = result.get("dictionary")
            if dictionary and (engine == "outside" or result["checked_dictionary"]):
                if not check_witness(programs, dictionary, len(dictionary)):
                    raise ValueError(f"Dictionary failed replay: {name}/{engine}")
                checks[f"{engine}_dictionaries"] += 1
        reported = row["bits"].get("checked_lower_bound")
        if reported is not None:
            rank = independent_rank(programs)
            if reported > rank:
                proof = row["bits"]["certificate"]
                receipt = verify_certificate(programs, proof)
                if receipt["certified_lower_bound"] < reported:
                    raise ValueError(f"Proof does not establish its claimed bound: {name}")
                checks["stronger_proofs"] += 1
                if not receipt["within_hard_caps"]:
                    checks["stronger_replay_over_cap"] += 1
            else:
                checks["rank_bounds"] += 1
    return {"groups": len(runs), "decisions": len(config["decisions"]), "solver_calls": 0, **checks}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--fresh", type=Path)
    args = parser.parse_args()
    paths = (args.fresh,) if args.fresh else (PANEL / "instances-hard.json", PANEL / "instances-ordinary.json")
    cases = {name: record for path in paths for name, record in json.loads(path.read_bytes())["corpora"].items()}
    print(json.dumps(replay(*read_outcomes(args.run_dir), cases), indent=2))
