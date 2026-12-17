"""Advisory predictions. No label from the second role enters a one-role file."""
import json,sys,struct
import numpy as np
from extract import M,N,CAP,GRAMMAR,normalize,recover
from prepare import canonical,digest,unique

SIZES={'calibrated':16,'terminal':16,'states8':16,'states32':64,'change8':16,'change32':64,'nearest':256,
       'lora1':16,'lora2':16,'lora3':16,'lora4':64}
ROLES=['A','B']
LABELS=np.array([[int(p) for p in k] for k in GRAMMAR[2:]])
UNIQUE_ROLES=['plain','alone']


def kinds(mode):
    assert mode in {'plain','alone','set','retrieve'}
    return [k for k in SIZES if not k.startswith('lora')]+(['lora1','lora2'] if mode=='alone' else ['lora1','lora3','lora4'])


def roles(mode,k):
    return ['AB'] if k.startswith('lora') and mode!='alone' else ROLES


def identity(mode,job,role,k,root):
    assert k in kinds(mode) and role in roles(mode,k)
    return dict(version='projects1',mode=mode,job=job,role=role,kind=k,root=root)


def seal(address,parts):
    arrays={name:np.asarray(arr)for name,arr in parts.items()}
    lengths=[]
    for name,arr in arrays.items():
        assert arr.dtype.str in ('<f2','<f4','|i1')and arr.size<=16*N*M and np.isfinite(arr).all()
        lengths.append([name,arr.dtype.str,list(arr.shape)])
    head=canonical(dict(address=address,parts=lengths))
    raw=struct.pack('<I',len(head))+head+b''.join(v.tobytes()for v in arrays.values())
    out=raw+bytes.fromhex(digest(raw))
    assert len(out)<=1024*SIZES[address['kind']],(address,len(out))
    return out


def unseal(data,address,expected):
    assert digest(data)==expected and bytes.fromhex(digest(data[:-32]))==data[-32:]
    n=struct.unpack('<I',data[:4])[0]
    assert 8<n<=2048 and 4+n<len(data)-32
    entry=json.loads(data[4:4+n],object_pairs_hook=unique)
    assert entry['address']==address
    p=4+n
    output={}
    for key,dt,shape in entry['parts']:
        assert key not in output and dt in ('<f2','<f4','|i1')
        assert 0<len(shape)<=3 and all(type(v)==int and 0<v<=N*M for v in shape)
        count=int(np.prod(shape,dtype='int64'))
        assert count<=16*N*M
        a=np.frombuffer(data,dt,count,p).reshape(shape)
        assert np.isfinite(a).all()
        output[key]=a.astype(np.float64)
        p+=a.nbytes
    assert p==len(data)-32
    return output


def observe(v,h,mode,role):
    # v has n rows and one or two decision positions at each step of the stream
    j=int(role=='B') if mode=='alone' else 0
    x=v[:,j]
    q=normalize(x[:,-1],h[0])
    head=h[1:3] if mode=='alone' else h[3:]
    logits=q@head.T
    capped=CAP*np.tanh(logits.astype('d')/CAP)
    if mode=='alone':
        prior=np.tanh((capped[:,1]-capped[:,0])/3.)
    elif role!='AB':
        take=LABELS[:,int(role=='B')].astype(bool)
        prior=np.tanh((capped[:,take].max(1)-capped[:,~take].max(1))/3.)
    else:
        prior=None
    return x,q,logits,prior


def adam(q,original,labels,r):
    # Low-rank residual evaluated only on the licensed vocabulary rows.
    n,d=q.shape
    c=original.shape[-1]
    assert 1<=r<=c and q.dtype==np.float32
    a=np.random.default_rng(107+r).normal(0,1/np.sqrt(d),(d,r)).astype('f')
    b=np.zeros((r,c),'f')
    state=[(np.zeros_like(t),np.zeros_like(t))for t in [a,b]]
    y=np.eye(c,dtype='f')[labels]
    for i in range(1,33):
        u=q@a
        t=np.tanh((original+u@b)/CAP)
        pred=CAP*t
        p=np.exp(pred-pred.max(1,keepdims=True))
        g=(p/p.sum(1,keepdims=True)-y)*(1-t*t)/n
        da=q.T@(g@b.T)
        db=u.T@g
        for param,grad,(first,second)in zip((a,b),(da,db),state):
            first*=.9
            first+=.1*grad
            second*=.999
            second+=.001*grad*grad
            param-=.003*(first/(1-.9**i))/(np.sqrt(second/(1-.999**i))+1e-8)
    return dict(a=a.astype('<f2'),b=b.astype('<f2'))


