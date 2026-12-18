"""Shared input contract. Held-out labels never enter either inference worker."""
from hashlib import sha256
import json
from pathlib import Path
import re
from time import monotonic_ns as clock


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def compact(value):
    return json.dumps(value, allow_nan=False, separators=(',', ':'), sort_keys=True) + '\n'


def sha(path):
    h = sha256()
    with Path(path).open('rb') as file:
        while data := file.read(4 << 20):
            h.update(data)
    return h.hexdigest()


def order_key(value):
    return sha256(('readouts-1/' + value).encode()).digest()


def order():
    jobs = sorted((f'j{j:02d}' for j in range(1, 41)), key=order_key)
    items = {j: sorted((f'{j}-{i:02d}' for i in range(1, 13)), key=order_key) for j in jobs}
    result = {}
    for name, group in [('lens', jobs[:8]), ('learn', jobs[8:20]), ('test', jobs[20:])]:
        result[name] = [items[j][t] for t in range(12)
                        for j in sorted(group, key=lambda key: order_key(f'{t}/{key}'))]
    return result


def inputs(file, phase):
    rows = [json.loads(line) for line in Path(file).read_text().splitlines()]
    expected = order()
    if phase != 'practice':
        ids = expected['lens'] + expected['learn'] if phase == 'teach' else expected['test']
        check([q['id'] for q in rows] == ids, 'wrong split or sequence')
    else:
        check(len(rows) == 4 and all(x['id'].startswith('p') for x in rows), 'practice')
    for q in rows:
        check(set(q) == {'id', 'question', 'item'}, 'unexpected fields')
        for s in (q['item'], q['question']):
            check(re.fullmatch(r'[ -~]+', s) and '<|' not in s and '|>' not in s, 'text')
    return rows


def instruction(r):
    return ('Answer Yes or No. Use only this rule and item.\n' + r['question']
            + '\nItem: ' + r['item'])


def write(path, obj):
    with Path(path).open('x') as file:
        file.write(compact(obj))


def log(path, record):
    with Path(path).open('a') as file:
        file.write(compact(record))
