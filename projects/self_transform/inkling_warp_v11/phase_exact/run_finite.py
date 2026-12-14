"""Numeric files only. Verify each target against the preceding adapter and geometry studies."""
import argparse,json,resource,sys,time
from pathlib import Path
import numpy as np
import torch as t
import budget_map as bm
import fit_real as cx
from fit_real import read,write
from complex_map import sha as factor_hash
from public_data import roster,sites,read_public
from matrix import matrix
from fc import sha,require,exact,make,execute
from literal import oracle_check

LAYERS=(4,6,7,8,9,10,13,14,16,18,19,20,22)
WHICH=(3,4,5,8)
PRIMARY=Path('../radius/measured')
def sources():
    out={}
    for i,(pin,row) in enumerate(roster(Path('../peft_check'))[:9],1):
        if i not in WHICH:continue
        catalog={f'model.layers.{j}.'+name:{'shape':list(shape),'dtype':'BF16'}
                 for (j,name),shape in sites(row).items()}
        pairs,files=read_public(pin,row,catalog)
        out[i]=(row,files,{site:tuple(y.clone() for y in pairs[site,cx.MOD]) for site in LAYERS})
        print('checked',i,files['model']['sha256'],flush=True)
        del pairs
    return out

def pool(errors,s,bits):
    require(errors.dtype==np.int64 and errors.shape==(len(s),) and (errors>=0).all(),'row loss')
    ans=0
    for f,d in zip(s.ravel(),errors,strict=True):
        n,m=float(f).as_integer_ratio()
        q,r=divmod((n*n)<<bits,m*m)
        require(r==0,'scales')
        ans+=int(d)*q
    return ans

def one(site,i,raw,q,s,row,files,ab,prev):
    start=time.perf_counter()
    initial=sha(q,s)
    a,b=ab
    require((i,site,row['repo'],row['commit'],files['model']['sha256'],factor_hash(a,b),initial,raw)==
            (prev['index'],prev['site'],prev['repo'],prev['commit'],prev['source']['model']['sha256'],
             prev['factor_sha'],prev['initial'],prev['raw']),'different base or adapter')
    # No copy of the original code matrix. The scored target is needed only in the search phase.
    target=np.empty_like(q)
    for k in range(0,len(q),64):
        sl=slice(k,k+64)
        change=(b[sl].double()@a.double()).numpy()*(row['alpha']/row['rank'])
        target[sl]=bm.safe(q[sl]+bm.nint(change/s[sl])).astype('<i2')
    require(sha(target)==prev['target_sha'],'direct deployment mismatch')
    mark=time.perf_counter()
    j,k,pairs,loss,steps=exact(q,target)
    stage=time.perf_counter()
    results=oracle_check(q,target,j,k,pairs,loss)
    del target
    after=time.perf_counter()
    bound=prev['bounds']
    arms={}
    for a0,(name,param,r,info) in enumerate(zip(('direct','wide'),(j,k),(None,pairs),results,strict=True)):
        tab,digest=info
        digest.update(s)
        score=pool(loss[:,a0],s,bound['bits'])
        require(bound['q14']<=score<=bound['target'],'outside prior bounds')
        packet=make(initial,q,param,r)
        install=execute(q,s,initial,initial,packet,1)
        require(install['after']==digest.hexdigest(),'mismatch with reconstructed words')
        undo=execute(q,s,initial,install['after'],packet,-1)
        require(undo['after']==initial,'failed unwind')
        arms[name]=dict(**tab,packet_bytes=len(packet),packet_hash=sha(packet),apply=install,undo=undo,
                        score=score)
    return dict(site=site,index=i,repo=row['repo'],public=files['model']['sha256'],commit=row['commit'],
                raw=raw,initial=initial,target=prev['target_sha'],factor=prev['factor_sha'],
                bits=bound['bits'],energy=bound['target'],visits=steps.tolist(),arms=arms,
                target_s=mark-start,solve_s=stage-mark,independent_s=after-stage,elapsed_s=time.perf_counter()-start)

def main(args):
    t.set_num_threads(1)
    t.set_grad_enabled(False)
    t.use_deterministic_algorithms(True)
    args.out.mkdir()
    tic=time.perf_counter()
    source=sources()
    lead=time.perf_counter()-tic
    summary=read('../radius/verdict.json')['primary']
    require(list(LAYERS)==summary['sites'] and list(WHICH)==
            [int(k) for k,z in summary['releases'].items() if 'q14' not in z['below']['four8']],'roster')
    start=read('../peft_live/receipts/start.json')['projection']
    for site in LAYERS:
        folder=args.out/str(site)
        folder.mkdir()
        entry=start[f'model.layers.{site}.'+cx.MOD]
        raw=bytearray(sys.stdin.buffer.read(2304*3072*2)) if args.pipe else matrix(site)
        require(len(raw)==2304*3072*2,'length')
        base=t.frombuffer(raw,dtype=t.bfloat16).reshape(2304,3072).float()
        original=sha(raw)
        step=base.abs().amax(1,keepdim=True)/16384.
        q=(base/step+.5).floor().short().numpy()
        s=step.numpy()
        del raw,base,step
        require(sha(q)==entry['code_sha'] and sha(s)==entry['scale_sha'],'base identity')
        for i,(row,files,pairs) in source.items():
            require(time.perf_counter()-tic<7000,'compute ceiling')
            prev=read(PRIMARY/str(site)/f'{i:02d}.json')
            z=one(site,i,original,q,s,row,files,pairs[site],prev)
            write(folder/f'{i:02d}.json',z)
            print('site',site,'source',i,'time',round(z['elapsed_s'],3),'checks',sum(z['visits']),flush=True)
    write(args.out/'timing.json',dict(elapsed_s=time.perf_counter()-tic,acquisition_s=lead,
           platform=sys.platform,torch=str(t.__version__),numpy=np.__version__,
           peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--pipe',action='store_true')
    p.add_argument('--public-factors',action='store_true',required=True)
    p.add_argument('--out',type=Path,required=True)
    main(p.parse_args())
