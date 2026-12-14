"""Independently re-evaluate PT01 from bytes, with rational coordinates and a Bellman check."""
from fractions import Fraction as Q
from pathlib import Path
from math import isclose,exp,log,floor
import hashlib,json,struct,sys
import numpy as np

NAMES=['fixed','diagonal','shared','free','phase','twist','lift']
def check(ok,reason):
    if not ok:raise ValueError(reason)
def raw(n,tag):return hashlib.shake_256(('PT01/lists/'+tag).encode()).digest(n)
def order(n,tag):
    x=struct.unpack('<'+'I'*n,raw(n*4,tag))
    return sorted(range(n),key=x.__getitem__)

def unpack(data,mode,b):
    cols=4**b
    count={'free':1344,'shared':128}.get(mode,84)
    n={'lift':2,'phase':1,'diagonal':2,'twist':2}.get(mode,0)
    check(mode in NAMES and len(data)==count*4+48*n,'record size')
    loc=4*count+16*(b-1)*n
    def convert(z):
        return (1 if z>=0 else -1)*floor(abs(z)*4096+Q(1,2))
    lev=sum(4**h for h in range(1,b))
    sco=order(1344,'sharing')
    m=raw(16*cols,'sign/'+str(b))
    values=[]
    for s in range(16):
        pos=order(cols,f'{b}/{s}')
        g,h=(list(Q(x,64) for x in struct.unpack_from('<'+'b'*n,data,loc+s*n))+[0,0])[:2]
        for j in range(cols):
            k=16*lev+cols*s+j
            i=k if mode=='free' else sco[k]%128 if mode=='shared' else lev+pos[j]
            x,y=(Q(t,4096) for t in struct.unpack_from('<hh',data,4*i))
            code=m[cols*s+j]
            if code&1:x,y=y,x
            if code&2:x=-x
            if code&4:y=-y
            if mode=='diagonal':
                x+=g*x/3
                y+=h*y/3
            if mode=='lift':
                x+=g*(2*y)/(1+y*y)
                y+=h*(2*x)/(1+x*x)
            if mode in ('phase','twist'):
                t=g+h*(1-4/(2+x*x+y*y))
                # For C+iD=(x+iy)(1+it), recover (C+iD)/(1-it)
                u,v=x-t*y,y+t*x
                x,y=(u-v*t)/(1+t*t),(v+u*t)/(1+t*t)
            values.append((convert(x),convert(y)))
    z=np.array(values).reshape(16,cols,2)
    check(z.min()>=-32768 and z.max()<=32767,'out-of-range emission')
    return z/4096.

def path_minimum(x,table):
    # For state t, allowed incoming edges are t,t+16,t+32,... .
    bsize,length,_=x.shape
    w=table.shape[1]
    labels=np.arange(w*16).reshape(w,16)
    costs=np.full((bsize,16),np.inf)
    costs[:,0]=0.
    u,v=table.reshape(w,16,2).transpose(2,0,1)
    history=[]
    for a,y in x.transpose(1,0,2).transpose(0,2,1):
        distance=(u-a[:,None,None])**2+(v-y[:,None,None])**2
        paths=distance+costs[:,labels//w]
        best=paths.argmin(1)
        costs=paths.min(1)
        history.append(best)
    t=costs.argmin(1)
    out=[]
    for back in reversed(history):
        k=t+16*back[np.arange(len(t)),t]
        out.append(k%w)
        t=k//w
    check((t==0).all(),'initial state')
    return np.stack(out[::-1],axis=1).astype('u1'),costs.min(1)

def audit(folder):
    import path_dp
    report=json.loads((folder/'comparison.json').read_bytes())
    check(list(report['methods'])==NAMES,'roster')
    results={}
    for mode in NAMES:
        row=report['methods'][mode]
        code=(folder/(mode+'.bin')).read_bytes()
        book=json.loads((folder/(mode+'.json')).read_bytes())
        check(len(code)==row['size'] and hashlib.sha256(code).hexdigest()==row['sha']==book['sha'],'hash')
        check([z['update'] for z in book['history']]==list(range(1,97)) and
              all(q['grad'][0]>0 and min(q['loss'])>0 for q in book['history']),'training')
        rng=np.random.Generator(np.random.PCG64(8085731))
        cells=iter(row['validation']['cells'])
        loss=[]
        for law in ('gaussian','laplace'):
            x=(rng.standard_normal((1024,128,2)) if law=='gaussian' else
               rng.laplace(0,1/(2**.5),(1024,128,2)))
            x/=np.sqrt((x*x).mean((1,2),keepdims=True))
            for bit in (1,2,3):
                cell=next(cells)
                check(cell['source']==hashlib.sha256(x).hexdigest() and
                      (cell['law'],cell['rate'])==(law,bit),'source identities')
                points=unpack(code,mode,bit)
                ids,full=path_dp.solve(x,points,bit)
                check(hashlib.sha256(ids).hexdigest()==cell['sha'],'path checksum')
                rep,cost=path_minimum(x[:12],points)
                check(np.array_equal(ids[:12],rep) and np.array_equal(cost,full[:12]),'Bellman discrepancy')
                decoded=np.empty_like(x)
                state=np.zeros(len(x),dtype='i4')
                for i,col in enumerate(ids.T):
                    decoded[:,i]=points[state,col]
                    state=(state*4**bit+col)&15
                loss.append(float(np.square(decoded-x).mean()))
                check(isclose(loss[-1],cell['mse'],rel_tol=1.e-12) and
                      isclose(loss[-1],float(full.sum()/x.size),rel_tol=1.e-12),'distortion')
        check(next(cells,None) is None,'extra cells')
        score=exp(sum(map(log,loss))/6)
        check(isclose(score,row['validation']['geometric'],rel_tol=1.e-12),'aggregate')
        results[mode]=score
    winner=min(NAMES[-3:],key=results.get)
    before=[x for x in NAMES[:3] if results[x]>results[winner]]
    gate=(len(before)==3 and results[winner]<=1.05*results['free'])
    actual=report['selection']
    check(actual['choice']==winner and actual['passed']==gate and before==actual['better_than']
          and isclose(actual['vs_free'],results[winner]/results['free']),'gate')
    return dict(chosen=winner,passed=gate,arms=7,cells=42,paths=42*1024,alternate=42*12)

if __name__=='__main__':print(json.dumps(audit(Path(sys.argv[1])),indent=2))
