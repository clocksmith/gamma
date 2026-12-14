"""PR01 study. Actual LoRA factors and gated inputs, in-memory packets, no new generations."""
import argparse,gc,json,math,resource,sys,time
from pathlib import Path
import numpy as np
import torch as t
import fit_real as cx
import fit_budget as ft
import budget_map as bm
from fit_real import read,write
from train_functions import svd,initial
from complex_map import sha
from functions import MODES,HEAD,PRIOR,SITES,RAW,mappings
import response_map as rm
import responses as rp
from check_capture import audit,check
from score_response import pick

cx.PINS.clear()
cx.PINS.update(RAW)

def activation(cache,j,study,site):
    key={'fit':'common','transfer':'shift'}[study]
    rec=read(Path('checks')/f'{j:02d}.json')['panels'][key]['tap']
    data=(cache/f'{j:02d}.{key}.f32').read_bytes()
    check(sha(data)==rec['sha'],'input tap')
    x=np.frombuffer(data,dtype='<f4').reshape(15,16,3072)
    x=x[np.array(rec['calls'])==site].astype(float).reshape(-1,3072)
    check(len(x)==(48 if 6<=site<18 else 16) and np.isfinite(x).all(),'sample')
    return x

def compile_all(site,root,u,v,x):
    packets={}
    hist={}
    for name in MODES[:2]:
        start=time.perf_counter()
        init=initial(name,u,v,t.tensor([1.,1.]))
        packets[name]=rm.plain(site,root,name,init)
        hist[name]=dict(fit_s=time.perf_counter()-start,terms=init.u.shape[1])
    u,v=u.numpy(),v.numpy()
    tic=time.perf_counter()
    codes,angles,info=ft.solve(u,v,ft.prepare(u,v),'phase',True)
    packets['geometric']=rm.encode(site,root,'geometric',codes,angles)
    hist['geometric']=dict(**info,fit_s=time.perf_counter()-tic,terms=len(codes),
                            angles=angles.tolist())
    tic=time.perf_counter()
    l,r,y,rho=rp.target_basis(u,v,x)
    check(abs(ft.errsq(u,v,l,r))<1.e-11*rp.norm2(l.T@l),'change of basis')
    ops=rp.solvers(y)
    init=rp.best_rates(l,r,y,ft.prepare(l,r))
    common=time.perf_counter()-tic
    for name in MODES[3:]:
        start=time.perf_counter()
        codes,keys,info=rp.fit(l,r,y,ops,init,name)
        packets[name]=rm.encode(site,root,name,codes,keys)
        elapsed=time.perf_counter()-start
        kind,a,b=rm.decode(packets[name],site,root)
        check(kind==name and math.isclose(info['loss'][-1],rp.loss(l,r,y,a,b),rel_tol=1.e-9),
              'fit-to-decoder agreement')
        hist[name]=dict(**info,fit_s=elapsed,terms=len(codes),
                        descriptors=[[a.desc(),b.desc()] for a,b in codes])
    return packets,dict(common_s=common,rho=rho,fit=hist)

def grid(site,pipe):
    q,s,root=cx.grid(site,pipe)
    old=read(cx.SOURCE/'receipts/start.json')['projection'][f'model.layers.{site}.'+cx.MOD]
    check(sha(q)==old['code_sha'] and sha(s)==old['scale_sha'],'grid differs from live model')
    return q.numpy(),s.numpy(),root

