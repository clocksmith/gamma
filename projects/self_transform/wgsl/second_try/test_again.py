"""usage: MODEL=... python3 test_again.py. In the engine's folder. It loads the tokenizer and no weights."""
import json
import os
from pathlib import Path
import tempfile

import torch
from tokenizers import Tokenizer

import again
import generate
import whole
import worker

tok = Tokenizer.from_file(str(Path(os.environ['MODEL'])/'tokenizer.json'))
rows = [json.loads(x) for n in ('questions.jsonl', 'warmup.jsonl') for x in Path(n).read_text().splitlines()]
before = {r['id']: whole.prompt(tok, r, 'think') for r in rows}  # what the first test asked
with tempfile.TemporaryDirectory() as t:
    tries = Path(t)/'tries.jsonl'
    tries.write_text(''.join(json.dumps(dict(id=r['id'], passes=False, answer='A' + r['id'] + '<|end_message|>', message='Your shader does not compile. MESSAGE')) + '\n' for r in rows))
    again.settings(['fresh1', 'fresh2', 'told1'], tries)
ready = {a: {r['id']: again.prompt(tok, r, a) for r in rows} for a in worker.ARMS}  # as worker.execute does it
assert set(ready) == {'fresh1', 'fresh2', 'told1'} and ready['fresh1'] == ready['fresh2'] == before
assert max(map(len, before.values())) + 1000 + 700 + 4006 < again.WINDOW, 'an answer of 1,000 tokens and a message of 700 must fit'
assert again.prompt(tok, rows[0], 'told1').count(tok.token_to_id('<|end_message|>')) == 6
said = tok.decode(again.prompt(tok, rows[0], 'told1'), skip_special_tokens=False)
assert said.index(whole.NOTES) < said.index(rows[0]['spec']) < said.index('A' + rows[0]['id']) < said.index('MESSAGE') < said.index('Mend it') and said.count(whole.NOTES) == 1 and said.endswith('<|message_model|>')
assert rows[0]['shown'][-1]['answer'] in said and rows[0]['shown'][0]['answer'] not in said


class Toy:
    head = torch.eye(5)
    top = staticmethod(lambda h: h.argmax(1).tolist())


model, h = Toy(), torch.log(torch.tensor([[.5, .3, .1, .05, .05], [.05, .05, .1, .3, .5]]))*.7
assert again.pick(model, h, ['a', 'b'], 'told1') == [0, 4]
draws = [again.pick(model, h, ['a', 'b'], 'fresh1') for _ in range(4000)]
near = torch.tensor([[.5, .3, .1, .05, .05], [.05, .05, .1, .3, .5]])  # the head's bound hardly bends values this small
for lane in (0, 1):
    share = torch.bincount(torch.tensor([d[lane] for d in draws]), minlength=5)/4000
    assert (share - near[lane]).abs().max() < .03, (share, near[lane])
again.drawn.clear()
alone = [again.pick(model, h[1:], ['b'], 'fresh1')[0] for _ in range(4000)]
assert alone == [d[1] for d in draws], 'a lane depends on the others'
again.drawn.clear()
assert [again.pick(model, h[1:], ['b'], 'fresh2')[0] for _ in range(200)] != alone[:200]
again.patched()
assert generate.serve.__code__.co_names.count('PICK') == 1
print('ok')
