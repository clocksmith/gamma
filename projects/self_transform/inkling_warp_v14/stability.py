"""Post hoc repeat of frozen local response fits, without touching any test cases."""
import json
from pathlib import Path
import sys
from time import perf_counter

import torch as t
import basis
import fit
from common import HERE, base, check, emit, raw, runtime, sha
from packet import compress, REAL, WAVE

ARMS = ('wave','real','structured','entries','gaussian','vera')
LUT = t.round(t.sin(t.arange(1024,dtype=t.float64)*(2*t.pi/1024))*16384).long()
GRID = 1 << 23


def i8(x):
    data,unit = compress(x)
    return t.frombuffer(bytearray(data),dtype=t.int8), unit


def prepare(s, arm):
    w = s.w
    if arm=='gaussian':
        gen = t.Generator().manual_seed(71840+s.i)
        noise = t.randn(w.shape,generator=gen)
        w = ((noise-noise.mean())*(s.sigma/noise.std())+w.mean()).mul(GRID).round()/GRID
    q = w*GRID
    mask = (q!=q.round()) | (q.view(t.int32)==-2147483648) | (q.abs()>=2*GRID)
    return q.long(),mask


def motion(s,arm,r,g,scale):
    q,bad = prepare(s,arm)
    u,v = q[:,::2],q[:,1::2]
    left,right = bad[:,::2],bad[:,1::2]
    if s.inv is not None:
        p = t.empty_like(s.inv)
        p[s.inv] = t.arange(len(p))
        v = v.reshape(-1)[p].view_as(u)
        right = right.reshape(-1)[p].view_as(u)
    valid = ~(left|right)
    sigma=round(s.sigma*GRID)
    def update(partner, factor):
        if arm=='real':
            phi=(partner.abs()*16384//sigma).clamp(max=65536)*partner.sign()
        else:
            phi=LUT[(partner>>s.shift)&1023]
        n=phi*r.long()[:,None]*factor.long()[None,:]*scale
        return n.sign()*((n.abs()+(1<<28))>>29)
    da=update(v,g[::2])*valid
    second=u+da
    if s.inv is not None:
        second=second.reshape(-1)[s.inv].view_as(u)
        valid=valid.reshape(-1)[s.inv].view_as(u)
    db=update(second,g[1::2])*valid
    dv=t.stack((da,db),dim=2).reshape_as(q)
    check((q+dv).abs().max()<2*GRID,'range')
    return dv.float()/GRID


@t.no_grad()
def score(s,arm,r,g,scale,lib=None):
    check(abs(scale)<=8589934590,'gain')
    if arm=='vera':
        delta = basis.apply_vera(s.v,r.float(),g.float(),scale/2**38,s.extra)
    else:
        d=motion(s,arm,r,g,scale)
        if lib is not None:
            check(arm in ('wave','real'),'reference only')
            op=base.BHLProgramSite(s.i,*s.w.shape,REAL if arm=='real' else WAVE,1,s.shift,
                                   round(s.sigma*GRID),scale,r.numpy(),g.numpy())
            # Offline comparison, outside the resident recovery and clock tests.
            clone=s.w.clone()
            op.apply(lib,clone,1)
            check(t.equal(clone-s.w,d),'C disagreement')
            op.apply(lib,clone,-1)
            check(sha(raw(s.w))==sha(raw(clone)),'C undo')
        delta=s.v @ (s.w+d).T - s.v @ s.w.T
    return float((delta-s.z).square().sum()/s.z.square().sum())


def main(folder, library):
    runtime('st14_stability', 'teacher_capture')
    begin=perf_counter()
    lib=base.load_bhl_lib(str(library))
    hashes=fit.capture_hashes(folder)
    earlier={(r['family'],r['arm']):r['errors'] for r in
             map(json.loads,(HERE/'receipts/fits.jsonl').read_text().splitlines()) if r['event']=='selected'}
    emit(event='kernel', sha=sha(library.read_bytes()))
    for family in (1,2,0):
        sites=[basis.Target(i,folder,hashes) for i in range(family,96,4)]
        energy=[]
        for site in sites:
            z=site.z.double()
            spec=t.linalg.eigvalsh(z@z.T).clamp_min(0)
            energy.append(float(spec[-4:].sum()/spec.sum()))
        emit(event='target_rank',family=family,top4=energy)
        for seed in range(1407,1412):
            basis.SEED=fit.SEED=seed
            for arm in ARMS:
                (r,g),a,err,epoch=fit.fit(family,sites,arm)
                if seed==1407:
                    check(err==earlier[family,arm],'different initial fit')
                r,rs=i8(r)
                g,gs=i8(g)
                c=lib if seed==1407 and arm in ('wave','real') else None
                errors=[score(s,arm,r,g,round(alpha*(rs*gs)*(1<<38)),c)
                        for s,alpha in zip(sites,a,strict=True)]
                emit(event='repeat',family=family,seed=seed,arm=arm,epoch=epoch,
                     c_checked=c is not None,errors=errors,average=sum(errors)/len(errors),
                     smooth=sum(err)/len(err),elapsed=round(perf_counter()-begin,2))
    emit(event='complete',seconds=perf_counter()-begin)


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]))