def space(x,k):
    if k=='terminal':x=x[:,-1:]
    x=x.astype('d')
    z=x/np.maximum(1.e-12,np.linalg.norm(x,axis=2,keepdims=True))
    if k.startswith('change')or k=='nearest':z[:,1:]=np.diff(z,axis=1)
    return z


def quant(z):
    s=(np.maximum(abs(z).max(-1),1.e-10)/127.).astype('<f4')
    return np.rint(z/s[...,None]).clip(-127,127).astype('i1'),s


def radial(q,v,scale):
    # Per-view mean squared distance of one. Center cancels in differences.
    a=(q*scale[None,:,None]).reshape(len(q),-1)
    b=(v*scale[None,:,None]).reshape(len(v),-1)
    gram=a@b.T
    dist=np.sum(a*a,1)[:,None]+np.sum(b*b,1)-2*gram
    return np.exp(-np.maximum(0.,dist)*.5)


def ridge(x,prior,y,k):
    n=len(prior)
    H=np.c_[np.ones(n),prior]
    K=H@H.T
    parts={}
    if k!='calibrated':
        z=space(x,k)
        if k=='nearest':
            values,step=quant(z)
            z=values.astype('d')*step[...,None]
        diff=z-z.mean(0,keepdims=True)
        scale=1/np.sqrt(np.maximum(.0001,(diff**2).sum(2).mean(0))*z.shape[1])
        if k=='nearest':
            scale=scale.astype('<f4')
            K+=radial(z,z,scale)
            parts.update(values=values,step=step,scale=scale)
        else:
            centered=(diff*scale[None,:,None]).reshape(n,-1)
            K+=centered@centered.T
    alpha=np.linalg.solve(K+.75*np.eye(n),2*y-1-prior)
    a,b=H.T@alpha
    if k=='nearest':
        parts['alpha']=alpha.astype('<f4')
    elif k!='calibrated':
        w=(alpha@centered).reshape(z.shape[1:])*scale[:,None]
        if k.endswith('8'):
            values,step=quant(w)
            parts.update(values=values,step=step)
            w=values.astype('d')*step[:,None]
        else:
            w=w.astype('<f4')
            parts['w']=w
        a-=np.sum(w*z.mean(0))
    parts['ab']=np.array([a,1+b],dtype='<f4')
    return parts


def fit(a,obs,rows,h):
    k,role,mode=a['kind'],a['role'],a['mode']
    assert len(obs)==len(rows) and 0<len(rows)<=16
    x,q,l,p=observe(obs,h,mode,role)
    y=np.array([GRAMMAR[2:].index(r['after']) if role=='AB' else int(r['after'][int(role=='B')]) for r in rows])
    params=adam(q,l,y,int(k[-1])) if k.startswith('lora') else ridge(x,p,y,k)
    return seal(a,params)


def advise(a,data,pin,obs,h):
    assert len(obs)==1
    k,role,mode=a['kind'],a['role'],a['mode']
    params=unseal(data,a,pin)
    x,q,l,p=observe(obs,h,mode,role)
    if k.startswith('lora'):
        score=CAP*np.tanh((l.astype('d')+(q.astype('d')@params['a'])@params['b'])/CAP)
        answer=(GRAMMAR[2:] if role=='AB' else GRAMMAR[:2])[int(score.argmax())]
    else:
        first,second=params['ab']
        value=first+second*p[0]
        if k!='calibrated':
            z=space(x,k)
            if k=='nearest':
                train=params['values']*params['step'][...,None]
                value+=(radial(z,train,params['scale'])@params['alpha'])[0]
            else:
                w=params['w']if 'w'in params else params['values']*params['step'][:,None]
                value+=np.sum(w*z[0])
        score=np.array([value])
        answer=str(int(value>=0))
    assert np.isfinite(score).all()
    return answer,digest(np.asarray(score,dtype='<f8').tobytes())
