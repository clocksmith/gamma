"""Look for exact separating hyperplanes on the original validation prefix states."""
from hashlib import sha256
from itertools import combinations
import json
import operator
from pathlib import Path
import sys

import numpy as np

from recount import HERE, RAW, require

TAGS='ADJ ADP ADV AUX CCONJ DET INTJ NOUN NUM PART PRON PROPN PUNCT SCONJ SYM VERB X'.split()
PAIRS=np.asarray(list(combinations(range(16),2)))
TRIPLES=np.asarray(list(combinations(range(16),3)))
M=1<<30


def digest(f):
    h=sha256()
    with f.open('rb') as handle:
        for block in iter(lambda:handle.read(1<<20),b''):
            h.update(block)
    return h.hexdigest()


def integers(x):
    """Exact common binary denominator for a bank of binary32 values."""
    require(np.isfinite(x).all() and x.dtype==np.float32,'source format')
    vals=np.abs(x[x!=0])
    shift=max(0,24-int(np.frexp(vals.min())[1])) if len(vals) else 0
    u=np.ldexp(x.astype('d'),shift)
    require((np.floor(u)==u).all(),'integer conversion')
    if np.max(np.abs(u))<2.**62:
        return u.astype('int64').tolist(),shift
    return np.frompyfunc(int,1,1)(u).tolist(),shift


def head():
    p=(RAW/'tag01_forward.tag').read_bytes()
    require(len(p)==9968 and p[:8]==b'POS1\0\2\0\1' and sha256(p[:-32]).digest()==p[-32:],'head')
    scales,b=np.frombuffer(p,'<f4',count=34,offset=8).reshape(2,17)
    codes=np.frombuffer(p,dtype=np.uint8,offset=144,count=9792)
    q=((codes[:,None]>>np.arange(0,8,2))&3).reshape(17,2304)
    w=(2*q-3).astype('f')*scales[:,None]
    ib,shift=integers(np.column_stack((w,b)))
    return sha256(p).hexdigest(),w,b,[r[:-1] for r in ib],[r[-1] for r in ib],shift


def dot(x,y):
    return sum(map(operator.mul,x,y))


def wins(u,v,n):
    """Strict sign of u/sqrt(n) + v for integers."""
    if u>=0 and v>=0:
        return u+v>0
    return (u>0 and u*u>n*v*v) or (v>0 and n*v*v>u*u)


def certify_class(h,w,b,t):
    z,_=integers(h)
    n=dot(z,z)
    terms=[dot(row,z) for row in w]
    require(n>0 and all(wins(48*(terms[t]-terms[k]),b[t]-b[k],n)
                         for k in range(len(w)) if k!=t),'ambiguous winner')


def cross(x,y):
    return x[:,0]*y[:,1]-x[:,1]*y[:,0]


def propose(p,b,t):
    """Maximize mixture intercept minus projected norm. Search is untrusted."""
    ids=np.delete(np.arange(17),t)
    v=p[ids]-p[t]
    a=b[ids]-b[t]
    eye=np.eye(16)
    # A segment can approach the optimum between its vertices.
    i,j=PAIRS.T
    u=v[j]-v[i]
    n=(u*u).sum(1)
    d=a[j]-a[i]
    r=-(u*v[i]).sum(1)/np.maximum(n,1e-30)
    m=np.linalg.norm(v[i]+u*r[:,None],axis=1)
    l=r+d*m/np.sqrt(np.maximum(n*(n-d*d),1e-30))
    l=np.clip(l,0.,1.)[:,None]
    edges=eye[i]*(1-l)+eye[j]*l
    # Three competing vectors can cancel in the projected plane.
    i,j,k=TRIPLES.T
    q=np.column_stack((cross(v[j],v[k]),cross(v[k],v[i]),cross(v[i],v[j])))
    q*=np.sign(q.sum(1))[:,None]
    take=(q>=0).all(1)&(q.sum(1)>0)
    c=q[take]/q[take].sum(1,keepdims=True)
    triangles=(eye[TRIPLES[take]]*c[:,:,None]).sum(1)
    all_rows=np.vstack((eye,edges,triangles))
    value=all_rows@a-np.linalg.norm(all_rows@v,axis=1)
    weights=all_rows[value.argmax()]
    counts=np.rint(weights*M).astype('int64')
    counts[counts.argmax()]+=M-counts.sum()
    return [(int(i),int(j)) for i,j in zip(ids,counts) if j]


