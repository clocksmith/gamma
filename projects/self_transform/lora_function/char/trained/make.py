"""Draw 240 new questions on the six operations from the adapter's card, two per cell of ../make.py. usage: make.py SEED FIRST.jsonl REQUESTS.jsonl KEY.json

FIRST is the first draw, whose questions are not used again. Five-letter words may return under another operation: there are only 26.
"""
import json
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import make as first  # noqa: E402


def body(row):
    """The text and the operation with its character or position: what makes a question the same question."""
    return '\n'.join(row['ask'].split('\n')[:2])


def draw(seed, used):
    """Whole grids are redrawn until no question was seen before, then the familiar half of each is kept."""
    rows, key, seen, part, turn = [], {}, set(used), 0, 0
    while part < 2:
        some, answers = first.draw(f'{seed}/{turn}')
        turn += 1
        some = [r for r in some if not answers[r['id']]['new']]
        # The whole grid is dropped, so no single question is picked by hand or by rule.
        if any(body(r) in seen for r in some):
            continue
        seen |= {body(r) for r in some}
        part += 1
        rows += [dict(r, id=f"{r['id']}-{part}") for r in some]
        key |= {f"{r['id']}-{part}": answers[r['id']] for r in some}
    random.Random(f'{seed}/order').shuffle(rows)
    return rows, key


if __name__ == '__main__':
    rows, key = draw(sys.argv[1], {body(json.loads(x)) for x in Path(sys.argv[2]).read_text().splitlines()})
    with Path(sys.argv[3]).open('x') as f:
        f.writelines(json.dumps(r) + '\n' for r in rows)
    with Path(sys.argv[4]).open('x') as f:
        json.dump(key, f, indent=1)
    print(len(rows), 'questions')
