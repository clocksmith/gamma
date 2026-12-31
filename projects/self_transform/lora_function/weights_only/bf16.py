"""Can an edit live in BF16, the format Inkling is stored in, and still be undone exactly without the originals?
`nearest`: the plain cut, rounded to BF16 as any merge would be. `dithered`: rounded up or down by a fixed hash of the position, which keeps the edit's strength on average.
Both are monotone in the old weight, so the old values that give one new value are neighbours. Where there is more than one, a record keeps which one it was.
`steps` and `steps-dithered`: the weight moves by whole BF16 steps whose number doesn't depend on it, which needs no record. After lifting.py by seat 1A.
usage: bf16.py put|take|judge ARM FOLDER MODEL EDIT.stlr. `take` reads only the edited weights, the edit and what `put` packed."""
import sys, time
from hashlib import sha256
from pathlib import Path
import numpy as np
import torch as t

sys.path.append(str(Path(__file__).resolve().parent.parent))  # compact.py
from bound import SITES, stored
from compact import unpack

long = {v[1]: k for k, v in SITES.items()}; NUM = {s: i for i, s in enumerate(SITES)}; FINE = 40; TOP = 0x7F7F
sha = lambda w: sha256(w.contiguous().view(t.int16).numpy().tobytes()).hexdigest()


def change(gain, left, right):
    """The edit in whole steps of 2**-40, from integer codes, so that every process gets the same numbers."""
    return ((left.long().T*(gain*(1 << FINE)).round().long()) @ right.long()).double()/(1 << FINE)


def order(w):
    """BF16 values as neighbours on a line: ... -1 -> below, -0 -> -1, +0 -> 0, ..."""
    r = w.view(t.int16).to(t.int32) & 0xFFFF; return t.where(r >= 0x8000, 0x7FFF-r, r)


def value(u): return t.where(u < 0, 0x7FFF-u, u).to(t.int16).view(t.bfloat16)


def hashed(shape, seed):
    """A fixed number in [0, 1) for every position. It never looks at a weight."""
    h = (seed*374761393) ^ (t.arange(shape[0])[:, None]*2654435761) ^ (t.arange(shape[1])*2246822519) ^ 0x9E3779B9
    for _ in range(2): h = h & 0xFFFFFFFF; h = (h ^ (h >> 16))*0x45D9F3B
    return (h & 0xFFFFFFFF).double()/2**32


def push(w, d, h=None):
    """Where a weight lands. Monotone in w: a sum, then a rounding with one fixed threshold a position."""
    x = w.double()+d; near = x.to(t.float32).to(t.bfloat16)
    if h is None: return near
    u, over = order(near), near.double() > x; low = value((u-over.int()).clamp(min=-TOP-1)).view(x.shape); high = value((u+(~over).int()).clamp(max=TOP)).view(x.shape); a, b = low.double(), high.double()
    return t.where((x-a) > h*(b-a), high, low)


def first(new, d, h):
    """The lowest old value that lands on `new` or above it, by halving."""
    lo, hi, goal = t.full(new.shape, -TOP-1, dtype=t.int32), t.full(new.shape, TOP, dtype=t.int32), new.float()
    while bool((lo < hi).any()):
        mid = (lo+hi) >> 1; up = push(value(mid), d, h).float() >= goal; hi = t.where(up, mid, hi); lo = t.where(up, lo, mid+1)
    return lo


def widths(new, d, h):
    """For every weight: the first old value that gives `new`, and how many do."""
    lo = first(new, d, h); goal = new.float(); n = t.ones_like(lo)
    more = (push(value((lo+1).clamp(max=TOP)), d, h).float() == goal) & (lo < TOP); i = more.nonzero(as_tuple=True)
    if len(i[0]):
        a, b, g, e, f = lo[i], t.full_like(lo[i], TOP), goal[i], d[i], None if h is None else h[i]
        while bool((a < b).any()):
            mid = (a+b+1) >> 1; same = push(value(mid), e, f).float() <= g; a = t.where(same, mid, a); b = t.where(same, b, mid-1)
        n[i] = a-lo[i]+1
    return lo, n


def pack(rank, n):
    """Each rank in as many bits as its count of choices needs, in groups of equal width."""
    need = t.ceil(t.log2(n.double())).long(); out = []
    for b in range(1, 17):
        x = rank[need == b].numpy().astype(np.uint16)
        if len(x): out.append(np.packbits((x[:, None] >> np.arange(b)[::-1] & 1).astype(np.uint8)).tobytes())
    return b''.join(out)


