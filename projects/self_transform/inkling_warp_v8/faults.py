"""Mutate in-memory log copies and ensure deterministic rejection."""
import json,tempfile
from pathlib import Path
from recount import records,check
from devscore import replay

def row(log,t):return next(x for x in log if x['type']==t)

def test(change,engine=check):
    entries=records('d1.jsonl')
    change(entries)
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'copy.jsonl'
        p.write_text(''.join(json.dumps(r)+'\n' for r in entries))
        try:engine(p)
        except (AssertionError,ValueError):return
        raise AssertionError('mutation accepted')

def score(path):return replay('cases.json',path)

test(lambda l:row(l,'packet').update(relative=.25))
test(lambda l:row(l,'switch')['events'][0].update(state='bad'))
test(lambda l:row(l,'roundtrip')['off'].update(error=1))
test(lambda l:row(l,'parity')['direct'].update(scores=[0,0]))
test(lambda l:row(l,'selection').update(winner='bad'),score)
test(lambda l:l.remove(row(l,'eval')),score)
test(lambda l:l.append(row(l,'eval')),score)
test(lambda l:row(l,'fit').update(scores=[-1000,1000],answer='YES'),score)
print('Rejected eight altered receipts')
