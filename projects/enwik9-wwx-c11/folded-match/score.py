"""Recount both programs and both archives from screen.py JSON lines."""
import argparse
import json
from pathlib import Path
from build import PIN, variant
from screen import CASES, run

ARMS = ["hybrid", "folded"]


def score(logs):
    builds, observations = {}, {}
    digests = {PIN: "hybrid", run.sha(variant((run.BUILD/"wwx_beat.c").read_bytes())): "folded"}
    for log in logs:
        name = arm = None
        for line in log.read_text().splitlines():
            row = json.loads(line)
            if "build" in row:
                name = row["build"]
            elif "source_sha256" in row:
                if digests[row["source_sha256"]] != name or builds.setdefault(name, row) != row:
                    raise ValueError("inconsistent program build")
                name = None
            elif "arm" in row:
                if arm is not None or row["arm"] not in ARMS:
                    raise ValueError("unexpected run")
                arm = row["arm"]
            else:
                if not row["exact"] or not row["deterministic"] or arm not in builds:
                    raise ValueError("missing verification")
                size = next(n for n, h in CASES.items() if h == row["input_sha256"])
                key = (size, row["mode"], arm)
                if key in observations or row["mode"] not in ("raw", "wrt"):
                    raise ValueError("duplicate or unexpected case")
                observations[key] = row
                arm = None
        if arm or name:
            raise ValueError("unfinished record")
    rows = []
    for n in CASES:
        for mode in ["raw", "wrt"]:
            pair = {"bytes": n, "mode": mode}
            for arm in ARMS:
                case = observations[n, mode, arm]
                program = builds[arm]["package"]["zip_source_and_makefile"]
                options = len("--" + mode)
                pair[arm] = dict(case, program=program, options=options,
                                 total=program + case["archive_bytes"] + options)
            pair["saved"] = pair["hybrid"]["total"] - pair["folded"]["total"]
            rows.append(pair)
    return dict(classification="development screen on exposed enwik9 prefixes",
                accounting="one zipped dual-use program plus archive and forced mode flag",
                builds=builds, comparisons=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", type=Path, nargs="+")
    print(json.dumps(score(parser.parse_args().logs), indent=2))
