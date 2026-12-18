"""Shared request contract for the helper screen. Answer keys never enter a worker."""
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


def inputs(file):
    rows = [json.loads(line) for line in Path(file).read_text().splitlines()]
    check(rows and len({r['id'] for r in rows}) == len(rows), 'request ids')
    for r in rows:
        check(set(r) == {'id', 'options', 'rule', 'item'}, 'unexpected fields')
        check(4 <= len(r['options']) <= 8 and len(set(r['options'])) == len(r['options']), 'options')
        for s in (r['rule'], r['item'], *r['options']):
            check(re.fullmatch(r'[ -~]+', s) and '<|' not in s and '|>' not in s, 'text')
    return rows


def instruction(r):
    return ('Answer with one of: ' + ', '.join(r['options']) + '. Use only this rule and item.\n'
            + r['rule'] + '\nItem: ' + r['item'])


def write(path, obj):
    with Path(path).open('x') as file:
        file.write(compact(obj))


def log(path, record):
    with Path(path).open('a') as file:
        file.write(compact(record))
