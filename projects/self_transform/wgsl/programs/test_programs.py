"""usage: python3 test_programs.py. No model. test_run.mjs and run.mjs --check cover the marking."""
import json
from pathlib import Path
import subprocess
import tempfile

import sort

HERE = Path(__file__).resolve().parent
v = lambda right, cut=0, broken=0: sort.verdict(right, cut, broken, 32 - right - cut - broken)
assert v(26) == v(32) == ['dropped: a prompt is enough'] and v(25) == v(23) == ['nothing follows: too little room']
assert v(22, 0, 6) == ['a skill to teach'] and v(16, 2, 6) == ['a skill to teach', 'mistakes of reasoning'] and v(20, 2, 2) == ['mistakes of reasoning']
assert v(18, 2, 5) == ['nothing follows: too mixed'] and v(10, 8, 7) == ['nothing follows: the window is the limit']
ends = lambda right, compiled, ended=True, started=True, closed=True: sort.kind(dict(right=right, compiled=compiled), dict(ended=ended, think=dict(started=started, closed=closed)))
assert ends(True, True) == ends(True, True, True, True, False) == 'right' and ends(False, False) == 'broken' and ends(False, True) == ends(False, True, True, False, False) == 'wrong'
assert ends(False, False, False) == ends(False, True, True, True, False) == 'cut'
with tempfile.TemporaryDirectory() as t:
    said = subprocess.run(['node', HERE/'draw.mjs', t], capture_output=True, text=True, check=True).stdout
    made = dict(reversed(x.split()) for x in (HERE/'MADE.sha256').read_text().splitlines()) if (HERE/'MADE.sha256').exists() else {}
    assert all(made.get(n, h) == h for h, n in map(str.split, said.splitlines())), 'other questions than the pinned ones'
    asked, practice = ([json.loads(x) for x in (Path(t)/n).read_text().splitlines()] for n in ('questions.jsonl', 'warmup.jsonl'))
    names = {r['id'] for r in asked}
    assert len(names) == 32 and len({r['id'] for r in practice} | names) == 40
    specs = {r['spec'] for r in asked}
    assert not any(x['spec'] in specs for r in asked + practice for x in r['shown']), 'a question serves as an example'
    assert all(len({x['spec'] for x in r['shown']} | {r['spec']}) == 4 for r in asked + practice)
print('ok')
