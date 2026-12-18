"""Replay the frozen selectors. No later answer key or larger-model outputs here."""
from collections import defaultdict
from hashlib import sha256
from math import exp, isfinite, prod, tanh
from pathlib import Path
from struct import pack, unpack
from time import perf_counter_ns
from zipfile import ZipFile
import json
import sys

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'inkling_warp_v16'
PINS = {name: digest for digest, name in
        (line.split() for line in (HERE / 'INPUTS.sha256').read_text().splitlines())}
CUTOFF = tanh(1.5 / 3)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def checked(name):
    path = SOURCE / name
    require(sha256(path.read_bytes()).hexdigest() == PINS['../inkling_warp_v16/' + name], name)
    return path


def packed(value):
    return (json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':')) + '\n').encode()


def confirm_order():
    checked('chronology.py')
    sys.path.insert(0, str(SOURCE))
    from chronology import order
    return order()


def fit(examples):
    """Primal form of memory.mjs's two-feature confidence-only ridge fit."""
    a, b, d, r, s = 2., 0., 2., 0., 0.
    for gap, label in examples:
        # The original feedback file stores each old signed gap as float32.
        u = tanh(unpack('<f', pack('<f', gap))[0] / 3)
        error = 2 * int(label) - 1 - u
        a += 1
        b += u
        d += u * u
        r += error
        s += u * error
    det = a * d - b * b
    return (d * r - b * s) / det, (a * s - b * r) / det


def select(base, rule, warned, support):
    """A weak but undisputed vote cannot switch the whole answer."""
    take = [warned and a != b and v < CUTOFF for a, b, v in zip(base, rule, support, strict=True)]
    pair = rule if any(take) else base
    bits = ''.join(rule[i] if t else base[i] for i, t in enumerate(take))
    return pair, bits


def records():
    with ZipFile(checked('resident/direct-history.zip')) as archive:
        stream = [x for x in map(json.loads, archive.open('events.jsonl'))
                  if x['event'] in ('predicted', 'feedback') and not x['repeat']]
    rules = json.loads(checked('receipts/ordinary/predictions.json').read_bytes())['rule']
    order = confirm_order()
    require(len(order) == 480 and len(stream) == 960 and set(rules) == {k for _, _, k in order},
            'incomplete input')
    rows = []
    for i, (turn, job, uid) in enumerate(order):
        p, f = stream[2*i:2*i+2]
        require((p['event'], f['event']) == ('predicted', 'feedback')
                and p['i'] == f['i'] == i and p['job'] == job, 'out of order')
        label = f['label']
        require((label in ('00', '01', '10', '11')) if turn < 16 else label is None,
                'unexpected feedback')
        base = ''.join(v['chosen'] for v in p['fields'])
        gaps = [v['scores'][1] - v['scores'][0] for v in p['fields']]
        reader = p['proposed']['small']
        require(len(gaps) == 2 and all(isfinite(g) and g != 0 for g in gaps)
                and base == ''.join(str(int(g > 0)) for g in gaps) == reader['base']
                and reader['steps'] == min(turn, 16), 'invalid base or history')
        require(len(reader['scores']) == 2 and all(map(isfinite, reader['scores'])), 'bad reader')
        rows.append((job, uid, gaps, label, reader['scores'], None if turn < 16 else rules[uid]))
    return rows


def predict(rows):
    earlier = defaultdict(list)
    models = {}
    out = []
    for job, uid, gaps, label, internal, rule in rows:
        if label is not None:
            require(len(earlier[job]) < 16 and job not in models, 'late feedback')
            earlier[job].append((gaps, label))
            continue
        require(len(earlier[job]) == 16, 'missing feedback')
        if job not in models:
            models[job] = [fit((old[j], y[j]) for old, y in earlier[job]) for j in (0, 1)]
        base = ''.join(str(int(g > 0)) for g in gaps)
        signed = [tanh(g / 3) for g in gaps]
        calibrated = [a + (1 + b) * u for (a, b), u in zip(models[job], signed)]
        warned = prod(1 / (1 + exp(-abs(g))) for g in gaps) < .90
        choices = dict(inkling=base, rules=rule, fallback=rule if warned else base)
        for name, scores in [('margin', signed), ('calibrated', calibrated), ('internal', internal)]:
            support = [v if g > 0 else -v for g, v in zip(gaps, scores, strict=True)]
            choices[name + '_whole'], choices[name] = select(base, rule, warned, support)
        out.append(dict(id=uid, warned=warned, choices=choices,
                        calibrated_vote=''.join(str(int(v > 0)) for v in calibrated)))
    return out


def main(folder):
    start = perf_counter_ns()
    rows = records()
    ready = perf_counter_ns()
    predictions = predict(rows)
    done = perf_counter_ns()
    require(len(predictions) == 160, 'wrong panel size')
    for job in sorted({row[0] for row in rows}):
        isolated = predict([row for row in rows if row[0] == job])
        require(isolated == [r for r in predictions if r['id'].split('-')[0] == job],
                'job isolation failed')
    folder.mkdir()
    raw = b''.join(map(packed, predictions))
    (folder / 'predictions.jsonl').write_bytes(raw)
    timing = dict(python=sys.version.split()[0], load_and_validate_ns=ready-start,
                  all_policies_with_calibration_ns=done-ready)
    (folder / 'timing.json').write_bytes(packed(timing))
    print('Saved', len(predictions), 'predictions before grading.', sha256(raw).hexdigest(), timing)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
