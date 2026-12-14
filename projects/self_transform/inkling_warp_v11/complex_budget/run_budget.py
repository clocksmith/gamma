"""Refit discrete finite programs on all admitted adapter weights. CPU and numeric data only."""
import argparse,gc,math,resource,sys,time
from pathlib import Path
import numpy as np
import torch as t
import fit_real as cx
import fit_budget as ft
import budget_map as bm
from complex_map import check,sha,round_at
from train_functions import initial,svd
from report_budget import pick,STRATEGIES
from fit_real import read,write

cx.PINS[11]='49c834a51d2c5e8a8e2684a468a84065663fe9ce6be047e98fdbafea40dcaf1d'

def score_pair(rec,packet,q,s,target):
    z=bm.pair(q.numpy(),s.numpy(),rec['site'],rec['initial'],packet,target.numpy(),rec['ss'])
    check(z['relative']>=rec['floor']-1.e-10,'below rounding floor')
    return z

def evaluate(rec,q,s,target,uv):
    u,v=uv
    arms=rec['arms']
    site,root=rec['site'],rec['initial']
    for name,bits in [('four8',4),('byte4',8)]:
        wall=time.perf_counter()
        ck=initial(name,u,v,t.tensor([1.,1.]))
        packet=bm.fixed(site,root,ck,bits)
        train=time.perf_counter()-wall
        z=score_pair(rec,packet,q,s,target)
        arms[name]=dict(z,fit_s=train,wall_s=time.perf_counter()-wall)
        if site in (17,23) and rec.get('index'):
            old=read(Path('../complex_lora/measured')/str(site)/f"{rec['index']:02d}.json")
            check(z['apply']['sha']==old['arms'][name]['apply']['sha'],'failed CX01 parity')
    u,v=u.numpy(),v.numpy()
    begin=time.perf_counter()
    common=ft.prepare(u,v)
    rec['all_starting_responses_s']=time.perf_counter()-begin
    for policy in STRATEGIES:
        wall=time.perf_counter()
        turn=policy.endswith('_turn')
        method=policy.split('_')[0]
        codes,angles,hist=ft.solve(u,v,common,method,turn)
        a,b=ft.factors(codes)
        err=np.square(a@ft.rotate(b,-angles)-target.numpy()).sum()
        check(math.isclose(err,hist['sse'][-1],rel_tol=1.e-9,abs_tol=1.e-16),'low-rank loss')
        fields=dict(**hist,angles=angles.tolist(),descriptor=[[x.desc(),y.desc()] for x,y in codes],
                    code_bytes=672*sum(hist['rates']),alphabet_bytes=len(bm.alphabet_bytes(method)),
                    fit_s=time.perf_counter()-wall)
        del a,b
        for live in ((False,True) if turn else (False,)):
            encode=time.perf_counter()
            packet=bm.encode(site,root,codes,angles,live)
            encode_s=time.perf_counter()-encode
            z=score_pair(rec,packet,q,s,target)
            arms[policy+('_live' if live else '')]=dict(z,**fields,encode_s=encode_s)
    return rec

def one(j,row,files,ab,site,q,s,root):
    start=time.perf_counter()
    a,b=ab
    gain=row['alpha']/row['rank']
    target=(b.double()@a.double())*gain
    u,v,d=svd(a,b,gain)
    reference=read(cx.SOURCE/'spectra'/f'{j:02d}.json')['singular'][f'model.layers.{site}.'+cx.MOD]
    t.testing.assert_close(d,t.tensor(reference,dtype=t.float64),atol=1.e-12,rtol=1.e-8)
    ss=float(target.square().sum())
    nearest=round_at(target/s)
    check((nearest+q).abs().max()<=32767,'nearest overflow')
    floor=math.sqrt(float((nearest*s-target).square().sum())/ss)
    del nearest
    rec=dict(index=j,repo=row['repo'],commit=row['commit'],factor_sha=sha(a,b),site=site,
             source=files,projector_sha=cx.PINS[site],initial=root,ss=ss,
             floor=floor,preparation_s=time.perf_counter()-start,arms={})
    evaluate(rec,q,s,target,(u,v))
    rec.update(wall_s=time.perf_counter()-start,peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return rec

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--pipe',action='store_true')
    p.add_argument('--public-factors',action='store_true',required=True)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    t.set_num_threads(1)
    t.set_grad_enabled(False)
    t.use_deterministic_algorithms(True)
    check(sys.byteorder=='little','machine byte order')
    check(Path('alphabet.bin').read_bytes()==bm.alphabet_bytes('phase'),'dictionary changed')
    args.out.mkdir(exist_ok=True)
    runstart=time.perf_counter()
    # No matrix from the transfer site is read here until after selection.
    sources=cx.acquire()
    for site in (17,23,11):
        if site==11:
            choice=pick(args.out)
            locked=args.out/'selection.json'
            if not locked.exists():write(locked,choice)
            check(read(locked)==choice,'altered choice')
            print('Selected from layers 17 and 23',choice['winner'],flush=True)
        grid=cx.grid(site,args.pipe)
        base=args.out/str(site)
        base.mkdir(exist_ok=True)
        for j,row,files,saved in sources:
            dst=base/f'{j:02d}.json'
            if dst.exists():
                check(read(dst)['initial']==grid[2],'wrong prior')
                continue
            result=one(j,row,files,saved[site],site,*grid)
            write(dst,result)
            print('site',site,'adapter',j,'s',round(result['wall_s'],2),
                  {a:round(b['relative'],6) for a,b in result['arms'].items()},flush=True)
            del result
            gc.collect()
        del grid
    write(args.out/'timing.json',dict(elapsed_s=time.perf_counter()-runstart,torch=t.__version__,
          numpy=np.__version__,platform=sys.platform,peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))

if __name__=='__main__':main()
