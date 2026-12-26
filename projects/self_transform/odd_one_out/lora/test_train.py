"""The whole loop on a tiny stand-in model, then the exported file read back. usage: WGSL=../../wgsl/lora python3 test_train.py"""
import json
from pathlib import Path
import sys
import tempfile
from types import ModuleType, SimpleNamespace

import torch as t

SHAPES, NAMES, events = ((12, 8), (4, 8), (4, 8), (2, 8)), ('q', 'k', 'v', 'r'), []


def check(ok, why):
    if not ok:
        raise ValueError(why)


def stand(name, **parts):
    sys.modules[name] = ModuleType(name)
    vars(sys.modules[name]).update(parts)


class Stand:
    def __init__(self, tok):
        gen = t.Generator().manual_seed(1)
        self.weights = [t.randn(SHAPES[i % 4], generator=gen).mul_(.02) for i in range(96)]

    def facts(self):
        return dict(kept=15)

    def verify(self, label, full=False):
        pass


def raw(x):
    return x.contiguous().numpy().tobytes()


from hashlib import sha256
sha = lambda b: sha256(b).hexdigest()
tok = SimpleNamespace(encode=lambda s, add_special_tokens: SimpleNamespace(ids=[s]), decode=lambda ids, skip_special_tokens: ''.join(ids))
stand('common', NAMES=NAMES, SHAPES=SHAPES, check=check, emit=lambda **k: events.append(json.loads(json.dumps(k, allow_nan=False))), runtime=lambda *a: None, sha=sha)
stand('live', Resident=Stand, attach=lambda: tok)
stand('play', stamps=lambda words: sha(b''.join(map(raw, words))))
import importlib.util
spec = importlib.util.spec_from_file_location('odd_train', Path(__file__).with_name('train.py'))
odd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(odd)


def loss_on(session, batch, sites=None):
    """Pulls one corner of every weight towards a fixed value, so the loss has to fall."""
    n, aim = len(batch), .05
    value = sum(float((w[:4, :4] - aim).square().sum()) for w in session.weights)
    if sites is None:
        return value, n, n
    grads = []
    for w in sites:
        g = t.zeros_like(w)
        g[:4, :4] = 2 * (w[:4, :4] - aim)
        grads.append(g)
    return value, n, n, grads


odd.wgsl.loss_on = loss_on
with tempfile.TemporaryDirectory() as folder:
    data = Path(folder)
    row = lambda i, **k: json.dumps(dict(case=f'p{i}', ask=f'ask {i}', answer=f'w{i}', **k)) + '\n'
    (data/'train.jsonl').write_text(''.join(row(i, epoch=e) for e in (1, 2) for i in range(100)))
    (data/'held.jsonl').write_text(''.join(row(i) for i in range(100, 120)))
    odd.main(data, data, False)
    raw_file = (data/'lora/adapter_model.safetensors').read_bytes()
    size = int.from_bytes(raw_file[:8], 'little')
    head = json.loads(raw_file[8:8 + size])
    assert len(head) == 144 and head['base_model.model.model.language_model.layers.23.self_attn.v_proj.linear.lora_B.weight']['shape'] == [4, 8]
    assert max(x['data_offsets'][1] for x in head.values()) == len(raw_file) - 8 - size and any(raw_file[8 + size:])
updates, losses = [e for e in events if e['event'] == 'update'], [e['loss'] for e in events if e['event'] == 'validation']
assert len(updates) == 26 and events[-1]['event'] == 'complete' and events[-1]['best_loss'] == min(losses[1:]) < losses[0], losses
assert [e['step'] for e in events if e['event'] == 'validation'] == [0, 10, 20, 26]
print('training loop ok', [round(x, 3) for x in losses])
