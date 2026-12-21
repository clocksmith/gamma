"""Read the parts screen of LOCATE.md with its fixed readings.

usage: locate_read.py LEDGER_KEY.json NEAR_KEY.json STOCK_LEDGERS.jsonl STOCK_NEAR_THINK.jsonl PART=LEDGERS.jsonl,NEAR.jsonl ...

Ledgers are graded by grade.py and pairs.py against stock at once, nearby questions by char/grade.py against stock after a thought.
The bars are the ones LOCATE.md froze; this file only applies them.
carries   alone it gets 24 or more of 40 at once, more than 16 of the 32 with an answer, more than 5 readable pairs with both letters right
stops     it opens a thought on fewer than 30 of the 60 nearby questions
separates it carries the gain, opens at least 57 thoughts and loses at most 3 net after a thought against stock
"""
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    found = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    try:
        spec.loader.exec_module(found)
    finally:
        sys.path.remove(str(path.parent))
    return found


ledger = module('ledger_grade', HERE/'grade.py')
pairs = module('ledger_pairs', HERE/'pairs.py')
near = module('near_grade', HERE.parent/'char'/'grade.py')


def rows(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines()]


def read(ledger_key, near_key, stock_ledgers, stock_near, parts):
    base_good, _ = ledger.grade(ledger_key, rows(stock_ledgers))
    base_said = pairs.answers(stock_ledgers)
    stock_rows = rows(stock_near)
    near_base, _ = near.grade(near_key, stock_rows)
    out = dict(stock=dict(opened=sum(a['think']['started'] for a in stock_rows), right=len(near_base)))
    for name, (ledgers, nearby) in parts.items():
        good, table = ledger.grade(ledger_key, rows(ledgers))
        twins = pairs.compare(ledger_key, base_said, pairs.answers(ledgers))
        answers = rows(nearby)
        hit, spent = near.grade(near_key, answers)
        gained, lost = len(hit - near_base), len(near_base - hit)
        opened = sum(a['think']['started'] for a in answers)
        part = dict(
            ledgers=dict(right=table['trimmed'], letter=table['letter'], answerable=table['answerable']['trimmed'],
                         unanswerable=table['unanswerable'], readable=twins['readable'], named=twins['named'], steps=table['steps'],
                         cut=table['cut'], against_stock=dict(gained=len(good['trimmed'] - base_good['trimmed']),
                                                              lost=len(base_good['trimmed'] - good['trimmed']))),
            near=dict(opened=opened, closed=sum(a['think']['closed'] for a in answers), right=spent['right'], gained=gained, lost=lost,
                      net_lost=lost - gained, steps=spent['steps'], thought_tokens=spent['thought_tokens'], cut=spent['cut']))
        carries = table['trimmed'] >= 24 and table['answerable']['trimmed'] > 16 and twins['readable']['new'] > 5
        part['carries'] = carries
        part['stops'] = opened < 30
        part['separates'] = carries and opened >= 57 and lost - gained <= 3
        out[name] = part
    return out


if __name__ == '__main__':
    ledger_key, near_key = (json.loads(Path(p).read_text()) for p in sys.argv[1:3])
    parts = {name: tuple(paths.split(',')) for name, paths in (x.split('=', 1) for x in sys.argv[5:])}
    print(json.dumps(read(ledger_key, near_key, sys.argv[3], sys.argv[4], parts), indent=1))
