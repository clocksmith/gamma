"""Run from ../phase_response. Emit exact aggregate statistics, never a weight or an activation."""
from pathlib import Path
import argparse,gc,hashlib,math,sys,time,resource
import numpy as np
import torch as t
import run_response as study
from summary_exact import Summary,require
from score_response import read,score,NEW
from fit_real import write
from propose import analyze

def committed(packet,expected,site,grid):
    q,s,initial=grid
    require(study.sha(packet)==expected['packet_sha'],'packet bytes')
    name,a,b=study.rm.decode(packet,site,initial)
    require(name==expected['apply']['mode'],'mode')
    h=hashlib.sha256()
    for j in range(0,len(q),64):
        sl=slice(j,j+64)
        d=study.bm.nint((a[sl]@b)/s[sl])
        merged=study.bm.safe(q[sl]+d).astype(np.int16)
        h.update(merged)
        yield d
    h.update(s)
    require(h.hexdigest()==expected['apply']['sha'],'physical update digest')

def check_total(n,bit,target):
    require(math.isclose(n/(1<<bit),target,rel_tol=1.e-9,abs_tol=0.),'target mismatch')

def refit(site,j,ab,params,grid,cache,names):
    a,b=ab
    start=time.perf_counter()
    ref=read(f'measured/transfer/{site}/{j:02d}.json')
    require(study.sha(a,b)==ref['factor_sha'] and grid[2]==ref['initial'],'configuration')
    x=study.activation(cache,j,'fit',site)
    require(study.sha(x)==read(f'measured/fit/{site}/{j:02d}.json')['input_sha'],'calibration')
    gain=params['alpha']/params['rank']
    u,v,_=study.svd(a,b,gain)
    bank,_=study.compile_all(site,grid[2],u,v,x)
    for name,p in bank.items():require(study.sha(p)==ref['arms'][name]['packet_sha'],'refit')
    refit_s=time.perf_counter()-start
    x=study.activation(cache,j,'transfer',site)
    require(study.sha(x)==ref['input_sha'],'measurement')
    exact=Summary(a.numpy(),b.numpy(),gain,x,grid[1])
    z=exact.report()
    for n,bit,tgt in zip(z['norms'],z['bits'],[ref['ss'],sum(ref['energy'])],strict=True):
        check_total(n,bit,tgt)
    out={}
    for name in names:
        arm=ref['arms'][name]
        e=exact.measure(committed(bank[name],arm,site,grid))
        for n,bit,tgt in zip(e,z['bits'],[arm['apply']['sse'],sum(arm['apply']['errors'])],strict=True):
            check_total(n,bit,tgt)
        out[name]=dict(exact=e,edited=arm['apply']['sha'],packet=arm['packet_sha'])
    return dict(**z,index=j,site=site,methods=out,refit_s=refit_s,full_s=time.perf_counter()-start,
                input_sha=ref['input_sha'],factor_sha=ref['factor_sha'],model_sha=ref['source']['model']['sha256'])

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--pipe',action='store_true')
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--public-factors',action='store_true',required=True)
    args=p.parse_args()
    st=time.perf_counter()
    t.set_num_threads(1)
    t.set_grad_enabled(False)
    t.use_deterministic_algorithms(True)
    require(sys.byteorder=='little','endian')
    prior=score(Path('measured'))
    require(prior==read('verdict.json'),'primary score first')
    winner=prior['selection']['winner']
    controls={r['index']:r['control'] for r in prior['primary']['releases']}
    args.out.mkdir()
    grids={site:study.grid(site,args.pipe) for site in study.SITES}
    loaded=time.perf_counter()
    sources=study.cx.acquire()
    fetched=time.perf_counter()
    proofs={}
    for j,row,files,ab in sources:
        names=[winner,controls[j]]
        stats=[]
        for site in NEW:
            require(time.perf_counter()-st<7100,'time budget')
            z=refit(site,j,ab[site],row,grids[site],args.cache,names)
            require(files['model']['sha256']==z['model_sha'],'different release')
            stats.append(z)
            write(args.out/f'{j:02d}-{site}.json',z)
            print('raw verification',j,site,round(z['full_s'],3),flush=True)
        mark=time.perf_counter()
        proofs[j]={name:analyze(stats,name) for name in names}
        write(args.out/f'{j:02d}-bounds.json',dict(winner=winner,control=names[1],
              result=proofs[j],proof_s=time.perf_counter()-mark))
        print('bounds',j,[(v['real']['lower'],v['real']['upper']) for v in proofs[j].values()],flush=True)
        gc.collect()
    write(args.out/'timing.json',dict(elapsed_s=time.perf_counter()-st,source_s=fetched-loaded,
          setup_s=loaded-st,platform=sys.platform,peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))

if __name__=='__main__':main()
