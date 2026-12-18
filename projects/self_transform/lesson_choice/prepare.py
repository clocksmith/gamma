"""Partition support from future requests before any lesson comparison."""
import json
from pathlib import Path
import sys

from lessons import by_job, series
from common import inputs, sha, check, write
from policy import read_rows


def prepare(root, where, phase):
    check(phase in ('teaching', 'evaluation'), 'phase')
    name = 'teach' if phase == 'teaching' else 'test'
    pins = json.loads((Path(__file__).resolve().parents[1]/'readouts/CASES.json').read_bytes())
    for path in (name+'.jsonl', name+'.json'):
        check(sha(root/path) == pins[path], 'case binding')
    seq = series(phase)
    rows = inputs(root/(name+'.jsonl'), name)
    plain = root/name/'local/local.jsonl'
    check(sha(plain) == json.loads((plain.parent/'receipt.json').read_bytes())['choices'], 'plain rows')
    local = read_rows(plain, seq)
    key = json.loads((root/(name+'.json')).read_bytes())
    support = {k for ids in by_job(seq).values() for k in ids[:6]}
    feedback = {}
    future = []
    for r, p in zip(rows, local, strict=True):
        rid = r['id']
        if rid in support:
            feedback.setdefault(rid[:3], []).append(
                dict(id=rid, item=r['item'], label=key[rid], gap=p['gap']))
        else:
            future.append(r)
    check(len(feedback) == 20 and len(future) == len(support) == 120, 'coverage')
    where.mkdir(mode=0o700)
    write(where/'support.json', feedback)
    write(where/'requests.json', future)


if __name__ == '__main__':
    prepare(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
