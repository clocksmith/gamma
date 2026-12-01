#!/usr/bin/env python3
"""Exercise W2 before running frozen corpora."""
import argparse
import itertools
import json
from pathlib import Path

from flow_model import check_witness, inventory
from run_scip import solve


def brute(programs, budget):
    universe = {p[i:j] for p in programs for i in range(len(p)) for j in range(i + 1, len(p) + 1)}
    universe = sorted(w for w in universe if w not in programs and len(w.encode()) <= 160
                      and (len(w) == 1 or sum(w in p for p in programs) >= 2))
    return any(check_witness(programs, list(words), budget)
               for size in range(min(budget, len(universe)) + 1)
               for words in itertools.combinations(universe, size))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scip", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    arguments = parser.parse_args()
    samples = [
        ("newline-yes", ["a\nbc", "x\nby"], 5, True),
        ("newline-no", ["a\nbc", "x\nby"], 4, False),
        ("repeated-one-file", ["aaaa", "bbb"], 1, False),
        ("repeated-cross-file", ["abcd", "abce"], 3, True),
        ("whole-input", ["ab", "abc"], 2, False),
        ("crlf-utf8", ["x\r\néa", "y\r\néb"], 5, True),
    ]
    for name, programs, budget, expected in samples:
        assert brute(programs, budget) == expected, name
        result = solve(arguments.scip, programs, arguments.out / name, 5, budget)
        assert result["exact_enabled"] and result["exit"] == 0 and not result["timed_out"], result
        if expected:
            assert result["dictionary_checked"], result
        else:
            assert "infeasible" in result["scip_status"], result
        print(json.dumps({"case": name, "expected_feasible": expected, "result": result}), flush=True)
    shared = "é" * 81
    words = inventory(["a" + shared, shared + "b"])
    assert shared not in words and shared[:-1] in words
    assert check_witness(["a" + shared, shared + "b"], list("abé"), 3)
    print(json.dumps({"case": "utf8-byte-cap", "rejected_bytes": 162, "allowed_bytes": 160}))
