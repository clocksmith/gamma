"""Fit seven shared functions by backpropagation on fresh, unlabeled synthetic coefficients."""
import hashlib,json,math,resource,sys,time
from pathlib import Path
import numpy as np
import torch as t
from pt_code import MODES,CANDIDATES,RATES,SIZE,UNIT,layout,load_table
from path_dp import require,solve,edges,restore

UPDATES=96
BATCH=160
LENGTH=32
TEST_ROWS=1024
TEST_COLUMNS=128
def samples(rng,rows,length,kind):
    require(kind in ('gaussian','laplace','mixed'),'law')
    x=np.empty((rows,length,2),dtype='f8')
    n={'gaussian':rows,'laplace':0,'mixed':rows//2}[kind]
    x[:n]=rng.standard_normal((n,length,2))
    x[n:]=rng.laplace(0.,1/math.sqrt(2),(rows-n,length,2))
    return x/np.sqrt(np.square(x).mean((1,2),keepdims=True))

def seed_centers(n):
    # Quantile radii with an irrational angle increment. Neither has task data.
    j=t.arange(n,dtype=t.double)+.5
    r=t.sqrt(-2*t.log(1-j/n))*.94
    theta=j*math.pi*(3-math.sqrt(5))
    return t.stack([r*t.cos(theta),r*t.sin(theta)],dim=1)
def initial(mode):
    if mode=='shared':base=seed_centers(128)
    elif mode=='free':base=t.cat([seed_centers(16*4**b) for b in RATES])
    else:base=t.cat([seed_centers(4**b) for b in RATES])
    return base.requires_grad_(),t.zeros((3,16,2),dtype=t.double,requires_grad=True)

def pack(mode,centers,params):
    z=centers.detach().numpy()
    p=params.detach().numpy()
    require(np.isfinite(z).all() and abs(z).max()<=3.99 and
            np.isfinite(p).all() and abs(p).max()<=1.98,'parameters')
    raw=np.rint(z*UNIT).astype('<i2').tobytes()
    if mode in ('diagonal','phase','twist','lift'):
        raw+=np.rint((p if mode!='phase' else p[...,0])*64).astype('i1').tobytes()
    require(len(raw)==SIZE[mode],'wrong size')
    return raw

def surrogate(mode,rate,centers,params):
    idx,flip,sx,sy=layout(mode,rate)
    x,y=centers[t.from_numpy(idx)].unbind(-1)
    f=t.from_numpy(flip)
    x,y=t.where(f,y,x)*t.from_numpy(sx),t.where(f,x,y)*t.from_numpy(sy)
    a,b=params[rate-1,:,None].unbind(-1)
    if mode=='diagonal':x,y=x*(1+a/3),y*(1+b/3)
    elif mode in ('phase','twist'):
        r=x*x+y*y
        p=a if mode=='phase' else a+b*(r-2.)/(r+2.)
        c=(1-p*p)/(1+p*p)
        s=2*p/(1+p*p)
        x,y=c*x-s*y,s*x+c*y
    elif mode=='lift':
        x=x+a*2*y/(1+y*y)
        y=y+b*2*x/(1+x*x)
    else:require(mode in ('shared','free','fixed'),'unknown model')
    return t.stack([x,y],-1)

def ste(x,unit):
    return x+(t.round(x*unit)/unit-x).detach()

def fit(mode):
    start=time.perf_counter()
    rng=np.random.Generator(np.random.PCG64(121474))
    c,p=initial(mode)
    opt=t.optim.Adam([dict(params=[c],lr=.035),dict(params=[p],lr=.03)],foreach=False)
    history=[]
    for step in range(UPDATES):
        obs=samples(rng,BATCH,LENGTH,'mixed')
        source=t.from_numpy(obs)
        tables=load_table(pack(mode,c,p),mode)
        factor=.5*(1+math.cos(math.pi*step/UPDATES))
        for lr,g in zip((.035,.03),opt.param_groups,strict=True):g['lr']=lr*factor
        opt.zero_grad(set_to_none=True)
        aggregate=[]
        for rate in RATES:
            tab=tables[rate]
            sy,costs=solve(obs,tab,rate)
            idx=edges(sy,rate)
            approx=surrogate(mode,rate,ste(c,UNIT),ste(p,64))
            realized=t.from_numpy(tab)
            require((approx.detach()-realized).abs().max().item()<=.50001/UNIT,'bad surrogate rounding')
            words=realized+(approx-approx.detach())
            z=words.reshape(-1,2)[t.from_numpy(idx)]
            loss=(z-source).square().mean()
            require(math.isclose(loss.item(),float(costs.sum()/obs.size),rel_tol=1.e-11),'path error')
            aggregate.append(loss)
        # Equalize proportional improvements across different bit rates.
        value=t.stack(aggregate).log().mean()
        value.backward()
        require(c.grad is not None and t.isfinite(c.grad).all(),'gradient')
        history.append(dict(update=step+1,loss=[f.item() for f in aggregate],grad=[x.grad.norm().item()
                        if x.grad is not None else 0. for x in (c,p)]))
        opt.step()
        with t.no_grad():
            c.clamp_(-3.98,3.98)
            p.clamp_(-1.97,1.97)
    return pack(mode,c,p),dict(history=history,training_s=time.perf_counter()-start)

def evaluate(mode,code):
    start=time.perf_counter()
    tables=load_table(code,mode)
    elapsed=time.perf_counter()-start
    rng=np.random.Generator(np.random.PCG64(8085731))
    cells=[]
    for dist in ('gaussian','laplace'):
        obs=samples(rng,TEST_ROWS,TEST_COLUMNS,dist)
        for rate in RATES:
            t0=time.perf_counter()
            labels,score=solve(obs,tables[rate],rate)
            t1=time.perf_counter()
            y=restore(labels,rate,tables[rate])
            t2=time.perf_counter()
            require(np.allclose(np.square(obs-y).sum((1,2)),score,rtol=1.e-11,atol=0.),'replay score')
            cells.append(dict(law=dist,rate=rate,mse=float(np.square(obs-y).mean()),
                  search_s=t1-t0,decode_s=t2-t1,sha=hashlib.sha256(labels).hexdigest(),
                  source=hashlib.sha256(obs).hexdigest()))
    return dict(cells=cells,expansion_s=elapsed,expanded_fp64=sum(x.nbytes for x in tables.values()),
                geometric=float(math.exp(sum(math.log(t['mse']) for t in cells)/len(cells))))

def summarize(data):
    score={k:data[k]['validation']['geometric'] for k in MODES}
    winner=min(CANDIDATES,key=score.get)
    ahead=[k for k in ('fixed','diagonal','shared') if score[k]>score[winner]]
    return dict(choice=winner,better_than=ahead,vs_free=score[winner]/score['free'],
                passed=len(ahead)==3 and score[winner]<=1.05*score['free'])

def main(folder):
    start=time.perf_counter()
    t.set_num_threads(1)
    t.use_deterministic_algorithms(True)
    folder.mkdir()
    records={}
    for mode in MODES:
        program,info=fit(mode)
        require(time.perf_counter()-start<3600,'time cap')
        (folder/(mode+'.bin')).write_bytes(program)
        records[mode]=dict(size=len(program),sha=hashlib.sha256(program).hexdigest(),**info)
        (folder/(mode+'.json')).write_text(json.dumps(records[mode],indent=2)+'\n')
        print(mode,len(program),round(info['training_s'],3),flush=True)
    # No test sequences are read before all seven endpoints have been written.
    for mode in MODES:
        records[mode]['validation']=evaluate(mode,(folder/(mode+'.bin')).read_bytes())
        del records[mode]['history']
        print('check',mode,records[mode]['validation']['geometric'],flush=True)
    z=dict(methods=records,selection=summarize(records),elapsed_s=time.perf_counter()-start,
           rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,platform=sys.platform,
           numpy=np.__version__,torch=str(t.__version__))
    (folder/'comparison.json').write_text(json.dumps(z,indent=2)+'\n')
    print(z['selection'])

if __name__=='__main__':main(Path(sys.argv[1]))
