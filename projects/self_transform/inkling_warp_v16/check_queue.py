"""Keep two jobs across the first three independently shuffled feedback rounds."""
from pathlib import Path
import json
import sys

from chronology import digest, packed

QUEUE = 'c2022d211cfa192dfed4480ebd0fbfd4f9de709da19e660f1d110c323687987e'


def select(full):
    assert __debug__ and digest(full) == QUEUE
    src = json.loads(full)
    cases = src['cases']
    selected = {c['job'] for c in cases[:2]}
    keep = [i for i, row in enumerate(cases[:60]) if row['job'] in selected]
    assert len(selected) == 2 and len(keep) == 6 and max(keep) < len(src['feedback'])
    for r in range(3):
        assert {cases[i]['job'] for i in keep if i//20 == r} == selected
    src.update(mode='smoke', cases=[dict(cases[i], near=[]) for i in keep],
               feedback=[src['feedback'][i] for i in keep[:4]])
    return keep, packed(src)


if __name__ == '__main__':
    if not __debug__: raise SystemExit('Enable assertions')
    indices, raw = select(Path(sys.argv[1]).read_bytes())
    with Path(sys.argv[2]).open('xb') as f:
        f.write(raw)
    print(indices, digest(raw))
