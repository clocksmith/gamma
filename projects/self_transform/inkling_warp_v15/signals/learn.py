"""Independently fit four small, optional corrections to the reviewer's log odds."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import time
import numpy as np

from prepare_worker import positions, read, PANEL, REF
from verify_run import check, MODEL
from adjudicate import CHECKS
from fit import split

DIM=2304
NAMES=('keep','odds','terminal','concat','difference','early','early_terminal')
REG=(0.1,1.,10.,100.)
STAMP=sha256((REF.parent/'verified/receipts/task/review.json').read_bytes()).digest()
MAGIC=b'SGR1'
TRAINING=sha256((REF/'examples.json').read_bytes()).digest()
HEADER='<4s4B2f32s32s32s'
WIDTH=(0,0,1,6,6,6,1)


def margins(rows):
    return np.array([[f['scores'][1]-f['scores'][0] for f in row['fields']] for row in rows])


def normalized(data):
    a=np.frombuffer(data,'<f4').reshape(-1,4,6,DIM).astype('float64')
    norm=np.linalg.norm(a,axis=-1,keepdims=True)
    assert np.isfinite(norm).all() and norm.min()>0
    return a/norm


def features(a,m,j,name):
    early=name.startswith('early')
    v=a[:,0 if early else j]
    p=m[:,j] if not early or not j else np.zeros(len(v))
    if name in ('terminal','early_terminal'):x=v[:,5:]
    elif name in ('difference','early'):x=np.concatenate([v[:,:1],np.diff(v,axis=1)],axis=1)
    elif name=='concat':x=v
    else:x=v[:,:0]
    assert x.shape==(len(p),WIDTH[NAMES.index(name)],DIM)
    return p,x.reshape(len(p),x.shape[1]*DIM)


def serialize(j,name,rate,bias,slope,w):
    width=WIDTH[NAMES.index(name)]
    assert w.size==DIM*width and np.isfinite(w).all()
    matrix=w.reshape(width,DIM)
    scales=(np.max(abs(matrix),axis=1)/127).astype('<f4')
    scales[scales==0]=1
    quant=np.rint(matrix/scales[:,None]).clip(-127,127).astype('i1')
    data=struct.pack(HEADER,MAGIC,j,NAMES.index(name),width,rate,bias,slope,
        bytes.fromhex(MODEL),STAMP,TRAINING)+scales.tobytes()+quant.tobytes()
    assert len(data)+32<=16384
    return data+sha256(data).digest()


def unpack(packet,j,name):
    b=packet[:-32]
    assert len(packet)<=16384 and sha256(b).digest()==packet[-32:]
    n=struct.calcsize(HEADER)
    mark,field,method,width,rate,bias,slope,model,role,train=struct.unpack(HEADER,b[:n])
    assert mark==MAGIC and j==field and NAMES[method]==name
    assert model==bytes.fromhex(MODEL) and role==STAMP and train==TRAINING
    assert width==WIDTH[method] and rate<len(REG) and len(b)==n+(4+DIM)*width
    scales=np.frombuffer(b,'<f4',width,n).astype(float)
    q=np.frombuffer(b,'i1',offset=n+4*width).reshape(width,DIM)
    assert np.isfinite([bias,slope,*scales]).all() and all(scales>0)
    return bias,slope,(scales[:,None]*q).reshape(-1)


def predict(packet,j,name,p,x):
    bias,slope,w=unpack(packet,j,name)
    return bias+slope*p+x@w


def coefficients(p,x,y,j,name,regs):
    """Penalized Bernoulli likelihood with the original score gap as fixed offset.
    The Gram formulation solves at most 112 equations per field. No feature matrix inverse.
    """
    if name=='keep':
        yield serialize(j,name,0,0.,1.,np.empty(0))
        return
    mean=x.mean(axis=0)
    z=x-mean
    norm=np.sqrt((z*z).sum()/len(p)) if x.shape[1] else 1.
    assert norm>0
    g=(z@z.T)/(norm*norm)+1.+np.outer(p,p)/16.
    ident=np.eye(len(p))
    for k in regs:
        reg=REG[k]
        alpha=np.zeros(len(y))
        def loss(u):
            f=g@u
            return np.logaddexp(0.,(1.-2.*y)*(p+f)).sum()+.5*reg*(u@f)
        for _ in range(35):
            f=g@alpha
            prob=1./(1.+np.exp(-np.clip(p+f,-48,48)))
            d=prob*(1-prob)
            candidate=np.linalg.solve(reg*ident+d[:,None]*g,d*f+y-prob)
            step=candidate-alpha
            if np.max(abs(g@step))<1e-8:break
            old=loss(alpha)
            for _ in range(24):
                if loss(alpha+step)<=old+1e-11:break
                step*=.5
            else:raise ArithmeticError('line search')
            alpha+=step
        else:raise ArithmeticError('convergence')
        w=(alpha@z)/(norm*norm)
        slope=1+(alpha@p)/16.
        yield serialize(j,name,k,alpha.sum()-mean@w,slope,w)


def objective(y,r,j):
    miss=((r>0)!=y)
    severe=miss & (y==(1 if j==2 else 0)) if j in (0,2) else miss&False
    return [int(miss.sum()),int(severe.sum()),round(float(np.logaddexp(0.,(1-2*y)*r).sum()),8)]


def compile_files(base,rows,raw,examples):
    y=np.array([[int(s) for s in e['labels']] for e in examples])
    fold=split([e['group'] for e in examples])
    assert len(examples)==len(rows)==112 and len(set(fold))==8
    a=normalized(raw)
    gaps=margins(rows)
    report={}
    for j,label in enumerate(CHECKS):
        candidates={}
        for name in NAMES:
            p,x=features(a,gaps,j,name)
            regs=[0] if name=='keep' else range(len(REG))
            oof=np.zeros((len(regs),len(p)))
            for part in range(8):
                test=fold==part
                models=coefficients(p[~test],x[~test],y[~test,j],j,name,regs)
                for k,packet in enumerate(models):
                    oof[k,test]=predict(packet,j,name,p[test],x[test])
            order=[objective(y[:,j],pred,j) for pred in oof]
            selected=min(regs,key=lambda k:(order[k],-k))
            final,=coefficients(p,x,y[:,j],j,name,[selected])
            f=base/name/(label+'.sgr')
            f.parent.mkdir(exist_ok=True)
            with f.open('xb') as out:out.write(final)
            candidates[name]=dict(rate=selected,loss=order[selected],bytes=len(final),
                sha256=sha256(final).hexdigest(),predictions=[int(v) for v in oof[selected]>0])
        def choose(names):
            return min(names,key=lambda k:(candidates[k]['loss'],candidates[k]['bytes'],NAMES.index(k)))
        report[label]=dict(candidates=candidates,adaptive=choose(NAMES[:5]),ordinary=choose(NAMES[:3]),
                           first=choose(NAMES[5:]))
    return report


def support():
    shown=read('inputs.json',PANEL)
    rows=json.loads((REF/'examples.json').read_bytes())
    idx=positions(shown)
    for i in idx:assert rows[i]['group']==shown['demos'][i]['group']
    return [rows[i] for i in idx]


def compile_run(folder,files):
    start=time.perf_counter()
    rows,raw,cost=check(folder,'support')
    examples=support()
    files.mkdir(exist_ok=False)
    report=compile_files(files,rows,raw,examples)
    data=json.dumps(report,sort_keys=True,indent=2)+'\n'
    (files/'selection.json').write_text(data)
    print(json.dumps(dict(acquisition=cost,host_s=time.perf_counter()-start,
        sha256=sha256(data.encode()).hexdigest()),indent=2,sort_keys=True))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    compile_run(Path(sys.argv[1]),Path(sys.argv[2]))
