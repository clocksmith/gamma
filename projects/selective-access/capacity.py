"""Find the boundary of W2_cap160 with the existing solver and raw-file Lean checks."""

import json
import os
import subprocess
import sys
from pathlib import Path
from corpus import corpus, digest

ROOT = Path(__file__).resolve().parent.parent / "sixbit-v3"
sys.path.insert(0, str(ROOT / "solver"))
from sixbit_v3_solver import solve_peel_dag, compute_rank_kernel, forced_blocks_w2


def check(files, directory):
    directory.mkdir(parents=True, exist_ok=True)
    programs = [v[0].decode() for v in files.values()]
    raw = []
    for i, (data, _, _) in enumerate(files.values()):
        path = directory / f"{i}.src"
        path.write_bytes(data)
        raw.append(str(path.resolve()))
    letters = sorted(set("".join(programs)))
    rank = max(
        compute_rank_kernel(forced_blocks_w2(programs), letters, p, b)[0]
        for p, b in [(1000000007, 2), (998244353, 3), (3, 2)]
    )
    rule = "W2_cap160"
    tried = []

    def probe(budget):
        dest = directory / str(budget)
        dest.mkdir(exist_ok=True)
        q = dest / "question.json"
        q.write_text(
            json.dumps(dict(rule=rule, budget=budget, programs=programs, raw_files=raw))
        )
        answer = solve_peel_dag(programs, rule, budget, timeout_s=8)
        for k in ("dictionary", "certificate"):
            if k in answer:
                (dest / f"{k}.json").write_text(json.dumps(answer.pop(k)))
        (dest / "answer.json").write_text(json.dumps(answer))
        if answer["answer"] not in ("yes", "no"):
            tried.append(dict(budget=budget, answer="unknown"))
            return None
        row = json.loads(
            subprocess.check_output(
                [
                    sys.executable,
                    "-B",
                    ROOT / "benchmark/check_sixbit_v3_lean.py",
                    q,
                    dest,
                    "--keep",
                ],
                env={**os.environ, "SIXBIT_V3_ROOT": str(ROOT)},
                timeout=90,
            )
        )
        if not row["accepted"] or row["raw_input_mode"] != "direct_on_disk":
            raise RuntimeError(row)
        tried.append(
            dict(
                budget=budget,
                **{
                    k: v
                    for k, v in row.items()
                    if not k.endswith("_s") and not k.endswith("_ms")
                },
            )
        )
        return row

    high = probe(len(letters))["dictionary_len"]
    low = 1
    while high > low:
        row = probe(high - 1)
        if not row:
            if rank > low:
                low = probe(rank - 1)["lower_bound"]
            break
        if row["answer"] == "yes":
            high = row["dictionary_len"]
        else:
            low = row["lower_bound"]
            break
    if low > high:
        raise ValueError("inconsistent checks")
    return dict(
        files=[digest(x) for x, _, _ in files.values()],
        alphabet=len(letters),
        rank=rank,
        low=low,
        high=high,
        checks=tried,
    )


if __name__ == "__main__":
    out = Path(sys.argv[1])
    rows = []
    for name, group in corpus(out):
        for n in sorted({1, 2, 4, 8, len(group)}):
            if n > len(group):
                continue
            row = check(dict(list(group.items())[:n]), out / "proofs" / name / str(n))
            print(name, n, row["low"], row["high"], flush=True)
            rows.append(dict(package=name, n=n, **row))
            (out / "capacity.json").write_text(json.dumps(rows, indent=2) + "\n")