def spread(raw, n):
    need = t.ceil(t.log2(n.double())).long(); rank, at = t.zeros_like(n), 0
    for b in range(1, 17):
        m = need == b; k = int(m.sum())
        if k: size = (k*b+7)//8; f = np.unpackbits(np.frombuffer(raw[at:at+size], np.uint8), count=k*b).reshape(k, b); rank[m] = t.from_numpy((f.astype(np.int64) @ (1 << np.arange(b)[::-1])).astype(np.int32)); at += size
    if at != len(raw): raise ValueError('record length')
    return rank


def steps(w, d, mu, h, sign):
    """Move by whole BF16 steps, counted from the edit alone. A stored minus zero stays."""
    r = w.view(t.int16).to(t.int32) & 0xFFFF; on = (r != 0x8000) & ((r & 0x7F80) != 0x7F80); u = t.where(r >= 0x8000, 0x8000-r, r); k = (d/mu).round() if h is None else (d/mu+h).floor()
    n = t.where(on, u+sign*k.int(), u)
    if bool((n[on].abs() > TOP).any()): raise OverflowError('BF16 range')
    w.copy_(t.where(on, t.where(n < 0, 0x8000-n, n), r).to(t.int16).view(t.bfloat16))


@t.no_grad()
def main(what, arm, folder, model, cut):
    folder = Path(folder); t.set_num_threads(8); begin = time.time(); edit = unpack(Path(cut).read_bytes()); whole, soft = arm.startswith('steps'), arm.endswith('dithered')
    if arm not in ('nearest', 'dithered', 'steps', 'steps-dithered'): raise ValueError(arm)
    h_of = lambda k, d: hashed(d.shape, k[0]*8+NUM[long[k[1]]]) if soft else None
    if what == 'put':
        folder.mkdir(); out, notes, z = {}, {}, dict(D=0., E=0., K=0., same=0, n=0, many=0, least=0.)
        for k in edit:
            old = stored(model, k[0], long[k[1]]).to(t.bfloat16); d = change(*edit[k]); h = h_of(k, d); w = old.clone()
            if whole:
                e = ((old.view(t.int16).to(t.int32) & 0x7FFF) >> 7).clamp(min=1); notes[k] = np.float32(float((2.**(e.double()-134)).mean())).tobytes(); steps(w, d, float(np.frombuffer(notes[k], np.float32)[0]), h, 1)
            else:
                w = push(old, d, h)
                if not bool(w.isfinite().all()): raise OverflowError(k)
                lo, n = widths(w, d, h); rank = order(old)-lo
                if bool((rank < 0).any() | (rank >= n).any()): raise ArithmeticError('not among the choices')
                notes[k] = pack(rank, n); z['many'] += int((n > 1).sum()); z['least'] += float(t.log2(n.double()).sum())/8
            got = w.double()-old.double(); z['D'] += float(d.square().sum()); z['E'] += float((got-d).square().sum()); z['K'] += float((got*d).sum()); z['same'] += int((w == old).sum()); z['n'] += w.numel(); out[k] = w
        t.save(out, folder/'edited.pt'); t.save(notes, folder/'record.pt')
        print(f"{arm}: equal to the original {100*z['same']/z['n']:.1f}% of {z['n']} weights, squared error over squared change {100*z['E']/z['D']:.0f}%, strength kept along the change {100*z['K']/z['D']:.1f}%")
        print(f"{arm}: edit file {Path(cut).stat().st_size} bytes, kept for undo {sum(map(len, notes.values()))} bytes, weights with a choice {z['many']}, log2 of the choices {z['least']:.0f} bytes, {time.time()-begin:.0f} s")
    if what == 'take':
        out = t.load(folder/'edited.pt'); notes = t.load(folder/'record.pt')
        for k, w in out.items():
            d = change(*edit[k]); h = h_of(k, d)
            if whole: steps(w, d, float(np.frombuffer(notes[k], np.float32)[0]), h, -1)
            else: lo, n = widths(w, d, h); w.copy_(value(lo+spread(notes[k], n)).view(w.shape))
        t.save(out, folder/'undone.pt'); print(f'{arm}: undone in {time.time()-begin:.0f} s')
    if what == 'judge':
        a, b = t.load(folder/'edited.pt'), t.load(folder/'undone.pt'); base = {k: stored(model, k[0], long[k[1]]).to(t.bfloat16) for k in a}
        print(f"{arm}: changed {sum(sha(a[k]) != sha(base[k]) for k in a)}, restored bit for bit {sum(sha(b[k]) == sha(base[k]) for k in a)} of {len(a)}, wrong weights {sum(int((b[k].view(t.int16) != base[k].view(t.int16)).sum()) for k in a)}")


if __name__ == '__main__': main(*sys.argv[1:])
