"""One published BF16 LoRA, every matrix resident. No output or adapter weights on disk."""
import argparse,gc,hashlib,json,math,resource,sys,time
from pathlib import Path
import numpy as np
import torch
from public_data import roster,read_public,sites as inventory
from axes import scale,centers,capacity,decoded,require
from runtime import write,stamp,audit_site
from project import keys,label,provisioned
import native as core

def read(path):return json.loads(Path(path).read_bytes())
def save(path,data):
    with path.open('x') as f:
        json.dump(data,f,sort_keys=True,indent=2,allow_nan=False)
        f.write('\n')
def rss():
    value=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    b=value if sys.platform=='darwin' else value*1024
    require(b<4*1024**3,'RSS')
    return b

def acquire():
    pin,row=roster(Path('../peft_check'))[5]
    shapes=inventory(row)
    require(row['rank']==row['alpha']==32 and row['dtype']==['BF16'] and
            list(keys())==list(shapes) and len(shapes)==120,'inventory')
    catalog={label(k):dict(dtype='BF16',shape=list(v)) for k,v in shapes.items()}
    raw,info=read_public(pin,row,catalog)
    out=[]
    for k in keys():
        ab=tuple(t.bfloat16().view(torch.uint16).numpy().copy() for t in raw[k])
        for v,q in zip(ab,raw[k],strict=True):
            require(np.array_equal((v.astype('u4')<<16),q.numpy().view('u4')),'BF16 reconstruction')
        out.append(ab)
    require(sum(v.nbytes for f in out for v in f)==row['payload_bytes'],'factor size')
    return out,shapes,dict(repo=row['repo'],revision=row['commit'],file=info['model']['sha256'],
                            factor_bytes=row['payload_bytes'],file_bytes=info['model']['bytes'])

def fetch(pipe):
    tic=time.perf_counter()
    arrays,shapes,release=acquire()
    lookup=read('../peft_live/receipts/start.json')['projection']
    loadtime=time.perf_counter()-tic
    print('published rank-32 factors checked',loadtime,flush=True)
    sites=[]
    meta=[]
    gen=None if pipe else provisioned()
    for entry,ab in zip(keys(),arrays,strict=True):
        desc=label(entry)
        shape=shapes[entry]
        n=math.prod(shape)*2
        chunk=sys.stdin.buffer.read(n) if pipe else next(gen)
        require(len(chunk)==n,'source bytes')
        x=(np.frombuffer(chunk,'<u2').astype('<u4')<<16).view('f4').reshape(shape)
        s=np.amax(np.abs(x),axis=1,keepdims=True)
        s=np.where(s==0,1.,s)/16384.
        code=np.floor(x/s+.5).astype('<i2')
        require(lookup[desc]==dict(shape=list(shape),code_sha=core.sha(code),scale_sha=core.sha(s)),'grid')
        w=x.astype('<f2').view('<u2')
        require(np.isfinite(w.view('f2')).all(),'FP16 projection')
        sites.append((w,ab))
        meta.append(dict(key=desc,raw=core.sha(chunk)))
        del x,chunk,s,code
        if len(sites)%10==0:print('resident',len(sites),'rss',rss(),flush=True)
    if pipe:require(not sys.stdin.buffer.read(1),'extra bytes')
    release.update(projections=sum(w.nbytes for w,_ in sites),fetch_factors_s=loadtime,fetch_s=time.perf_counter()-tic)
    return sites,meta,release

def size(m):
    return math.prod(k**v for k,v in m['hist'])

def product_equivalence(sites,k):
    # Compare the actual two stored arrays with a canonical order reconstruction,
    # evaluating every product in ordinary rank order. No second weight array.
    from runtime import copies,read_code,set_code
    tic=time.perf_counter()
    nbad=0
    largest=0.
    for w,f in sites:
        ab=decoded(f)
        clean=copies(f)
        set_code(clean,k,read_code(f,k),True)
        canonical=decoded(clean)
        del clean
        for sl in core.tiles(len(w)):
            a=core.change(ab,sl)
            b=core.change(canonical,sl)
            nbad+=int(np.count_nonzero(a!=b))
            largest=max(largest,float(np.max(np.abs(a-b))))
        del ab,canonical
    return dict(elapsed_s=time.perf_counter()-tic,disagree=nbad,max_difference=largest)

def execute(sites,ledger,kind):
    cap=math.prod(capacity(kind,x['rank']) for x in ledger)
    necessary=math.prod(size(x) for x in ledger)
    if kind!='external' and necessary>cap:return dict(rejected='whole-class capacity')
    prep=time.perf_counter()
    if kind=='dyadic':
        try:shift=[centers(f) for _,f in sites]
        except ValueError as exc:return dict(rejected=str(exc))
        for (w,f),m in zip(sites,shift,strict=True):scale(f,m)
        del shift,m
        require(all(not centers(f).any() for w,f in sites),'uncentered')
    initial=stamp(sites)
    require(all(old==q['initial'] and (kind=='dyadic' or prog==q['canonical'])
           for (old,prog),q in zip(initial,ledger,strict=True)),'entry state')
    prepare=time.perf_counter()-prep
    active,side,forward=write(sites,initial,[x['ordinary'] for x in ledger],kind)
    if kind=='external':require(len(side)==((necessary-1).bit_length()+7)//8,'joint index')
    else:require(side is None,'side stream')
    verify=product_equivalence(sites,kind)
    restored,empty,reverse=write(sites,active,[x[0] for x in initial],kind,True,side,[x[1] for x in initial])
    require(restored==initial and empty is None,'restoration')
    return dict(initial=initial,active=active,restored=restored,install=forward,undo=reverse,
                 ordinary_product=verify,preparation_s=prepare)

def run(cfg):
    require(sys.byteorder=='little','endianness')
    torch.set_num_threads(1)
    torch.set_grad_enabled(False)
    begin=time.perf_counter()
    cfg.out.mkdir()
    state,ledger,source=fetch(cfg.pipe)
    tic=time.perf_counter()
    for i,((w,f),d) in enumerate(zip(state,ledger,strict=True)):
        d.update(audit_site(w,f))
        if (i+1)%10==0:print('audit',i+1,'rss',rss(),flush=True)
    source.update(audit_s=time.perf_counter()-tic)
    save(cfg.out/'projections.json',ledger)
    save(cfg.out/'source.json',source)
    require(all(x['ordinary']==x['compiled'] for x in ledger),'rank ordering changed ordinary merge')
    for k in ['external','perm','turn','dyadic']:
        require(time.perf_counter()-begin<6600,'time limit')
        data=execute(state,ledger,k)
        save(cfg.out/(k+'.json'),data)
        print(k,data.get('rejected','checked'),'RSS',rss(),round(time.perf_counter()-begin,2),flush=True)
        gc.collect()
    elapsed=time.perf_counter()-begin
    save(cfg.out/'environment.json',dict(wall_s=elapsed,rss=rss(),torch=str(torch.__version__),
             numpy=np.__version__,platform=sys.platform,byteorder=sys.byteorder))
    require(elapsed<=7200,'elapsed')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--public-factors',action='store_true',required=True)
    p.add_argument('--pipe',action='store_true')
    p.add_argument('--out',type=Path,required=True)
    run(p.parse_args())
