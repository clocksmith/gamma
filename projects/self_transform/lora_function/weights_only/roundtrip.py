"""Does an edit written into Inkling's stored weights undo itself, bit for bit, without a copy of the originals?
Three processes. `put` reads the originals, writes the edited weights and the edit. `take` sees only those two files and undoes the edit. `judge` compares the bits with the originals.
usage: roundtrip.py put|take|judge KIND FOLDER MODEL [EDIT.stlr]    KIND is plain (a cut of a LoRA, compact.py) or sine (two integer shears with a stored sine table)"""
import json, sys
from hashlib import sha256
from pathlib import Path
import numpy as np
import torch as t

sys.path.append(str(Path(__file__).resolve().parent.parent))  # compact.py
from bound import SITES, stored
from compact import unpack, write

GRID, SHIFT, FINE = 1 << 23, 11, 12  # one step is 2**-23; the table is read with 12 bits of the partner's code
long = {v[1]: k for k, v in SITES.items()}; bits = lambda w: sha256(w.contiguous().view(t.int32).numpy().tobytes()).hexdigest()


def codes(w):
    """Whole steps of 2**-23, and which weights can be moved at all."""
    x = w.double()*GRID; on = (x == x.round()) & (x.abs() < 2*GRID) & ~((x == 0) & x.signbit()); return x, on


def shear(w, e, sign):
    """Right half of each row moves by a sine of the left half, then left by the new right. Integers only. A pair moves only if both weights are on the grid. Undo runs backwards."""
    if w.dtype != t.float32 or w.shape[1] % 2 or not bool(w.isfinite().all()): raise ValueError('float32, finite, even width')
    x, on = codes(w); h = w.shape[1]//2; pair = on[:, :h] & on[:, h:]; q = t.where(on, x, t.zeros_like(x)).long(); a, b = q[:, :h].clone(), q[:, h:].clone()
    push = lambda z, amp: (amp*e['table'][(z >> SHIFT) & (1 << FINE)-1] >> 15)*pair
    amp = [(e['row'][:, None]*c)*e['gain'] >> 7 for c in (e['left'], e['right'])]
    if sign > 0: b = b+push(a, amp[1]); a = a+push(b, amp[0])
    else: a = a-push(b, amp[0]); b = b-push(a, amp[1])
    new = t.cat([a, b], 1); both = t.cat([pair, pair], 1)
    if bool((new[both].abs() >= 2*GRID).any()): raise OverflowError('a weight would leave the exact range')
    w.copy_(t.where(both, new.double(), x).div(GRID).float()); return int((both & (new != q)).sum()), int((~both).sum())


def made(block, shape, table):
    g = t.Generator().manual_seed(block); r = lambda n: t.randint(-7, 8, (n,), generator=g); return dict(row=r(shape[0]), left=r(shape[1]//2), right=r(shape[1]//2), gain=t.tensor(256), table=table)


@t.no_grad()
def main(what, kind, folder, model, *rest):
    folder = Path(folder); t.set_num_threads(12)
    if what == 'put':
        folder.mkdir(); edit = unpack(Path(rest[0]).read_bytes()); table = (t.arange(1 << FINE).double()*2*np.pi/(1 << FINE)).sin().mul(1 << 15).round().long(); out, E, moved, off, lost, size, same, count = {}, {}, 0, 0, 0., 0., 0, 0
        for (block, site), change in edit.items():
            w = stored(model, block, long[site]); base = w.clone(); E[block, site] = change if kind == 'plain' else made(block, w.shape, table)
            m, o = write(w, change, 1) if kind == 'plain' else shear(w, E[block, site], 1); moved, off = moved+m, off+o; out[block, site] = w
            d = (w-base).double(); k = w.to(t.bfloat16).float(); lost += float((k-w).double().square().sum()); size += float(d.square().sum()); same += int((k == base).sum()); count += w.numel()
        t.save(out, folder/'edited.pt'); t.save(E, folder/'edit.pt')
        print(kind, 'matrices', len(out), 'moved', moved, 'left alone', off, 'of', count, '| kept in BF16: %.1f%% of weights fall back to the original, error %.0f%% of the squared change' % (100*same/count, 100*lost/size))
    if what == 'take':
        E = t.load(folder/'edit.pt'); out = t.load(folder/'edited.pt')
        for k, w in out.items(): write(w, E[k], -1) if kind == 'plain' else shear(w, E[k], -1)
        t.save(out, folder/'undone.pt'); print(kind, 'undone from the edited weights and the edit alone')
    if what == 'judge':
        a, b = t.load(folder/'edited.pt'), t.load(folder/'undone.pt'); base = {k: stored(model, k[0], long[k[1]]) for k in a}
        print(kind, 'edited differs in', sum(bits(a[k]) != bits(base[k]) for k in a), 'of', len(a), '| restored bit for bit in', sum(bits(b[k]) == bits(base[k]) for k in a), '| wrong weights', sum(int((b[k].view(t.int32) != base[k].view(t.int32)).sum()) for k in a))
        bad = 0; n = 0  # the control: the same subtraction, but every step kept in BF16
        for k in a:
            d = (a[k]-base[k]); back = (a[k].to(t.bfloat16).float()-d).to(t.bfloat16).float(); bad += int((back != base[k]).sum()); n += d.numel()
        print(kind, 'control, the same edit added and subtracted in BF16: %d of %d weights (%.2f%%) do not come back' % (bad, n, 100*bad/n))


if __name__ == '__main__': main(*sys.argv[1:])
