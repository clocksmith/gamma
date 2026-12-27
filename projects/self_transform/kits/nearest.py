"""A cheap solver without a model: the answer of the most similar solved case. usage: nearest.py EXAMPLES.jsonl REQUESTS.jsonl OUT.json

Similar means the cosine over words, numbers and three-letter pieces, each weighted by how rare it is among the solved cases. A tie goes to the earlier case.
"""
from collections import Counter, defaultdict
import json
from math import log, sqrt
from pathlib import Path
import re
import sys


def pieces(message):
    text = message.lower()
    joined = f" {' '.join(re.findall('[a-z0-9]+', text))} "
    return Counter(re.findall('[a-z0-9]+', text)) + Counter('~' + joined[i:i + 3] for i in range(len(joined) - 2))


def index(examples):
    bags = [pieces(e['message']) for e in examples]
    seen = Counter(p for b in bags for p in b)
    rare = {p: log((1 + len(bags))/n) for p, n in seen.items()}
    where = defaultdict(list)
    for n, b in enumerate(bags):
        size = sqrt(sum((c*rare[p])**2 for p, c in b.items()))
        for p, c in b.items():
            where[p].append((n, c*rare[p]/size))
    return rare, where


def nearest(examples, found, message):
    rare, where = found
    score = Counter()
    for p, c in pieces(message).items():
        for n, w in where.get(p, ()):
            score[n] += c*rare[p]*w
    return examples[min(score, key=lambda n: (-score[n], n))]['kit'] if score else ''


def main(examples, requests, out):
    examples, requests = ([json.loads(x) for x in Path(p).read_text().splitlines()] for p in (examples, requests))
    found = index(examples)
    with Path(out).open('x') as file:
        json.dump({r['id']: nearest(examples, found, r['message']) for r in requests}, file, indent=1)


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
