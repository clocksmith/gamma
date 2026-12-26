"""The verse trainer's own parts on a stand-in: rows, batches and the stop after one round. usage: ODD=../../odd_one_out/lora/train.py python3 test_train.py"""
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
from types import ModuleType, SimpleNamespace

events = []


def check(ok, why):
    if not ok:
        raise ValueError(why)


def stand(name, **parts):
    sys.modules[name] = ModuleType(name)
    vars(sys.modules[name]).update(parts)


stand('common', check=check, emit=lambda **k: events.append(k), runtime=lambda *a: None, sha=lambda b: '')
stand('train')  # the shader trainer, which needs Inkling
os.environ['WGSL'] = '/nonexistent'
spec = importlib.util.spec_from_file_location('verse_train', Path(__file__).with_name('train.py'))
verse = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verse)
tok = SimpleNamespace(encode=lambda s, add_special_tokens: SimpleNamespace(ids=s.replace('\n', ' \n ').split(' ')), decode=lambda ids, skip_special_tokens: ' '.join(ids).replace(' \n ', '\n'))
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder)/'train.jsonl'
    path.write_text(''.join(json.dumps(dict(case=f'p{i}', epoch=1 + i % 2, ask='a ' * 90 + 'b', answer='one two\nthree ' * (5 + i % 9) + 'four')) + '\n' for i in range(120)))
    found = verse.rows(tok, path)
made = [b for e in (1, 2) for b in verse.batches(found, e)]
assert sorted(x['case'] for b in made for x in b) == sorted(x['case'] for x in found)
assert all(sum(len(x['ids']) + len(x['goal']) - 1 for x in b) <= 880 and sum(len(x['goal']) for x in b) <= 500 and len(b) <= 8 for b in made) and {x['epoch'] for x in made[0]} == {1}
losses = iter([1., .99, .95])
look = verse.watched(lambda session, held, step: next(losses), 15)
look(None, None, 0), look(None, None, 10)
try:
    look(None, None, 20)
    raise AssertionError('it goes on without a gain')
except SystemExit as e:
    assert e.code == 3 and events[-1]['event'] == 'stopped'
losses = iter([1., .8, .95])
look = verse.watched(lambda session, held, step: next(losses), 15)
assert [look(None, None, n) for n in (0, 10, 20)] == [1., .8, .95]
print('rows, batches and the stop are ok;', len(made), 'updates of', min(map(len, made)), 'to', max(map(len, made)))
