"""Recount from published choices. Only this step uses later labels."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
PINS = {n: h for h, n in (s.split() for s in (ROOT / "INPUTS.sha256").read_text().splitlines())}
NAMES = ('none', 'all', 'corrections', 'confirmations')


def pinned(name):
    data = (ROOT / name).read_bytes()
    if sha256(data).hexdigest() != PINS[name]:
        raise ValueError('changed input ' + name)
    return data


def recount(data):
    pinned('../inkling_warp_v16/chronology.py')
    sys.path.insert(0, str(ROOT.parent / 'inkling_warp_v16'))
    from chronology import order
    schedule = order()
    grades = list(map(json.loads, pinned('../local_selection/grades.jsonl').splitlines()))
    assert [g['id'] for g in grades] == [v[2] for v in schedule[320:]]
    records = data['records']
    assert list(records) == sorted(set(j for _, j, _ in schedule))
    totals = {k: Counter() for k in NAMES}
    lessons = {}
    effects = {k: Counter() for k in NAMES[2:]}
    votes = []
    for job, record in records.items():
        indices = [i for i, (_, j, _) in enumerate(schedule) if j == job]
        assert record['teaching'] == indices[:16] and record['later'] == indices[16:]
        flags = record['corrections']
        assert len(flags) == 16 and all(type(b) is bool for b in flags)
        kept = [0, 16, sum(flags), 16-sum(flags)] + [15]*16
        assert record['bytes'] == [288 + 3856*n for n in kept]
        truth = [grades[i-320]['truth'] for i in indices[16:]]
        prediction = record['outputs']
        assert len(prediction) == 20
        for arm, guesses in enumerate(prediction):
            assert len(guesses) == 8 and all(g in ('00', '01', '10', '11') for g in guesses)
            votes.extend(guesses)
            if arm < 4:
                counted = totals[NAMES[arm]]
                counted.update(lessons=kept[arm], file_bytes=record['bytes'][arm])
                for y, guess, plain in zip(truth, guesses, prediction[0], strict=True):
                    counted.update(correct=int(guess == y), repairs=int(guess == y != plain),
                                   losses=int(guess != y == plain))
                continue
            kind = 'corrections' if flags[arm-4] else 'confirmations'
            lesson_id = schedule[indices[arm-4]][2]
            changed, fixes, losses = [], [], []
            for i, y, with_it, without in zip(indices[16:], truth, prediction[1], guesses, strict=True):
                if with_it != without:
                    uid = schedule[i][2]
                    changed.append(uid)
                    if with_it == y:
                        fixes.append(uid)
                    if without == y:
                        losses.append(uid)
            net = len(fixes)-len(losses)
            effects[kind].update(positive=int(net > 0), neutral=int(net == 0), negative=int(net < 0),
                                 changed=len(changed), unchanged_lessons=int(not changed),
                                 fixes=len(fixes), losses=len(losses))
            if changed:
                lessons[lesson_id] = dict(kind=kind, changed=changed, fixes=fixes, losses=losses)
    digest = sha256(''.join(votes).encode()).hexdigest()
    assert len(votes) == 3200 and digest == data['digest']
    assert totals['none']['correct'] == 101 and totals['all']['correct'] == 104
    return dict(digest=digest, controls=totals, effects=effects, changed_lessons=lessons)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    result = recount(json.loads(Path(sys.argv[1]).read_bytes()))
    print(json.dumps(result, indent=2, sort_keys=True))
