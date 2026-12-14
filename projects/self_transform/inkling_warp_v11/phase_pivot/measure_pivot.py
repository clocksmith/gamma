"""Numerical transfer on three preselected projection depths. Only public
LoRA coefficients, the common trained tables and owner-supplied base weights.
"""
import argparse,hashlib,json,math,resource,sys,time
from pathlib import Path
import numpy as np
import torch as t

import budget_map as bm
import fit_real as cx
from fit_real import read,write
from complex_map import sha
from train_functions import initial,svd
from path_dp import require
from pt_code import load_table,SIZE
import pt_packet as packet
import pt_fit as path
import solver
import witness

SITES=(8,14,20)
DATA=Path('../phase_path/learned')
DEST=Path('measurements')
now=time.perf_counter


def mem():return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)


def bbox(start):
    require(mem()<6*2**30 and now()-start<10800,'CPU resource budget')


def key(i):return f'model.layers.{i}.'+cx.MOD


def start_pins():
    ref=read(Path('../native_gauge/measured/projections.json'))
    cx.PINS.clear()
    for i in SITES:
        r,=[v for v in ref if v['key']==key(i)]
        cx.PINS[i]=r['raw']


def deploy(base,site,wire,target,sse,book=None,code=None):
    q,s,root=base
    t0=now()
    if book is None:
        a,b,angles,live=bm.decode(wire,site,root)
        require(not live and not angles.any(),'fixed coefficient path')
    else:
        a,b=packet.unpack(wire,site,root,book,code)
    pred=witness.calculate(q,s,a,b,target)
    decode_s=now()-t0-pred['seconds']
    if book is not None:
        run=packet.run(q,s,site,root,book,code,wire,target,sse)
    else:
        run=bm.pair(q,s,site,root,wire,target,sse)
        fwd=bm.transition(q,s,site,root,root,wire,1)
        undo=bm.transition(q,s,site,root,fwd['sha'],wire,-1)
        run.update(repeat=fwd,back=undo)
    require(run['undo']['sha']==run['back']['sha']==root and
            pred['active']==run['apply']['sha']==run['repeat']['sha'] and
            math.isclose(pred['sse'],run['apply']['sse'],rel_tol=1.e-10,abs_tol=1.e-18)
            and pred['changed']==run['apply']['changed'] and pred['nearest']<=pred['sse']+1.e-16,'readback')
    return dict(**run,witness=pred,extra_decode_s=decode_s)


def measure(site,base,j,release,files,factors,library,began):
    start=now()
    q,s,root=base
    a,b=factors
    spec=read(cx.SOURCE/'spectra'/f'{j:02d}.json')
    require(files['model']['sha256']==spec['file_sha'] and spec['commit']==release['commit'],'source')
    coef=release['alpha']/release['rank']
    target=((b.double()@a.double())*coef).numpy()
    ss=float(np.square(target).sum())
    u,v,d=svd(a,b,coef)
    t.testing.assert_close(d,t.tensor(spec['singular'][key(site)],dtype=t.float64),atol=1.e-12,rtol=1.e-8)
    require(np.isfinite(target).all() and ss>0 and math.isclose(ss,float(d.square().sum()),rel_tol=1.e-8),'energy')
    meta=dict(site=site,index=j,initial=root,repo=release['repo'],commit=release['commit'],
              public=spec['file_sha'],ss=ss,raw=cx.PINS[site],factor=sha(a,b),source_rank=len(a),
              scale=coef,svd_s=now()-start,arms={})
    arms=meta['arms']
    for tag,bits in [('four8',4),('byte4',8)]:
        tic=now()
        proposal=initial(tag,u,v,t.ones(2,dtype=t.float64))
        wire=bm.fixed(site,root,proposal,bits)
        fit_s=now()-tic
        arms[tag]=dict(fit_s=fit_s,**deploy(base,site,wire,target,ss))
    tic=now()
    u,v=u.numpy(),v.numpy()
    shared=solver.controls.prepare(u,v)
    meta['menu_s']=now()-tic
    for name in ('twist','free'):
        tic=now()
        book=library[name]
        prior=load_table(book,name)
        seed,angles,trace=path.optimize(u,v,shared,prior)
        wire=packet.encode(site,root,name,book,seed,angles)
        fit_s=now()-tic
        dependence=hashlib.sha256(book).hexdigest()
        arms[name]=dict(fit_s=fit_s,training=trace,dependency=dependence,
                         **deploy(base,site,wire,target,ss,name,book))
        require(math.isclose(arms[name]['witness']['continuous'],trace['sse'][-1],rel_tol=1.e-8,
                             abs_tol=1.e-17),'initial source')
        if name=='twist':continue
        for method in solver.METHODS:
            bbox(began)
            tic=now()
            terms,detail=solver.solve(u,v,seed,angles,prior,method,site,j)
            wire=packet.encode(site,root,name,book,terms,angles)
            seconds=now()-tic
            obs=deploy(base,site,wire,target,ss,name,book)
            require(math.isclose(obs['witness']['continuous'],detail['losses'][-1],rel_tol=1.e-8,
                                 abs_tol=1.e-17),'finite objective')
            arms[method]=dict(fit_s=seconds,training=detail,dependency=dependence,**obs)
    for r in arms.values():
        rank=r['witness']['rank']
        r['svd_tail']=float(d[rank:].square().sum())
        require(r['witness']['continuous']+1.e-12*ss>=r['svd_tail'],'pre-lattice rank')
    meta.update(seconds=now()-start,peak=mem(),grid=sha(q,s))
    return meta


def main(pipe):
    t.set_num_threads(1)
    t.use_deterministic_algorithms(True)
    t.set_grad_enabled(False)
    start=now()
    start_pins()
    require(sys.byteorder=='little' and bm.alphabet_bytes('phase')==Path('../complex_budget/alphabet.bin').read_bytes(),
            'alphabet')
    declared=read(DATA/'comparison.json')
    library={name:(DATA/(name+'.bin')).read_bytes() for name in ('twist','free')}
    for name,b in library.items():
        require(len(b)==SIZE[name] and sha(b)==declared['methods'][name]['sha'],'table')
    DEST.mkdir()
    all_sites={}
    booked=read(Path('../peft_live/receipts/start.json'))['projection']
    for i in SITES:
        q,s,root=cx.grid(i,pipe)
        old=booked[key(i)]
        require(sha(q)==old['code_sha'] and sha(s)==old['scale_sha'],'earlier Q16')
        all_sites[i]=q.numpy(),s.numpy(),root
    require(not pipe or not sys.stdin.buffer.read(1),'extra weights')
    ready=now()
    releases=cx.acquire()
    got=now()
    for site in SITES:
        folder=DEST/str(site)
        folder.mkdir()
        for j,row,files,store in releases:
            bbox(start)
            r=measure(site,all_sites[site],j,row,files,store[site],library,start)
            write(folder/f'{j:02d}.json',r)
            print('site',site,'release',j,'s',round(r['seconds'],3),'peak',mem(),flush=True)
    bbox(start)
    write(DEST/'resources.json',dict(python=sys.version,torch=str(t.__version__),numpy=np.__version__,
        platform=sys.platform,peak=mem(),read_s=ready-start,public_s=got-ready,seconds=now()-start))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--pipe',action='store_true')
    p.add_argument('--public-factors',action='store_true',required=True)
    main(p.parse_args().pipe)
