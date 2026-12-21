"""Read COST.md's screen with its fixed readings.

usage: cost_read.py KEY.json STOCK1_THINK.jsonl RUN_FOLDER... Each RUN_FOLDER holds cost.py's arm folders (answers.jsonl, receipt.json).
stock-think must give stock1's locked thinking replies; `replay` counts how many it does, and nothing is passed unless all 40 do.

keeps      38 or more of 40 right, at most 2 net losses to stock-think
less       fewer decode steps than the other arm, and the middle 95% of 10,000 resamples of the 16 twin pairs and 8 single ledgers
           puts the mean gap per ledger below zero
passes     core-think keeps the answers, takes fewer steps than stock-think (less) in fewer serving seconds, and takes fewer steps
           than every rival arm that also keeps the answers
practice   fewshot gets 28 or more right at once
"""
import json
from pathlib import Path
import random
import sys

from grade import grade
from pairs import answers, compare

RIVALS = ('stock-0.1', 'stock-brief')


def rows(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines()]


def by_id(path):
    """Replies by id. A repeated id is an error, not a silent overwrite."""
    lines = rows(path)
    found = {r['id']: r for r in lines}
    if len(found) != len(lines):
        raise ValueError('repeated ids in ' + str(path))
    return found


def units(key):
    """Twin pairs and single ledgers, the units a resample draws."""
    out = {}
    for i, k in key.items():
        out.setdefault(k['pair'] or i, []).append(i)
    return list(out.values())


def interval(key, a, b, draws=10_000):
    """The middle 95% of the mean step gap a - b per ledger, over resamples of whole units."""
    gap = {i: a[i]['steps'] - b[i]['steps'] for i in key}
    groups = units(key)
    rng = random.Random(0)
    means = []
    for _ in range(draws):
        picked = [i for _ in groups for i in rng.choice(groups)]
        means.append(sum(gap[i] for i in picked) / len(picked))
    means.sort()
    return means[int(0.025 * draws)], means[int(0.975 * draws) - 1]


def read(key, locked, folders):
    arms = {}
    for folder in folders:
        for d in sorted(Path(folder).iterdir()):
            if (d/'receipt.json').exists():
                arms[d.name] = d
    said = {a: by_id(d/'answers.jsonl') for a, d in arms.items()}
    graded = {a: grade(key, list(said[a].values())) for a, d in arms.items()}
    base = 'stock-think'
    out = {}
    for a, d in arms.items():
        good, table = graded[a]
        receipt = json.loads((d/'receipt.json').read_text())
        lost = len(graded[base][0]['trimmed'] - good['trimmed'])
        gained = len(good['trimmed'] - graded[base][0]['trimmed'])
        out[a] = dict(right=table['trimmed'], letter=table['letter'], answerable=table['answerable']['trimmed'],
                      unanswerable=table['unanswerable'], readable=compare(key, answers(arms[base]/'answers.jsonl'), answers(d/'answers.jsonl'))['readable'],
                      gained=gained, lost=lost, steps=table['steps'], thought_tokens=table['thought_tokens'],
                      opened=sum(r['think']['started'] for r in said[a].values()), closed=sum(r['think']['closed'] for r in said[a].values()),
                      cut=table['cut'], serve_ns=receipt['serve_ns'], serve_s=round(receipt['serve_ns'] / 1e9, 1), switch_s=round(receipt['switch_ns'] / 1e9, 2),
                      keeps=table['trimmed'] >= 38 and lost - gained <= 2)
    core = 'core-think'
    before = {r['id']: r['answer'] for r in rows(locked)}
    out['replay'] = sum(said[base][i]['answer'] == before[i] for i in key) if base in said else None
    if core in out:
        def less(other):
            low, high = interval(key, said[core], said[other])
            return dict(steps=out[core]['steps'] - out[other]['steps'], interval=[low, high],
                        less=out[core]['steps'] < out[other]['steps'] and high < 0)
        out['core-against'] = {o: less(o) for o in (base, *RIVALS) if o in out}
        rivals = [o for o in RIVALS if o in out and out[o]['keeps']]
        complete = set(RIVALS) <= set(out) and out['replay'] == len(key)
        out['passes'] = (complete and out[core]['keeps'] and out['core-against'][base]['less'] and out[core]['serve_ns'] < out[base]['serve_ns']
                         and all(out['core-against'][o]['less'] for o in rivals)) if complete else None
        out['rivals_that_keep'] = rivals
    if 'fewshot' in out:
        out['practice'] = out['fewshot']['right'] >= 28
    return out


if __name__ == '__main__':
    print(json.dumps(read(json.loads(Path(sys.argv[1]).read_text()), sys.argv[2], sys.argv[3:]), indent=1))