def squared_y(matrix,x):
    return [rp.norm2(matrix@h.T) for h in np.split(x,len(x)//16)]

def run_one(j,row,files,ab,site,base,cache,study,bank):
    start=time.perf_counter()
    q,s,root=base
    a,b=ab
    gain=row['alpha']/row['rank']
    x=activation(cache,j,study,site)
    target=((b.double()@a.double())*gain).numpy()
    ss=rp.norm2(target)
    key=(site,j)
    resp=squared_y(target,x)
    check(ss>0 and min(resp)>0,'zero reference')
    # Floor for WEIGHT error only. A different rounded field can have less response error.
    nearest=bm.nint(target/s)
    rm.bm.safe(q+nearest)
    diff=nearest*s-target
    r=dict(index=j,repo=row['repo'],commit=row['commit'],source=files,site=site,
           study=study,factor_sha=sha(a,b),projector_sha=RAW[site],input_sha=sha(x),initial=root,
           ss=ss,energy=resp,direct_sse=rp.norm2(diff),direct_errors=squared_y(diff,x),
           arms={},preparation_s=time.perf_counter()-start)
    del diff,nearest
    if study=='fit':
        check(key not in bank,'already fitted')
        tic=time.perf_counter()
        u,v,d=svd(a,b,gain)
        ref=read(cx.SOURCE/'spectra'/f'{j:02d}.json')['singular'][f'model.layers.{site}.'+cx.MOD]
        t.testing.assert_close(d,t.tensor(ref,dtype=t.float64),atol=1.e-12,rtol=1.e-8)
        check(math.isclose(ss,float(d.square().sum()),rel_tol=1.e-8),'spectrum energy')
        r['svd_s']=time.perf_counter()-tic
        bank[key],details=compile_all(site,root,u,v,x)
        r.update(details)
        check(math.isclose(r['rho'],ss/sum(resp),rel_tol=1.e-9),'calibration weight')
    if site in PRIOR:
        old=read(Path('../complex_budget/measured')/str(site)/f'{j:02d}.json')
        check(old['factor_sha']==r['factor_sha'] and old['initial']==root,'different calibration source')
    for name in MODES:
        out=rm.execute(bank[key][name],site,root,q,s,target,np.split(x,len(x)//16))
        check(out['apply']['sse']>=r['direct_sse']-1.e-11*ss,'below weight floor')
        if site in PRIOR and name in MODES[:3]:
            oldname='phase_turn' if name=='geometric' else name
            check(old['arms'][oldname]['apply']['sha']==out['apply']['sha'],'previous packet parity')
        r['arms'][name]=out
    r.update(wall_s=time.perf_counter()-start,peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return r

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--public-factors',required=True,action='store_true')
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--pipe',action='store_true')
    args=p.parse_args()
    start=time.perf_counter()
    t.set_num_threads(1)
    t.set_grad_enabled(False)
    t.use_deterministic_algorithms(True)
    check(sys.byteorder=='little','byte order')
    check(audit(Path('checks'),read('identity.json'))==read('checks/verdict.json'),'acquisition')
    check(Path('../complex_budget/alphabet.bin').read_bytes()==bm.alphabet_bytes('phase'),'shared constants')
    args.out.mkdir()
    grids={k:grid(k,args.pipe) for k in SITES}
    prep=time.perf_counter()
    sources=cx.acquire()
    fetched=time.perf_counter()
    bank={}
    for study in ('fit','transfer'):
        if study=='transfer':
            sel=pick(args.out)
            leaf=args.out/'selection.json'
            write(leaf,sel)
            check(read(leaf)==pick(args.out),'selection')
            check(len(bank)==63 and sum(map(len,bank.values()))==630,'packet count')
            print('fixed choice',sel['winner'],'fit digest',sel['sha'],flush=True)
        for site in SITES:
            folder=args.out/study/str(site)
            folder.mkdir(parents=True)
            for j,row,files,saved in sources:
                check(time.perf_counter()-start<7150,'execution budget')
                r=run_one(j,row,files,saved[site],site,grids[site],args.cache,study,bank)
                if study=='transfer':
                    old=read(args.out/'fit'/str(site)/f'{j:02d}.json')
                    for name,rec in r['arms'].items():
                        prev=old['arms'][name]
                        check(prev['packet_sha']==rec['packet_sha'] and
                              prev['apply']['sha']==rec['apply']['sha'],'different deployment')
                write(folder/f'{j:02d}.json',r)
                print(study,site,j,round(r['wall_s'],2),'seconds',flush=True)
                del r
                gc.collect()
    write(args.out/'timing.json',dict(elapsed_s=time.perf_counter()-start,
           grid_start_s=prep-start,public_factor_s=fetched-prep,torch=str(t.__version__),
           bank_bytes=sum(len(p) for row in bank.values() for p in row.values()),
           map_bytes=sum(x.nbytes for x in mappings()),numpy=np.__version__,
           platform=sys.platform,peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))

if __name__=='__main__':main()
