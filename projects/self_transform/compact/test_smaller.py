"""python3 test_smaller.py ENGINE Q4   ENGINE holds round 2's code and expert.so, Q4 is made by `node make_dense.mjs DOPPLER none Q4 --test`. No model."""
import json, os, sys, tempfile
from hashlib import sha256
from pathlib import Path

import numpy as np
import torch

here, engine, q4 = Path(__file__).resolve().parent, Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
sys.path[:0] = [str(here), str(engine)]
os.chdir(engine)  # cpu.py opens ./expert.so
import cpu, nvfp4, shared, smaller

# Doppler's bytes read as Doppler reads them, also across the pieces of load_dense
x, y = (np.fromfile(q4/f, np.float32).reshape(64, 2304) for f in ('x.bin', 'y.bin'))
raw = np.fromfile(q4/'q.bin', np.uint8)
assert np.array_equal(smaller.q4k(raw, 64, 2304), y)
with tempfile.TemporaryDirectory() as d:
    d = Path(d); many = np.tile(raw, 70); (d/'a.q4k').write_bytes(many.tobytes())
    index = dict(tensors=dict(a=dict(shape=[4480, 2304], sha256=sha256(many).hexdigest())))
    assert np.array_equal(smaller.load_dense(d, 'a', index).numpy(), np.tile(y, (70, 1)))
    many[5] ^= 1; (d/'a.q4k').write_bytes(many.tobytes())
    try: smaller.load_dense(d, 'a', index); raise SystemExit('a changed byte was accepted')
    except ValueError: pass

# The experts: layer 20 in NVFP4 has to give what the encoded weights give by plain arithmetic, and MXFP8 and NVFP4 layers stay as they were
g = np.random.default_rng(3); torch.manual_seed(3)
def layer(four):
    w, dense = {'mlp.gate.weight': torch.randn(128, 2304) * .02, 'mlp.gate.e_score_correction_bias': torch.zeros(128)}, {}
    for part, cols in (('gate_up_proj', 2304), ('down_proj', 1152)):
        s = g.integers(112, 116, (2304, cols // 32), np.uint8); b = g.integers(0, 100, (2304, cols), np.uint8) | g.integers(0, 2, (2304, cols), np.uint8) << 7
        v = nvfp4.decode_mxfp8(b, s); k = 'mlp.experts.' + part
        one = lambda a: torch.from_numpy(np.repeat(a[None], 128, 0))
        if four:
            q = nvfp4.encode(v); v = nvfp4.decode(*q)
            w |= {k: one(q[0]), k + '_scale': one(q[1]), k + '_amax': torch.full((128,), float(q[2])), k + '_outer_scale_denominator': torch.tensor([2688.])}
        else: w |= {k: one(b), k + '_scale': one(s)}
        dense[part] = torch.from_numpy(v)
    return w, dense
def plain(x, dense):
    both = x.double() @ dense['gate_up_proj'].T; a, u = both[:, ::2], both[:, 1::2]
    return 8 * (4 * (a / 4).tanh() * a.sigmoid() * 25 * (u / 25).tanh()) @ dense['down_proj'].T  # every expert is the same here, and the weights add up to 8
m = smaller.Smaller.__new__(smaller.Smaller); h = torch.randn(3, 2304)
far = lambda a, b: float((a.double() - b).abs().max() / b.abs().max())
for four, i in ((True, 5), (False, 20), (True, 20)):
    w, dense = layer(four); m.four = frozenset(range(21 if four else 20)); got = m.moe(h, w, i)
    assert far(got, plain(h, dense)) < 1e-4, (four, i, far(got, plain(h, dense)))
    if four == (i < 20): assert torch.equal(got, cpu.Model.moe(m, h, w, i))
picks = shared.Picks()
with picks.watch(m): _, seen = picks.reading(lambda: m.moe(h, w, 20))
assert len(seen) == 1 and seen[0].shape == (3, 8), 'the watcher missed the choice of experts'
w['mlp.experts.down_proj'] = w['mlp.experts.down_proj'].roll(1, 1); assert far(m.moe(h, w, 20), plain(h, dense)) > .1  # the planted fault of the trial

# Comparing next tokens
a, head = torch.randn(300, 2304), torch.randn(500, 2304) * .02; pick = torch.randint(0, 500, (300,))
same = smaller.compare(a, head, a, head, pick); assert same['other'] == 0 and same['moved'] == same['loss'] == 0 and same['places'] == 300
other = smaller.compare(a + torch.randn_like(a) * .3, head, a, head, pick); assert other['other'] > 0 and other['moved'] > 0
print('pass')
