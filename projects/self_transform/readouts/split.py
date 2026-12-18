"""Require agreement before split. Only public training inputs go to the first worker."""
from collections import Counter
import json
from pathlib import Path
import sys

from common import order, compact, write, inputs, sha, check


def split(base, dest):
    author = base / 'author'
    judge = base / 'judge'
    check(sha(author/'inputs.jsonl') == sha(judge/'final.jsonl'), 'different judgments')
    rows = list(map(json.loads, (author/'inputs.jsonl').read_text().splitlines()))
    data = {row['id']: row for row in rows}
    ids = order()
    check(len(rows) == 480 and set(data) == set(sum(ids.values(), [])), 'coverage')
    check(len({(r['question'], r['item']) for r in rows}) == 480, 'duplicate request')
    check(len({r['question'] for r in rows}) == 40, 'job definitions')
    gold = json.loads((author/'labels.json').read_text())
    other = json.loads((judge/'labels.json').read_text())
    ambiguous = json.loads((judge/'ambiguous.json').read_text())
    check(set(data) == set(gold) == set(other) and set(ambiguous) <= set(data), 'key coverage')
    check(set(gold.values()) == {'Yes', 'No'} == set(other.values()), 'invalid answer')
    disputes = sorted(set(ambiguous) | {k for k in data if gold[k] != other[k]})
    if disputes:
        print('Disputed IDs only', disputes)
        raise ValueError('Clarify and adjudicate before proceeding')
    for job in {key[:3] for key in data}:
        labels = Counter(gold[k] for k in data if k[:3] == job)
        check(len(labels) == 2 and min(labels.values()) >= 3, 'coverage by answer')
        check(len({v['question'] for k, v in data.items() if k[:3] == job}) == 1, 'question changed')
    dest.mkdir(mode=0o700)
    for phase, keys in [('teach', ids['lens'] + ids['learn']), ('test', ids['test'])]:
        name = dest / (phase + '.jsonl')
        name.write_text(''.join(compact(data[k]) for k in keys))
        inputs(name, phase)
        write(dest/(phase+'.json'), {k: gold[k] for k in keys})
    files = [dest/n for n in ('teach.jsonl', 'test.jsonl', 'teach.json', 'test.json')]
    paths = [author/'inputs.jsonl', author/'labels.json', judge/'labels.json', judge/'ambiguous.json']
    manifest = {f.name: sha(f) for f in files}
    manifest.update({str(p.relative_to(base)): sha(p) for p in paths})
    write(dest/'pins.json', manifest)
    print(compact(manifest))


if __name__ == '__main__':
    split(Path(sys.argv[1]), Path(sys.argv[2]))
