"""Separate nearest-example controls from recurrent visits before merging the two score maps."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

NEIGHBORS = {'one':'near1', 'three':'near3', 'five':'near5'}


def distinct(table):
    assert NEIGHBORS.keys() <= table.keys()
    output = {NEIGHBORS.get(name,name):row for name,row in table.items()}
    assert len(output)==len(table)
    return output


def run(gpu,pack,folder,source,cpu,base,target):
    from compare import grade, predict, save
    from fit import MODES
    assert max(s['case_exact'] for s in grade(base).values())<58
    ordinary = json.loads(cpu.read_bytes())
    controls = json.loads(base.read_bytes())
    assert all(controls[k]==v for k,v in ordinary['predictions'].items())
    named = distinct(controls)
    assert not named.keys() & (set(MODES)|{'selected','mixed'})
    for field in ('predictions','training'):
        ordinary[field]=distinct(ordinary[field])
    with TemporaryDirectory() as tmp:
        a,b = Path(tmp)/'first.json',Path(tmp)/'controls.json'
        save(a,ordinary)
        save(b,named)
        predict(gpu,pack,folder,source,a,b,target)
    answers = json.loads((target/'all.json').read_bytes())
    assert all(answers[k]==v for k,v in named.items())
    assert answers.keys()==named.keys() | set(MODES) | {'selected','mixed'}


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable checks')
    run(*map(Path,sys.argv[1:]))
