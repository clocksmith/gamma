"""Whole-bundle refusal and independent reference checks. Never clone live matrices."""
import hashlib
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

import numpy as np
import torch as t
from common import NAMES, SHAPES, base, check, emit, raw, read_tensor, runtime, sha
from packet import Engine, WAVE, REAL, RANK1, Q2, ANCHOR, RAW, SIZE, Refusal, encode, decode
from screen import reference


def digest(ws, bf16=False):
    h = hashlib.sha256()
    for w in ws:
        h.update(raw(w.bfloat16().view(t.int16) if bf16 else w))
    return h.hexdigest()


def example(mode, axis, seed, meta, bad=False):
    rng = t.Generator().manual_seed(seed)
    def rand(n):
        if bad:
            return t.ones(n)
        if mode == Q2:
            return t.randn(4, n, generator=rng).clamp(-3, 3)/3
        return t.randn(n, generator=rng).clamp(-3, 3)/3
    factors = [(rand(m), rand(n)) for m, n in SHAPES]
    if axis == ANCHOR:
        for _, b in factors:
            b[:32] = 0
    sets = [(.002 if mode != Q2 else .0007, shift, sigma, 1) for shift, sigma in meta]
    if bad:
        sets[-1] = (5., *sets[-1][1:])
    return encode(mode, axis, factors, sets)


def check_kernel(lib):
    """Portable smoke check, one site. Also detects a mistaken scale convention."""
    from packet import Site
    import ctypes as c
    kernel = c.CDLL(str(lib)).st14_apply
    rng = t.Generator().manual_seed(140)
    for mode in (WAVE, REAL, RANK1, Q2):
        x = t.randn(7, 2304, generator=rng).mul_(.03).bfloat16().float()
        x[0, :6] = t.tensor([0., -0., 1.e-24, -.01, -.012, .3])
        original = x.clone()
        code = lambda n: t.randint(-127, 128, (n,), generator=rng, dtype=t.int8)
        r, g = code(7), code(2304)
        def call(sign, scale):
            site = Site(x.data_ptr(), r.data_ptr(), g.data_ptr(), scale, 7, 2304, mode, 8, 250000, 1)
            a,b,f = c.c_int64(),c.c_int64(),c.c_int()
            return kernel(c.byref(site), 1, sign, 1, c.byref(a), c.byref(b), c.byref(f))
        scale = 456789 if mode < Q2 else 45000000
        check(call(1, scale) == 0 and not t.equal(x, original), 'no edit')
        if mode in (WAVE, REAL):
            expected = reference(original, r.numpy(), g.numpy(), mode, scale, 8, 250000)
            check(sha(raw(x)) == sha(raw(expected)), 'independent arithmetic')
        else:
            from packet import unpack_codes
            a = lambda v: unpack_codes(raw(v)) if mode == Q2 else v.double().unsqueeze(0)
            u = a(r).double().T @ a(g).double() * scale / 32768
            q = ((original.double() * 8388608 + u.sign() * (u.abs()+.5).floor()) / 8388608).float()
            grid = original * 8388608
            invalid = ((grid != grid.round()) | (grid.view(t.int32) == -2147483648))
            mask = invalid.view(len(x),-1,2).any(2).repeat_interleave(2, dim=1)
            q[mask] = original[mask]
            check(sha(raw(x)) == sha(raw(q)), 'additive arithmetic')
        check(call(-1, scale) == 0 and sha(raw(x)) == sha(raw(original)), 'inverse')
        check(call(1, 1 << 40) == -3 and sha(raw(x)) == sha(raw(original)), 'gain guard')
    emit(event='smoke', passed=4)


def exercise(lib, cycles):
    start = perf_counter()
    ws = [read_tensor(f'model.layers.{i}.{n}') for i in range(24) for n in NAMES]
    meta = [(base.pick_lut_shift_q23(float(w.std()))[0], round(float(w.std())*(1<<23))) for w in ws]
    eng = Engine(lib, ws)
    orig, bf = digest(ws), digest(ws, True)
    emit(event='ready', manifest_words=sum(w.numel() for w in ws), original=orig, bf16=bf,
         live=sum(w.nbytes for w in ws), bundle=SIZE, seconds=perf_counter()-start, library=sha(lib.read_bytes()))

    for cause, flag, code in [('overflow',True,-2), ('nonfinite',False,-1)]:
        packet = example(RANK1, RAW, 99, meta, flag)
        if not flag:
            saved = ws[-1][-1,-1].item()
            ws[-1][-1,-1] = float('nan')
        before = digest(ws)
        try:
            eng.apply(packet, 1)
            raise AssertionError('accepted invalid bundle')
        except Refusal as e:
            check(str(e) == f'site=95, rc={code}', str(e))
        check(before == digest(ws), 'partial write')
        if not flag:
            ws[-1][-1,-1] = saved
        check(digest(ws) == orig,'fixture')
        emit(event='refusal', site=95, cause=cause, mutated_bytes=0, sha=before)

    packets = {k:example(mode, axis, seed, meta) for k,mode,axis,seed in (
        ('A',WAVE,RAW,1), ('B',WAVE,ANCHOR,2), ('C',REAL,RAW,3), ('D',Q2,RAW,4))}
    for name, p in packets.items():
        try:
            decode(p[:-1]+bytes([p[-1]^1]))
        except ValueError:
            pass
        else:
            raise AssertionError('checksum')
        with eng.installed(p) as times:
            h = digest(ws)
            check(h != orig, 'no active update')
        check(digest(ws) == orig, 'return')
        emit(event='single', arm=name, active=h, packet=sha(p), timings=times)
    try:
        with eng.installed(packets['A']):
            raise InterruptedError('controlled')
    except InterruptedError:
        check(digest(ws) == orig, 'unwind')
    # First measure BC installed directly. Every subsequent BC is reached by a peel.
    hashes = {'':orig}
    steps = []
    state = ''
    def switch(target):
        nonlocal state
        same = 0
        while same < min(len(target),len(state)) and target[same] == state[same]:
            same += 1
        t0 = perf_counter()
        stages = [eng.apply(packets[k], -1) for k in reversed(state[same:])]
        stages += [eng.apply(packets[k], 1) for k in target[same:]]
        ms = (perf_counter()-t0)*1000
        value = digest(ws)
        check(hashes.setdefault(target,value) == value, 'stack disagreement')
        row = dict(old=state, new=target, n=len(stages), ms=ms, verified_ms=(perf_counter()-t0)*1000,
                   sha=value, index=len(steps))
        steps.append(row)
        emit(event='switch', **row)
        state = target
    for s in ['BC', '', 'BA', '']:
        switch(s)
    for _ in range(cycles):
        for s in ['A','AB','ABC','BC','B','BA','BAC','D','DA','']:
            switch(s)
    check(hashes['AB'] != hashes['BA'] and digest(ws, True) == bf and state == '', 'final')
    timed = steps[4:]
    emit(event='integrity', total=len(steps), measured=len(timed), peels=cycles, restored=orig, bf16=bf,
         ab=hashes['AB'], ba=hashes['BA'], seconds=perf_counter()-start,
         median_ms=median(s['ms'] for s in timed), worst_ms=max(s['ms'] for s in timed),
         worst_verified_ms=max(s['verified_ms'] for s in timed))


if __name__ == '__main__':
    library = Path(sys.argv[1]).resolve()
    check_kernel(library)
    if '--full' in sys.argv:
        runtime('st14_integrity', '96-sites')
        exercise(library, 10)
