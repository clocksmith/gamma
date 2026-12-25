"""usage: python3 test_second.py. No model. The worker's own tests run with `test_again.py` in the engine's folder."""
import hashlib
import json
from pathlib import Path
import tempfile

import rule

v = rule.verdict
assert v(7, 7, 7).startswith('not run') and v(14, 3, 3).startswith('neither') and v(20, 4, 4).startswith('neither') and v(20, 5, 5).startswith('no difference')
assert v(14, 4, 7).startswith('branches') and v(14, 4, 6).startswith('no difference') and v(14, 7, 4).startswith('the message') and v(14, 1, 4).startswith('branches') and v(8, 0, 3).startswith('neither')

ids = [f'q{i}' for i in range(12)]
first = [dict(id=i, passes=n >= 10) for n, i in enumerate(ids)]  # ten failed
passes = dict(fresh1=[1, 0, 0, 0, 0, 0, 0, 0, 1, 0], fresh2=[1, 1, 1, 0, 0, 0, 0, 0, 1, 0], told1=[1, 0, 0, 0, 0, 0, 0, 0, 0, 0], told2=[None, 1, 0, 0, 0, 0, 0, 0, 0, 0])
right = dict(fresh1=[1, 0, 0, 0, 0, 0, 0, 0, 0, 1], fresh2=[1, 1, 1, 0, 0, 0, 0, 0, 1, 0], told1=[1, 0, 0, 0, 0, 0, 0, 0, 0, 0], told2=[None, 1, 0, 0, 0, 0, 0, 0, 0, 0])


SAME = dict(model='m', tokenizer='t', torch='x', weights='w', modules={'a.py': '1'}, data='d', orders=[1])


def lay(root, spoil=None, passes=passes, right=right):
    (root/'checks').mkdir()
    write = lambda path, x: path.write_text(''.join(json.dumps(r) + '\n' for r in x))
    write(root/'checks'/'first.jsonl', first)
    marks = {}
    for a in rule.ARMS:
        keep = [(i, p, r) for i, p, r in zip(ids, passes[a], right[a]) if p is not None]
        if not keep:
            continue
        (root/'run'/a).mkdir(parents=True)
        write(root/'checks'/f'{a}.jsonl', [dict(id=i, passes=bool(p)) for i, p, _ in keep])
        write(root/'run'/a/'answers.jsonl', [dict(id=i, steps=10, prompt_tokens=5, ended=True, think=dict(started=True, closed=True)) for i, _, _ in keep])
        marks[a] = {i: dict(right=bool(r), compiled=True) for i, _, r in keep}
        got = hashlib.sha256((root/'run'/a/'answers.jsonl').read_bytes()).hexdigest()
        (root/'run'/a/'receipt.json').write_text(json.dumps(rule.PLANNED | SAME | dict(arm=a, answers=got) | (spoil or {}).get(a, {})))
    (root/'marks.json').write_text(json.dumps(marks))
    return root/'marks.json', root/'checks', root/'run'


with tempfile.TemporaryDirectory() as t:
    out = rule.read(*lay(Path(t)))
    # q0, q1, q2 are mended by branches. q8's first attempt passes the one test and is wrong, so its right second one is not handed in. q9's right first one fails the test and is passed over
    assert out['failed'] == 10 and out['mended'] == dict(branches=3, told=2) and out['only_branches'] == 1 and out['only_told'] == 0, out
    assert out['decides_nothing']['passed_but_wrong'] == dict(fresh1=1, fresh2=0, told1=0, told2=0) and out['decides_nothing']['asked']['told2'] == 9
for spoil in (dict(told1=dict(thought_cap=5120)), dict(fresh2=dict(answers='0'*64)), dict(fresh1=dict(arm='fresh2')), dict(told2=dict(weights='other')), dict(told1=dict(modules={})), dict(fresh2=dict(orders=[2]))):
    with tempfile.TemporaryDirectory() as t:
        try:
            rule.read(*lay(Path(t), spoil))
        except ValueError:
            continue
        raise AssertionError(spoil)
with tempfile.TemporaryDirectory() as t:  # told1 passes the one test everywhere, so told2 was never asked
    out = rule.read(*lay(Path(t), {}, passes | dict(told1=[1]*10, told2=[None]*10), right | dict(told1=[1]*9 + [0], told2=[None]*10)))
    assert out['mended'] == dict(branches=3, told=9) and out['verdict'].startswith('the message') and out['decides_nothing']['asked']['told2'] == 0
print('ok')
