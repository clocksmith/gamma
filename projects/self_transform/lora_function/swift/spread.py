"""Worked out after grading: draw the 40 question types with replacement 10,000 times and take each adapter's total steps over stock's.

Prints the 2.5 and 97.5 percent points. Usage: spread.py RUN
"""
from pathlib import Path
import random
import sys

from grade import BRIEF, load

stock = load(BRIEF/'run'/'full'/'calls.jsonl')
for arm in ('r32', 'r4'):
    kinds = {}
    for a, b in zip(stock, load(Path(sys.argv[1])/arm/'calls.jsonl'), strict=True):
        kinds.setdefault(a['id'].split('-')[0], []).append((a['steps'], b['steps']))
    pick, names, shares = random.Random(1), list(kinds), []
    for _ in range(10000):
        pairs = [p for k in pick.choices(names, k=len(names)) for p in kinds[k]]
        shares.append(sum(b for _, b in pairs) / sum(a for a, _ in pairs))
    shares.sort()
    print(arm, round(shares[250], 3), round(shares[9749], 3))
