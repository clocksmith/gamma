"""Fit all functions to numerical LoRA target updates only. No network code is loaded."""
from pathlib import Path
import argparse,gc,json,math,os,resource,sys,time
import torch as t
from matrix import H,W,matrix
from complex_map import ARMS,check,view,sha,round_at,encode,apply_pair
from train_functions import initial,svd,fit
from public_data import roster,read_public,sites

PINS={17:'256633410371e4b5f0ad6ab901ddeb78b64a7caaa30c1b621d2b6b8070c96ae3',
      23:'3f4e5de3083c8602205cd63e7dea7e8d18ea38bf02db42fb90ad230357da2ad6'}
MOD='self_attn.o_proj.linear.weight'
SOURCE=Path('../peft_live')
def read(path):return json.loads(Path(path).read_bytes())
def write(path,info):
    with Path(path).open('x') as f:
        json.dump(info,f,indent=2,sort_keys=True,allow_nan=False)
        f.write('\n')

def acquire():
    out=[]
    records=roster(Path('../peft_check'))
    for j,(pin,row) in enumerate(records[:9],1):
        # The actual checkpoint manifest has already been audited in peft_check.
        # Only reconstitute that frozen subset for the common file validator.
        catalog={f'model.layers.{i}.'+name:{'shape':list(shape),'dtype':'BF16'}
                 for (i,name),shape in sites(row).items()}
        pairs,files=read_public(pin,row,catalog)
        saved={i:tuple(z.clone() for z in pairs[i,MOD]) for i in PINS}
        del pairs
        out.append((j,row,files,saved))
        print('verified source',j,'bytes',files['model']['bytes'],flush=True)
    return out

def grid(site,pipe):
    buf=bytearray(sys.stdin.buffer.read(2*H*W)) if pipe else matrix(site)
    check(sha(buf)==PINS[site],'projection bytes')
    w=t.frombuffer(buf,dtype=t.bfloat16).reshape(H,W).float()
    s=w.abs().amax(1,keepdim=True)/16384.
    check(t.isfinite(w).all() and s.min()>0,'weight range')
    q=(w/s+.5).floor().short()
    return q,s,sha(q,s)

def one(j,row,files,ab,site,q,s,root):
    start=time.perf_counter()
    a,b=ab
    gain=row['alpha']/row['rank']
    target=(b.double()@a.double())*gain
    u,v,d=svd(a,b,gain)
    reference=read(SOURCE/'spectra'/f'{j:02d}.json')['singular'][f'model.layers.{site}.'+MOD]
    t.testing.assert_close(d,t.tensor(reference,dtype=t.float64),atol=1.e-12,rtol=1.e-8)
    ss=float(target.square().sum())
    check(math.isclose(ss,float(d.square().sum()),abs_tol=1.e-18,rel_tol=1.e-8),'projection norm')
    levels=t.tensor([math.sqrt(ss/(H*W)),float((q.double()*s).square().mean().sqrt())],dtype=t.float64)
    nearest=round_at(target/s)
    check((nearest+q).abs().max()<=32767,'nearest overflow')
    floor=math.sqrt(float((nearest*s-target).square().sum())/ss)
    del nearest
    receipt=dict(index=j,repo=row['repo'],commit=row['commit'],factor_sha=sha(a,b),site=site,source=files,
                 projector_sha=PINS[site],initial=root,ss=ss,best_rank8=math.sqrt(float(d[8:].square().sum())/ss),
                 floor=floor,levels=levels.tolist(),preparation_s=time.perf_counter()-start,arms={})
    for arm in ARMS:
        start_arm=time.perf_counter()
        opts=initial(arm,u,v,levels)
        init_packet=encode(arm,site,root,opts)
        initial_s=time.perf_counter()-start_arm
        c,trace=fit(arm,opts,q,s,target)
        packet=encode(arm,site,root,c)
        fit_s=time.perf_counter()-start_arm-initial_s
        check(len(packet)==21760,'budget')
        out=apply_pair(q,s,packet,site,root,target)
        check(out['relative']+1.e-10>=floor,'below round-to-nearest floor')
        receipt['arms'][arm]=dict(**out,fn=c.fn.float().tolist(),trace=trace,initial_s=initial_s,fit_s=fit_s,
                                  start_sha=sha(init_packet),total_s=time.perf_counter()-start_arm)
    receipt.update(wall_s=time.perf_counter()-start,peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return receipt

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
    from compare_cx import choose
    grids={k:grid(k,args.pipe) for k in PINS}
    args.out.mkdir(exist_ok=True)
    runstart=time.perf_counter()
    sources=acquire()
    for site in (17,23):
        base=args.out/str(site)
        base.mkdir(exist_ok=True)
        if site==23:
            choice=choose(args.out/'17')
            locked=args.out/'selection.json'
            if not locked.exists():write(locked,choice)
            check(read(locked)==choice,'altered selection')
            print('chosen from the first nine',choice['winner'],flush=True)
        for j,row,files,saved in sources:
            dst=base/f'{j:02d}.json'
            if dst.exists():
                check(read(dst)['initial']==grids[site][2],'wrong prior')
                continue
            result=one(j,row,files,saved[site],site,*grids[site])
            write(dst,result)
            print('site',site,'adapter',j,'s',round(result['wall_s'],2),
                  {a:round(b['relative'],5) for a,b in result['arms'].items()},flush=True)
            del result
            gc.collect()
    write(args.out/'timing.json',dict(elapsed_s=time.perf_counter()-runstart,torch=t.__version__,
          platform=sys.platform,peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
if __name__=='__main__':main()
