"""Regrade the packed votes, including interactions and equal-count controls."""
from fractions import Fraction
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import subprocess
import sys
import zlib

import numpy as np

from sets import BITS, INDEX, MASKS, N, pinned, require

HERE = Path(__file__).resolve().parent


def mean(x):
    return Fraction(int(x.sum()), len(x))


def attribution(values):
    weights = [Fraction(1, 16*comb(15, k)) for k in range(16)]
    result = []
    for i in range(16):
        total = Fraction()
        for k, selected in enumerate(INDEX[:16]):
            before = selected[BITS[selected, i] == 0]
            require(len(before) == comb(15, k), 'subset coverage')
            total += weights[k]*int((values[before+(1<<i)]-values[before]).sum())
        result.append(total)
    require(sum(result) == int(values[-1]-values[0]), 'nonadditive attribution')
    return result


def analyze(words, flags, target):
    first, second = words[:, None] >> np.arange(8), words[:, None] >> np.arange(8, 16)
    correct = ((first & 1) == target[:, 0]) & ((second & 1) == target[:, 1])
    score = correct.sum(axis=1)
    k = sum(flags)
    c = sum(int(flag) << i for i, flag in enumerate(flags))
    require(0 < k <= 8, 'cannot match counts')
    pure = INDEX[k][(MASKS[INDEX[k]] & c) == 0]
    require(len(pure) == comb(16-k, k), 'missed pure sets')
    keep = dict(none=[0], all=[N-1], corrections_only=[c], confirmations_only=[N-1-c],
                matched_confirmations=pure, matched_uniform=INDEX[k])
    metrics = {}
    for name, ix in keep.items():
        good = correct[ix]
        metrics[name] = dict(correct=mean(score[ix]), repairs=mean(good & ~correct[0]),
                             losses=mean(~good & correct[0]))
        require(metrics[name]['correct'] == int(score[0])+metrics[name]['repairs']-metrics[name]['losses'],
                'invalid net')
    credits = attribution(score)
    return dict(n=k, arms=metrics, curve=[mean(score[ix]) for ix in INDEX], credit=credits,
                shapley={label: sum(v for v, b in zip(credits, flags, strict=True) if b == val)
                         for val, label in [(True, 'corrections'), (False, 'confirmations')]})


def summarize(path):
    old = json.loads(pinned('../lesson_removal/predictions.json'))['records']
    grades = list(map(json.loads, pinned('../local_selection/grades.jsonl').splitlines()))
    raw = zlib.decompress(path.read_bytes())
    words = np.frombuffer(raw, '<u2').reshape(20, N)
    other = json.loads(subprocess.check_output([sys.executable, '-I', '-B', HERE/'independent.py', path]))
    digest = sha256(raw).hexdigest()
    require(other['uncompressed_sha256'] == digest, 'different votes')
    jobs = {}
    for i, job in enumerate(sorted(old)):
        row = old[job]
        target = np.array([[int(t) for t in grades[ix-320]['truth']] for ix in row['later']])
        stats = analyze(words[i], row['corrections'], target)
        check = other['jobs'][job]
        for k, v in stats['arms'].items():
            require(v['correct'] == Fraction(check['correct'][k]), job+' '+k)
        for k, v in stats['shapley'].items():
            require(v == Fraction(check['shapley'][k]), job+' '+k)
        jobs[job] = stats
    totals = {k: {m: sum(row['arms'][k][m] for row in jobs.values())
                  for m in ('correct', 'repairs', 'losses')} for k in jobs['j01']['arms']}
    credit = {k: sum(row['shapley'][k] for row in jobs.values())
              for k in ('corrections', 'confirmations')}
    curve = [sum(row['curve'][i] for row in jobs.values()) for i in range(17)]
    count = sum(row['n'] for row in jobs.values())
    require((count, sum(credit.values()), curve[0], curve[-1]) == (97, 3, 101, 104), 'old controls')
    return dict(jobs=jobs, totals=totals, shapley=credit, uniform_curve=curve, digest=digest,
                per_lesson={k: v/(count if k == 'corrections' else 320-count) for k, v in credit.items()},
                jobs_vs_confirmations=other['corrections_vs_matched_confirmations'])


if __name__ == '__main__':
    print(json.dumps(summarize(Path(sys.argv[1])), default=str, sort_keys=True, indent=2))
