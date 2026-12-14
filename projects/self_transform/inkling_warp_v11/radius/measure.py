"""Fit the published finite programs and compute radius barriers on the same integer targets."""
import argparse,gc,hashlib,json,math,resource,sys,time
from pathlib import Path
import numpy as np
import torch as t
import fit_real as cx
import fit_budget as ft
import budget_map as bm
from complex_map import sha
from fit_real import read,write
from matrix import H,W,matrix
from train_functions import initial,svd
import radial as rad
from radial import need

LAYERS=tuple(range(4,24))
ARMS=('four8','byte4','vector_turn','phase_turn','phase_turn_live')
def expanded_header(site,root,mode,n):
    need(site in LAYERS and 1<=n<=28 and mode in (0,1,4,8),'invalid site/count')
    need(len(bytes.fromhex(root))==32,'root')
    return bm.HEADER.pack(b'BC01',site,mode,n,1,bytes.fromhex(root)[:24])

def grid(site,pipe,entry):
    buf=bytearray(sys.stdin.buffer.read(H*W*2)) if pipe else matrix(site)
    raw=sha(buf)
    need(len(buf)==H*W*2,'raw size')
    x=t.frombuffer(buf,dtype=t.bfloat16).reshape(H,W).float()
    s=x.abs().amax(1,keepdim=True)/16384.
    need(t.isfinite(x).all() and s.min()>0,'unrepresentable')
    q=(x/s+.5).floor().short()
    need(sha(q)==entry['code_sha'] and sha(s)==entry['scale_sha'],'starting grid')
    return q.numpy(),s.numpy(),sha(q,s),raw

def packed(site,root,u,v):
    for name,bits in zip(ARMS[:2],(4,8)):
        tic=time.perf_counter()
        ck=initial(name,u,v,t.tensor([1.,1.]))
        packet=bm.fixed(site,root,ck,bits)
        yield name,packet,dict(terms=32//bits,fit_s=time.perf_counter()-tic)
    tic=time.perf_counter()
    u,v=u.numpy(),v.numpy()
    opts=ft.prepare(u,v)
    prepare=time.perf_counter()-tic
    for method in ('vector','phase'):
        tic=time.perf_counter()
        codes,angles,trace=ft.solve(u,v,opts,method,True)
        data=dict(terms=len(codes),fit_s=time.perf_counter()-tic+prepare,
                  common_s=prepare,turns=angles.tolist(),**trace)
        for live in ([False,True] if method=='phase' else [False]):
            key=method+'_turn'+('_live' if live else '')
            yield key,bm.encode(site,root,codes,angles,live),data

def observe(field,q,s,site,root,packet):
    # Read-only preflight. Hash both observed fields. The scorer needs no second projection.
    a,b,angles,live=bm.decode(packet,site,root)
    if not live and angles.any():b=ft.rotate(b,-angles)
    deployed=hashlib.sha256()
    target=hashlib.sha256()
    scale,_=rad.grid_scale(s)
    error=0
    for start in range(0,H,bm.ROWS):
        sl=slice(start,start+bm.ROWS)
        local=bm.step(q[sl],a[sl]@b,s[sl],angles,live,1).astype(np.int16)
        direct=bm.safe(q[sl]+bm.nint(field[sl]/s[sl])).astype(np.int16)
        deployed.update(local)
        target.update(direct)
        error+=rad.sse(scale[sl],local,direct)
    deployed.update(s)
    return error,deployed.hexdigest(),target.hexdigest()

def one(site,base,j,row,files,ab,pub,prior,fit):
    start=time.perf_counter()
    q,s,root,raw=base
    a,b=ab
    gain=row['alpha']/row['rank']
    real=((b.double()@a.double())*gain).numpy()
    need(np.isfinite(real).all() and np.max(abs(real/s))<65536,'target range')
    direct=bm.safe(q+bm.nint(real/s)).astype(np.int16)
    name=f'model.layers.{site}.'+cx.MOD
    reference=pub['direct']['apply']['state']['codes'][name]
    need(bm.digest(direct).hex()==reference,'direct projection differs from full model')
    distance=next(x for x in pub['distance'] if x['name']==cx.MOD and x['layer']==site)
    ss=float(np.square(real).sum())
    need(math.isclose(distance['published_ss'],ss,rel_tol=1e-9),'published norm')
    z=rad.full(q,direct,s)
    del direct
    bound_time=time.perf_counter()-start
    result=dict(site=site,index=j,repo=row['repo'],commit=row['commit'],factor_sha=sha(a,b),
                raw=raw,source=files,initial=root,target_sha=reference,bounds=z,ss=ss,arms={},
                bound_s=bound_time)
    tic=time.perf_counter()
    u,v,_=svd(a,b,gain)
    result['svd_s']=time.perf_counter()-tic
    for key,packet,extra in packed(site,root,u,v):
        error,expected,mirror=observe(real,q,s,site,root,packet)
        need(mirror==reference,'target recomputation')
        r=bm.pair(q,s,site,root,packet,real,ss)
        need(expected==r['apply']['sha'] and root==r['undo']['sha'],'installation')
        for source,arm in ((prior,key),(fit,{'phase_turn':'geometric'}.get(key,key))):
            if source and arm in source['arms']:
                need(r['apply']['sha']==source['arms'][arm]['apply']['sha'],'earlier deployment changed')
        result['arms'][key]=dict(exact=error,**r,fit=extra)
    need(tuple(result['arms'])==ARMS,'roster')
    result.update(wall_s=time.perf_counter()-start)
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--public-factors',action='store_true',required=True)
    parser.add_argument('--pipe',action='store_true')
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    t.set_num_threads(1)
    t.set_grad_enabled(False)
    t.use_deterministic_algorithms(True)
    need(sys.byteorder=='little','byte order')
    need(bm.alphabet_bytes('phase')==Path('../complex_budget/alphabet.bin').read_bytes(),'constants')
    # The BC01 format has an explicit one-byte layer. Keep all other field tests unchanged.
    bm.header=expanded_header
    cx.PINS.clear()
    cx.PINS.update({i:None for i in LAYERS})  # acquire uses only the keys. grid checks both hashes.
    args.out.mkdir()
    start=time.perf_counter()
    entry=read(cx.SOURCE/'receipts/start.json')['projection']
    public={j:read(cx.SOURCE/'receipts'/f'item-{j:02d}.json') for j in range(1,10)}
    datasets=cx.acquire()
    prep=time.perf_counter()-start
    for site in LAYERS:
        folder=args.out/str(site)
        folder.mkdir()
        base=grid(site,args.pipe,entry[f'model.layers.{site}.'+cx.MOD])
        for j,row,files,store in datasets:
            need(time.perf_counter()-start<7150,'budget')
            prior=read(Path('../complex_budget/measured')/str(site)/f'{j:02d}.json') if site in (11,17,23) else None
            fit=read(Path('../phase_response/measured/fit')/str(site)/f'{j:02d}.json') if site in (5,11,12,15,17,21,23) else None
            item=one(site,base,j,row,files,store[site],public[j],prior,fit)
            write(folder/f'{j:02d}.json',item)
            print('site',site,'adapter',j,'seconds',round(item['wall_s'],3),flush=True)
            del item
            gc.collect()
        del base
    write(args.out/'timing.json',dict(preparation_s=prep,elapsed_s=time.perf_counter()-start,
          peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          platform=sys.platform,torch=str(t.__version__),numpy=np.__version__))

if __name__=='__main__':main()
