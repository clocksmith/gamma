"""Run the whole training loop, checkpoints included, on a tiny stand-in model. No Inkling weights are needed."""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

import torch as t

import train


class Stand:
    """Same surface as Resident: 96 weights, the probe report and the final check."""
    def __init__(self, tok):
        gen = t.Generator().manual_seed(1)
        self.weights = [t.randn(train.SHAPES[i % 4], generator=gen).mul_(.02) for i in range(96)]

    def facts(self):
        return dict(kept=15, lost=[], sha='0'*64, rms=0., top=[0])

    def verify(self, label, full=False):
        train.emit(event='restored', arm=label, sha='0'*64, model='0'*64 if full else None)


def loss_on(session, batch, sites=None):
    n = sum(len(x['goal']) for x in batch)
    value = sum(float(w[:4, :4].square().sum()) for w in session.weights)
    if sites is None:
        return value, n, n
    grads = []
    for w in sites:
        g = t.zeros_like(w)
        g[:4, :4] = 2*w[:4, :4]
        grads.append(g)
    return value, n, n, grads


train.SHAPES = ((12, 8), (4, 8), (4, 8), (2, 8))
train.Resident, train.loss_on = Stand, loss_on
train.attach = lambda: SimpleNamespace(encode=lambda s, add_special_tokens: SimpleNamespace(ids=list(s.encode())[:200]))
train.runtime = lambda *a: None
rows = [json.loads(x) for x in Path(sys.argv[1]).read_text().splitlines()]


def order(items, epoch, width):
    for j in range(0, len(items), width):
        yield items[j:j+width]


sys.modules['target_loss'] = SimpleNamespace(order=order)
events = []
train.emit = lambda **k: events.append(json.loads(json.dumps(k, allow_nan=False)))
with tempfile.TemporaryDirectory() as folder:
    sys.argv = ['train.py', sys.argv[1], folder]
    train.main()
    saved = [e for e in events if e['event'] == 'saved']
    assert [e['step'] for e in saved] == [33, 66, 99, 132, 133]
    for e in saved:
        path = Path(folder, f"step-{e['step']}.pt")
        assert train.sha(path.read_bytes()) == e['adapter'] != e['sha']
        assert t.load(path, weights_only=True)['rank'] == 8
losses = [e['loss'] for e in events if e['event'] == 'validation']
assert events[-1]['event'] == 'complete' and losses[-1] < losses[0], losses
print('training loop ok', len(events), 'events', [round(x, 4) for x in losses])
