"""Run on real LoRA updates only. Never import code from the model provider."""
import argparse,gc,gzip,json,resource,sys,time
from pathlib import Path
import numpy as np
import torch
import native as n
from choices import need
from run_native import items as archived,freeze,HALF
from fit_real import read,write,PINS
from stream import SHAPES,stream
from public_data import roster,sites,read_public
from observations import installed,observation,ARMS

def load():
    data={'o':[],'q':[]}
    for j,(pin,row) in enumerate(roster(Path('../peft_check'))[:9],1):
        catalog={f'model.layers.{i}.'+name:{'shape':list(shape),'dtype':'BF16'}
                 for (i,name),shape in sites(row).items()}
        raw,meta=read_public(pin,row,catalog)
        for kind in data:
            if kind=='q' and j==1:continue
            tag=f'self_attn.{kind}_proj.linear.weight'
            factors={s:tuple(x.clone() for x in raw[s,tag]) for s in PINS}
            data[kind].append((j,row,meta,factors))
        del raw
        print('source',j,meta['model']['bytes'],flush=True)
    return data

def items(kind,s,data):
    if kind=='o':
        yield from archived(s,data)
        return
    for i,config,files,store in data:
        a,b=store[s]
        ratio=config['alpha']/config['rank']
        need(ratio in (1,2),'source gain')
        tag=f'public-{i:02d}'
        ref=read(Path('../native_phase/measured')/f'{s}-{tag}.json')
        need(ref['revision']==config['commit'] and ref['repo']==config['repo'],'source revision')
        yield dict(tag=tag,repo=config['repo'],revision=config['commit'],cohort='query',
                   file=files['model']['sha256'],rank=config['rank'],bytes=a.nbytes+b.nbytes),freeze(
                   (b.float()*ratio).numpy(),a.float().numpy())

def source(kind,s,pipe):
    raw=sys.stdin.buffer.read(14155776) if pipe else stream(kind,s)
    src=n.sha(raw)
    if kind=='o':need(src==PINS[s],'source')
    x=(np.frombuffer(raw,'<u2').astype('u4')<<16).view('f4').reshape(SHAPES[kind])
    scales=np.amax(np.abs(x),axis=1,keepdims=True)
    scales=np.where(scales==0,1.,scales)/16384.
    q=np.floor(x/scales+.5).astype('i2')
    info=read('../peft_live/receipts/start.json')['projection'][f'model.layers.{s}.self_attn.{kind}_proj.linear.weight']
    need(info==dict(code_sha=n.sha(q),scale_sha=n.sha(scales),shape=list(x.shape)),'Q16 pin')
    w=x.astype('f2').view('u2')
    if kind=='o':need(n.sha(w)==HALF[s],'native base')
    return w,src

def one(w,kind,s,tag,factors):
    start=n.sha(w)
    f=n.sha(*factors)
    tic=time.perf_counter()
    out=observation(w,factors)
    need(n.sha(w)==start,'audit')
    if kind=='o':
        z=read(Path('../native_phase/measured')/(str(s)+'-'+tag['tag']+'.json'))
        need(z['source']==f and z['initial']==start,'original data')
        for k in ARMS[:5]:need(z['arms'][k]['sha']==out['arms'][k]['sha'],'original control')
    for k,v in out['arms'].items():
        if 'rejected' in v:continue
        stream,v['install']=n.move(w,factors,f,k,start,v['sha'])
        empty,v['undo']=n.move(w,factors,f,k,v['sha'],start,True,stream)
        need(n.sha(w)==start and empty is None,'failed inverse')
        del stream
    out.update(tag,source=f,initial=start,site=s,kind=kind,elapsed_s=time.perf_counter()-tic)
    return out

def main(a):
    torch.set_num_threads(1)
    torch.set_grad_enabled(False)
    need(sys.byteorder=='little','byte order')
    tic=time.perf_counter()
    a.out.mkdir()
    data=load()
    fetch=time.perf_counter()-tic
    with installed():
        for kind in ['o','q']:
            for s in (17,23):
                w,src=source(kind,s,a.pipe)
                for tag,f in items(kind,s,data[kind]):
                    need(time.perf_counter()-tic<7050,'time')
                    detail=one(w,kind,s,tag,f)
                    name=kind+str(s)+'-'+tag['tag']
                    p=a.out/name
                    rows=detail.pop('certificates')
                    raw=b''.join((json.dumps(o,separators=(',',':'),sort_keys=True)+'\n').encode('ascii') for o in rows)
                    with p.with_suffix('.jsonl.gz').open('xb') as fp:fp.write(gzip.compress(raw,mtime=0))
                    detail.update(proof_sha=n.sha(raw),raw=src,ambiguous=len(rows),shape=list(w.shape))
                    write(p.with_suffix('.json'),detail)
                    print(name,round(detail['elapsed_s'],3),len(rows),
                          [k for k,v in detail['arms'].items() if 'rejected' in v],flush=True)
                    del detail,rows,raw
                    gc.collect()
                del w
    write(a.out/'environment.json',dict(acquisition_s=fetch,wall_s=time.perf_counter()-tic,
          rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          numpy=np.__version__,torch=str(torch.__version__),platform=sys.platform))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--public-factors',action='store_true',required=True)
    p.add_argument('--pipe',action='store_true')
    p.add_argument('--out',type=Path,required=True)
    main(p.parse_args())