def prove(x,y,w,b,s,t,mix):
    require(sum(m for k,m in mix)==M and all(m>0 and k!=t and 0<=k<17 for k,m in mix),'mixture')
    bias=sum(m*(b[k]-b[t]) for k,m in mix)
    slack=1024*bias-M*(1<<s)
    if slack<=0:
        return None
    X,_=integers(x)
    Y,_=integers(y)
    A,B,C=dot(X,X),dot(X,Y),dot(Y,Y)
    det=A*C-B*B
    require(det>0,'two independent vectors')
    D,E=[sum(m*dot(z,w[k]) for k,m in mix)-M*dot(z,w[t]) for z in (X,Y)]
    num=C*D*D-2*B*D*E+A*E*E
    require(num>=0,'Gram')
    if slack**2*det>(1024*48)**2*num:
        return [A,B,C,D,E]
    return None


def read(root):
    f=root/'words01/forward.f32'
    stat,=[r for r in map(json.loads,(RAW/'words01.jsonl').read_text().splitlines())
           if r['event']=='features' and r['arm']=='forward']
    h=digest(f)
    require(h==stat['sha'] and f.stat().st_size==stat['bytes']==4*5996*2304*4,'activations')
    hashes={r.split()[1]:r.split()[0] for r in (HERE/'words/SHA256SUMS').read_text().splitlines()}
    def val(k):
        path=root/'words'/('validation-'+k+'.json')
        require(digest(path)==hashes[path.name],'validation input')
        return json.loads(path.read_bytes())
    rows,key=val('prompts'),val('keys')
    labels=[key[q['id']] for q in rows]
    require(len(key)==len(labels)==64 and all(len(k)==len(q['words']) for q,k in zip(rows,labels)),'coverage')
    gold=np.array([TAGS.index(tag) for row in labels for tag in row])
    require(len(gold)==959 and 3855+len(gold)+1182==5996,'split')
    X=np.memmap(f,dtype='<f4',mode='r',shape=(4,5996,2304))[:3,3855:4814]
    return h,X,gold,[len(k) for k in labels]


def run(root):
    p,w,b,W,B,s=head()
    h,X,gold,sizes=read(root)
    x,y,z=X
    target=[]
    counts=[]
    exact=[]
    for states in (x,y,z):
        a=states.astype('d')
        scores=(48*a/np.linalg.norm(a,axis=1,keepdims=True))@w.astype('d').T+b
        ids=scores.argmax(1)
        good=ids==gold
        target.append(ids)
        counts.append(int(good.sum()))
        exact.append(sum(int(r.all()) for r in np.split(good,np.cumsum(sizes)[:-1])))
    require(counts[-1]==748 and exact[-1]==1,'replication')
    witnesses=[]
    losses=0
    for j,t in enumerate(target[-1].tolist()):
        certify_class(z[j],W,B,t)
        q,_=np.linalg.qr(np.column_stack((x[j],y[j])).astype('d'))
        mix=propose(w@(48*q),b.astype('d'),t)
        g=prove(x[j],y[j],W,B,s,t,mix)
        if g is not None:
            witnesses.append(dict(index=j,t=t,mix=mix,gram=g))
            losses+=int(t==gold[j])
    return dict(version=1,total=len(gold),accuracy=counts,exact=exact,original_sha256=p,
                activation_sha256=h,bias_shift=s,held_losses=losses,
                matched_h2=int((target[1]==target[2]).sum()),witnesses=witnesses)


if __name__=='__main__':
    result=run(Path(sys.argv[1]))
    print(json.dumps(result,sort_keys=True,separators=(',',':')))
