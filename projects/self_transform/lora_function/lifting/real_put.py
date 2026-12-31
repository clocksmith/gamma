"""Writes an edit file (lifting.py) into the 120 stored matrices, and later compares the bits. The undo is another program, real_take.py, which sees neither the model nor these settings.
The cut is a real one, EDIT.stlr. The sine and tanh edits have made-up numbers.
usage: real_put.py put|judge ARM FOLDER MODEL EDIT.stlr"""
import sys, time
from hashlib import sha256
from pathlib import Path
import torch as t
HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE), str(HERE.parent/'weights_only'), str(HERE.parent)]
from bound import SITES, stored
from compact import unpack
import lifting as a1
long = {v[1]: k for k, v in SITES.items()}; NUM = {s: i for i, s in enumerate(SITES)}
ARMS = {'cut-near': ('lora', 'bf16_ulp', False), 'cut-hash': ('lora', 'bf16_ulp', True), 'sine-bf16': ('lifting_sin_odd', 'bf16_ulp', True), 'tanh-f32': ('lifting_tanh_odd', 'float32', False)}
what, arm, folder, model, cut = sys.argv[1:]; folder = Path(folder); t.set_num_threads(6); op, mode, dither = ARMS[arm]; kind = t.bfloat16 if mode == 'bf16_ulp' else t.float32
word = t.int16 if kind == t.bfloat16 else t.int32; sha = lambda w: sha256(w.contiguous().view(word).numpy().tobytes()).hexdigest(); begin = time.time()
edit = unpack(Path(cut).read_bytes()); key = lambda b, s: b*8+NUM[long[s]]; base = {key(b, s): stored(model, b, long[s]).to(kind) for b, s in edit}
if what == 'put':
    folder.mkdir(); sites = []
    for (b, s), (g, l, r) in edit.items():
        k = key(b, s); rows, cols = l.shape[1], r.shape[1]; gen = t.Generator().manual_seed(k)
        if op == 'lora':
            e = ((base[k].view(t.int16).to(t.int32) & 0x7FFF) >> 7).clamp(min=1); mu = float((2.**(e.double()-134)).mean())
            sites.append(dict(site_id=k, rows=rows, cols=cols, terms=[dict(gain=float(g[i])/mu, u=l[i].double().tolist(), v=r[i].double().tolist()) for i in range(len(g))]))
        else:
            ch = lambda: dict(a=1.5 if mode == 'bf16_ulp' else 2e-5, w_local=1., u=t.randn(rows, generator=gen).tolist(), p=t.randn(cols//2, generator=gen).tolist())
            sites.append(dict(site_id=k, rows=rows, cols=cols, sigma=16000. if mode == 'bf16_ulp' else .5, step1=[ch()], step2=[ch()]))
    blob = a1.pack_packet(op, 4, sites, grid_mode=mode, dither=dither); (folder/'packet.sttl').write_bytes(blob); packet = a1.unpack_packet(blob); moved = 0
    out = {k: w.clone() for k, w in base.items()}
    for k, w in out.items(): moved += a1.apply_torch_site(w, packet, k, 1)[0]
    t.save(out, folder/'edited.pt'); print(f"{arm}: packet {len(blob)} bytes, moved {100*moved/sum(w.numel() for w in out.values()):.1f}% of weights, {time.time()-begin:.0f} s")
else:
    a, b = t.load(folder/'edited.pt'), t.load(folder/'undone.pt')
    print(f"{arm}: changed {sum(sha(a[k]) != sha(base[k]) for k in base)}, restored bit for bit {sum(sha(b[k]) == sha(base[k]) for k in base)} of {len(base)}, wrong weights {sum(int((b[k].view(word) != base[k].view(word)).sum()) for k in base)}")
