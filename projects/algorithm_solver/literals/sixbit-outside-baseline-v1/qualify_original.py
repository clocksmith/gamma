#!/usr/bin/env python3
"""Verify the archived engine's raw-byte and W2 budget adapter."""
import argparse
import json
from pathlib import Path

from run_original import solve

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    long_word = "".join(chr(code) for code in range(0x180, 0x180 + 81))
    cases = [
        ("newline", ["a\nbc", "x\nby"], 5),
        ("one-file-repeat", ["aaaa", "bbb"], 2),
        ("two-files", ["abcd", "abce"], 3),
        ("whole-input", ["ab", "abc"], 3),
        ("crlf-utf8", ["x\r\néa", "y\r\néb"], 5),
        ("utf8-byte-cap", ["x" + long_word, long_word + "y"], 4),
    ]
    for name, programs, optimum in cases:
        result = solve(args.original, programs, args.out / name, 20)
        print(json.dumps({"case": name, "expected": optimum, "result": result}), flush=True)
        assert result["reported_lower_bound"] == optimum and len(result["dictionary"] or []) == optimum, name
