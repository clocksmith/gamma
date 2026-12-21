"""Read swift/write/PLAN.md: does a compact file stand in for Swift rank 4 on questions rank 4 has already answered?

usage: read.py KEY.json REQUESTS.jsonl LOCKED_RUN WRITE_RUN
LOCKED_RUN holds more.py's stock/ and r4/ calls, WRITE_RUN write.py's. Only the questions the write run answered are read.
"""
import json
from pathlib import Path
import random
import sys

KEEP = 0.75
COUNT, LANES = 120, 12


def load(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines()]


def by_id(path):
    """Calls by id. A repeated id is an error."""
    rows = load(path)
    found = {r['id']: r for r in rows}
    if len(found) != len(rows):
        raise ValueError('repeated ids in ' + str(path))
    return found


def spread(a, b, ids):
    """Steps of a minus steps of b, a question: the middle 95% when the question types are drawn again with replacement (more/grade.py)."""
    kinds = {}
    for i in ids:
        kinds.setdefault(i.split('-')[0], []).append(a[i]['steps'] - b[i]['steps'])
    pick, names, means = random.Random(1), sorted(kinds), []
    for _ in range(10000):
        drawn = [d for k in pick.choices(names, k=len(names)) for d in kinds[k]]
        means.append(sum(drawn) / len(drawn))
    means.sort()
    return [means[250], means[9749]]


def same(a, b):
    return (a['choice'], a['steps'], a['think']) == (b['choice'], b['steps'], b['think'])


def read(key, options, locked, run):
    stock, r4 = by_id(Path(locked)/'stock'/'calls.jsonl'), by_id(Path(locked)/'r4'/'calls.jsonl')
    run = Path(run)
    files = sorted(p.name for p in run.iterdir() if p.is_dir() and p.name not in ('stock', 'r4'))
    calls = {f: by_id(run/f/'calls.jsonl') for f in files}
    ids = sorted(calls[files[0]])
    if any(set(c) != set(ids) for c in calls.values()) or not set(ids) <= set(stock):
        raise ValueError('questions differ')
    replay = {}
    for name, base in (('stock', stock), ('r4', r4)):
        again = by_id(run/name/'calls.jsonl')
        replay[name] = dict(same=sum(same(again[i], base[i]) for i in again), of=len(again))

    def right(c):
        return {i for i in ids if options[i][c[i]['choice']] == key[i]}

    def steps(c):
        return sum(c[i]['steps'] for i in ids)

    base_right, base_steps, teacher_steps = right(stock), steps(stock), steps(r4)
    saving = base_steps - teacher_steps
    out = dict(questions=len(ids), stock=dict(right=len(base_right), steps=base_steps),
               r4=dict(right=len(right(r4)), steps=teacher_steps, gained=len(right(r4) - base_right), lost=len(base_right - right(r4)),
                       interval=spread(r4, stock, ids)),
               replay=replay, files={})
    for f in files:
        c, receipt = calls[f], json.loads((run/f/'receipt.json').read_text())
        good, low_high = right(c), spread(c, stock, ids)
        gained, lost = len(good - base_right), len(base_right - good)
        out['files'][f] = dict(
            bytes=receipt['edit_bytes'], directions=receipt['directions'], right=len(good), gained=gained, lost=lost, steps=steps(c),
            share_of_stock=steps(c) / base_steps, share_of_saving=(base_steps - steps(c)) / saving, interval=low_high,
            same_choice_as_r4=sum(c[i]['choice'] == r4[i]['choice'] for i in ids), against_r4=dict(gained=len(good - right(r4)), lost=len(right(r4) - good)),
            cut=sum(c[i]['think']['started'] and not c[i]['think']['closed'] for i in ids), opened=sum(c[i]['think']['started'] for i in ids),
            close=lost - gained <= 3, saves=low_high[1] < 0, keeps=base_steps - steps(c) >= KEEP * saving)
        out['files'][f]['stands_in'] = all(out['files'][f][k] for k in ('close', 'saves', 'keeps'))
    valid = len(ids) == COUNT and all(r['same'] == r['of'] == LANES for r in replay.values())
    standing = sorted((v['bytes'], f) for f, v in out['files'].items() if v['stands_in'])
    out['valid'] = valid
    out['chosen'] = (standing[0][1] if standing else None) if valid else None
    return out


if __name__ == '__main__':
    key = json.loads(Path(sys.argv[1]).read_text())
    options = {r['id']: r['options'] for r in load(sys.argv[2])}
    print(json.dumps(read(key, options, sys.argv[3], sys.argv[4]), indent=1))
