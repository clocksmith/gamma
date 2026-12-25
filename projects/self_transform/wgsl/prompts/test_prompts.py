"""usage: python3 test_prompts.py. No model. The worker's own checks and grade.mjs --check cover the rest."""
import json
from hashlib import sha256
from pathlib import Path
import tempfile

import build
import read

asked, pool = build.drawn()
block, helpers = asked[:64], [build.helper(r) for r in asked]
assert len(set(helpers)) == len(helpers) == 72 and all(r['compiles'] for r in asked)
assert not {build.helper(r) for r in pool} & {build.helper(r) for r in block}, 'a question gives an example'
look = build.Lookup(pool)
for r in asked:
    near = look.closest(r)
    assert len({build.helper(x) for x in near} | {build.helper(r)}) == 4, 'three other helpers'
    blind = look.closest({**r, 'answer': 'hidden', 'how': 'hidden'})
    assert near == blind, 'the lookup saw the answer'
assert all(len(build.thought(r)) < 300 for r in pool)

yes, no = [True]*32, [False]*32
v = lambda think, *cheap: read.verdict(dict(think=think, once=cheap[0], shown=cheap[1], brief=cheap[2]))['verdict']
few = lambda n, of=32: [True]*n + [False]*(of - n)
assert v(yes, no, no, no).startswith('room') and v(yes, no, no, yes) == v(few(30), no, no, few(31)) == v(few(30), no, no, few(29)) == 'ask block 2' and v(few(30), no, no, yes) == 'no room'
assert v(few(30), no, no, few(20)).startswith('room') and v(few(30), no, no, few(21)) == 'ask block 2'
assert v(few(60, 64), no*2, no*2, few(52, 64)).startswith('room') and v(few(60, 64), no*2, no*2, few(53, 64)) == 'no room'
assert v(few(40, 64), no*2, no*2, [False]*24 + few(32, 40)) == 'no room', 'a lead of 8 that luck explains'


def refused(*args):
    try:
        read.read(*args)
    except ValueError:
        return True


with tempfile.TemporaryDirectory() as t:
    t, runs = Path(t), []
    for block in (1, 2):
        run, ids = t/f'run{block}', [f'q{block}{i}-0' for i in range(32)]
        for a in read.ARMS:
            (run/a).mkdir(parents=True)
            raw = ''.join(json.dumps(dict(id=i, steps=5, ended=True, prompt_tokens=9, think=dict(started=False, closed=False, tokens=0))) + '\n' for i in ids)
            (run/a/'answers.jsonl').write_text(raw)
            shown, opened, cap = read.OWN[a]
            (run/a/'receipt.json').write_text(json.dumps(read.PLANNED | dict(arm=a, answers=sha256(raw.encode()).hexdigest(), data=block, serve_ns=1, shown=shown, opened=opened, thought_cap=cap,
                model='m', tokenizer='t', torch='1', weights='w', orders=[], modules={}, parity=block)))
        (t/f'm{block}').write_text(json.dumps({a: {i: dict(right=a == 'think', compiled=True) for i in ids} for a in read.ARMS}))
        runs += [t/f'm{block}', run]
    assert read.read(*runs[:2])['verdict'].startswith('room') and read.read(*runs)['questions'] == 64
    assert refused(*runs[:3]) and refused(*runs[:2]*2) and refused(runs[0], runs[3])
    receipt = runs[1]/'brief'/'receipt.json'
    kept = receipt.read_text()
    for k, x in dict(level='0', opened=True, thought_cap=3072, count=31, weights='x', orders=[1], modules=dict(a=1), data=9, window=1).items():
        receipt.write_text(json.dumps(json.loads(kept) | {k: x}))
        assert refused(*runs[:2]), k
    receipt.write_text(kept)
    assert not refused(*runs)
    (runs[1]/'once'/'answers.jsonl').write_text('')
    assert refused(*runs[:2])
print('ok')
