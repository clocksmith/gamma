#!/usr/bin/env python3
"""Standalone compiler from any `dictionary.json` + `question.json` to an untrusted
`SBY1` yes-witness for the formally verified Lean 4 checker (`sixbit-lean-check --yes-raw`).

Zero imports from any solver. Finds exact two-file occurrence witnesses `(f1, off1, f2, off2)`
and exact DP parses for every file, then emits `SBY1` tokens. Any bug or forgery here is
caught by `SixBitLean.verifyYes_sound` in Lean 4 core.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path


def build_yes_witness_tokens(programs: list[str], dictionary: list[str]) -> list[str]:
    # Deduplicate preserving order
    seen: set[str] = set()
    D: list[str] = []
    for e in dictionary:
        if e not in seen:
            seen.add(e)
            D.append(e)

    # Index dictionary by first char for fast DP parsing
    by_first: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for idx, e in enumerate(D):
        if e:
            by_first[e[0]].append((idx, e))

    # Find two distinct-file occurrence locations for every multi-char entry
    share_locs: list[tuple[int, int, int, int]] = []
    for e in D:
        if len(e) >= 2:
            hits: list[tuple[int, int]] = []
            for fi, text in enumerate(programs):
                off = text.find(e)
                if off != -1:
                    hits.append((fi, off))
                    if len(hits) == 2:
                        break
            if len(hits) == 2:
                share_locs.append((hits[0][0], hits[0][1], hits[1][0], hits[1][1]))
            else:
                share_locs.append((0, 0, 0, 0))  # will be rejected by Lean 4!
        else:
            share_locs.append((0, 0, 0, 0))

    # Exact DP parse for every file
    parses: list[list[int]] = []
    for text in programs:
        n = len(text)
        prev: list[tuple[int, int] | None] = [None] * (n + 1)
        prev[0] = (-1, -1)
        for i in range(n):
            if prev[i] is None:
                continue
            for idx, e in by_first.get(text[i], ()):
                j = i + len(e)
                if j <= n and prev[j] is None and text.startswith(e, i):
                    prev[j] = (i, idx)
        if prev[n] is None:
            parses.append([])  # will be rejected by Lean 4!
        else:
            seq: list[int] = []
            cur = n
            while cur > 0:
                pi, idx = prev[cur]  # type: ignore[misc]
                seq.append(idx)
                cur = pi
            seq.reverse()
            parses.append(seq)

    toks: list[str] = ["SBY1", str(len(D))]
    for e, (f1, o1, f2, o2) in zip(D, share_locs):
        cps = [ord(ch) for ch in e]
        toks.append(str(len(cps)))
        toks.extend(str(cp) for cp in cps)
        toks.extend([str(f1), str(o1), str(f2), str(o2)])
    toks.append(str(len(parses)))
    for seq in parses:
        toks.append(str(len(seq)))
        toks.extend(str(x) for x in seq)
    return toks


def main() -> int:
    if len(sys.argv) != 4:
        print("Usage: compile_yes_witness.py <question.json> <dictionary.json> <out.sby>", file=sys.stderr)
        return 2
    q = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    D = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    toks = build_yes_witness_tokens(q["programs"], D)
    out = Path(sys.argv[3])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(" ".join(toks) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
