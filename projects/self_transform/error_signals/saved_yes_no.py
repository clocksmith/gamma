"""Does Inkling's own Yes or No about its query rank errors better than plain confidence? Saved development answers only, nothing is asked anew.

usage: saved_yes_no.py DEV    (record.py's OUT with groups.json, runs.json and marks.json)

The reviewer froze scores, order, budget, resampling and wording before anything here was computed. The marks were open since 2026-12-24, so
this is exploratory. Higher is riskier. Queries that fail or return nothing come first, by ID. The others follow by falling risk, and ties by
ID and then by place in the draw.
"""
from hashlib import sha256
import json
from pathlib import Path
import platform
import sys

import numpy as np

import read_g1

SEED, DRAWS = 20261230, 10_000
PAIRS = (('S', 'E'), ('S', 'L'), ('B', 'L'), ('S', 'Eend'))
NAMES = dict(S='Yes minus No, turned round', E='entropy of the last written token', L='minus the log-probability of the whole query', B='ranks of S and L added', Eend='entropy at the closing token')


def midrank(x):
    _, place, count = np.unique(x, return_inverse=True, return_counts=True)
    last = np.cumsum(count)
    return (last - (count - 1) / 2)[place]


def measure(risk, wrong, dead, order):
    """Errors found in the first quarter, and the mean share of wrong answers among the k safest live ones. `order` is each row's place by ID and draw."""
    budget, gone, live = round(len(wrong) / 4), np.flatnonzero(dead), np.flatnonzero(~dead)
    gone, live = gone[np.argsort(order[gone])], live[np.lexsort((order[live], -risk[live]))]
    found = int(wrong[np.concatenate([gone, live])[:budget]].sum())
    safest = wrong[live[::-1]]
    return found, float((np.cumsum(safest) / np.arange(1, len(live) + 1)).mean())


def both(scores, wrong, dead, name):
    order = np.empty(len(wrong), int)
    order[np.lexsort((np.arange(len(wrong)), name))] = np.arange(len(wrong))
    risk = dict(scores, B=np.zeros(len(wrong)))
    risk['B'][~dead] = midrank(scores['S'][~dead]) + midrank(scores['L'][~dead])
    return {k: measure(risk[k], wrong, dead, order) for k in NAMES}


def differences(m):
    """Positive favours the first: more found, and a smaller area."""
    return [(m[a][0] - m[b][0], m[b][1] - m[a][1]) for a, b in PAIRS]


def verdict(seen, low, high):
    if min(*seen, *low) > 0:
        return 'First consistently ranked errors better here on both measures across database resamples.'
    if max(*seen, *high) < 0:
        return 'Second consistently ranked errors better here on both measures across database resamples.'
    return 'No consistent two-measure advantage here.'


def read(folder):
    ids, rows, raw = read_g1.load(folder)
    seen = [r['seen'] for r in raw]
    if len(ids) != 1217 or len(np.unique(rows.database)) != 36 or rows.wrong.sum() != 349 or not rows.wrong[rows.dead].all() or rows.dead.sum() != 85:
        raise ValueError('not the published answers')
    if any(r['sure'] is None or not np.isfinite(r['sure']) for r in raw) or any(len(v) != r['answer_tokens'] + int(r['ended']) for r in raw for v in r['seen'].values()):
        raise ValueError('a missing score or a trace of the wrong length')
    if any(r['answer_tokens'] < 1 for r, d in zip(raw, rows.dead) if not d):
        raise ValueError('a live answer without a token')
    scores = dict(S=np.array([-r['sure'] for r in raw]), L=np.array([-np.sum(np.array(s['logp'], float)) for s in seen]),
                  E=np.array([s['entropy'][max(r['answer_tokens'], 1) - 1] for r, s in zip(raw, seen)]), Eend=np.array([s['entropy'][-1] for s in seen]))
    name = np.unique(np.array(ids), return_inverse=True)[1]
    return scores, rows.wrong, rows.dead, name, rows.database, sum(r['asked'] for r in raw)


def main(folder):
    scores, wrong, dead, name, database, asked = read(folder)
    here = both(scores, wrong, dead, name)
    if here['S'][0] != 185 or here['L'][0] != 193:
        raise ValueError(f"published counts not met: {here['S'][0]} and {here['L'][0]}")
    places = np.unique(database)
    at = {d: np.flatnonzero(database == d) for d in places}
    drawn = np.random.default_rng(SEED).choice(places, size=(DRAWS, 36), replace=True)
    many = np.array([differences(both({k: v[i] for k, v in scores.items()}, wrong[i], dead[i], name[i])) for i in (np.concatenate([at[d] for d in one]) for one in drawn)])
    low, high = np.percentile(many, [2.5, 97.5], axis=0, method='linear')
    budget, total = round(len(wrong) / 4), int(wrong.sum())
    out = dict(answers=len(wrong), wrong=total, live=int((~dead).sum()), reviewed=budget, seed=SEED, draws=DRAWS, python=platform.python_version(), numpy=np.__version__,
               marks=sha256((folder / 'marks.json').read_bytes()).hexdigest(), extra_tokens_for_yes_or_no=asked,
               scores={k: dict(what=NAMES[k], found=f, missed=total - f, false_alarms=budget - f, area=round(a, 5)) for k, (f, a) in here.items()}, contrasts={})
    for n, ((a, b), seen) in enumerate(zip(PAIRS, differences(here))):
        out['contrasts'][f'{a} against {b}'] = dict(found=seen[0], found_95=[float(x) for x in (low[n, 0], high[n, 0])], area=round(seen[1], 5), area_95=[round(float(x), 5) for x in (low[n, 1], high[n, 1])],
                                                    says='sensitivity only' if b == 'Eend' else verdict(seen, low[n], high[n]))
    return out


if __name__ == '__main__':
    print(json.dumps(main(Path(sys.argv[1])), indent=1))
