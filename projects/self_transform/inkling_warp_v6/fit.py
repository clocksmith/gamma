"""Fit from labeled supports only. Does not read query labels or score queries."""
import base64, hashlib, json, struct, time
import numpy as np

def parse(s):
    return np.frombuffer(base64.b64decode(s),dtype='<f4').astype(float)
def packet(mask):
    b = b'EX06'+bytes.fromhex(pin)[:16]+struct.pack('<II',Y,N)+np.packbits(mask,bitorder='little').tobytes()
    assert len(b)==316
    return base64.b64encode(b+hashlib.sha256(b).digest()[:16]).decode()
def edit(x,y,j):
    mask=np.zeros(2304,dtype=bool)
    if j==0: return mask
    # Greedy least-squares fit to signed margins. Each move is a transposition.
    target,count=[(1,8),(3,32),(6,64),(3,128)][(j-1)%4]
    r=x.sum(1)-target*y
    sq=(x*x).sum(0)
    for _ in range(count):
        gains=x.T@r-sq
        gains[mask]=-np.inf
        k=int(gains.argmax())
        if gains[k]<=1.e-8: break
        mask[k]=True
        r-=2*x[:,k]
    return mask
def loss(m,y): return np.logaddexp(0,-y*m).mean()
def trial(X,y,past,now):
    # Two independent controls on the same support splits. For calibration
    # keep only the model margin; for the edit use the individual terms.
    a=np.zeros(9); b=np.zeros(9)
    for fit,val in ((now[:2],now[2:]),(now[2:],now[:2])):
        for j in range(9):
            rows=(past if j>4 else [])+fit
            m=edit(X[rows],y[rows],j)
            a[j]+=loss(X[val]@(1-2*m),y[val])/2
            b[j]+=loss(X[val].sum(1)+offset(X[rows],j),y[val])/2
    return a,b
def offset(x,j):
    return 0. if j==0 else -float(x.sum(1).mean())*[.25,.5,.75,1][(j-1)%4]
def adapter(H,y,rows,margin,reg):
    # Rank one residual trained by regularized logistic regression.
    # Solve Newton systems only in the sample span with an intercept feature.
    A=H[rows]
    K=A@A.T
    f=margin[rows].copy()
    c=np.zeros(len(rows))
    for _ in range(16):
        u=np.clip(y[rows]*(f+K@c),-50,50)
        q=1/(1+np.exp(u))
        d=q*(1-q)
        c+=np.linalg.solve(reg*np.eye(len(c))+d[:,None]*K,y[rows]*q-reg*c)
    return A.T@c
def tuned(H,y,past,now,margin):
    def cv(reg):
        return sum(loss(margin[v]+H[v]@adapter(H,y,past+t,margin,reg),y[v])
                for t,v in ((now[:2],now[2:]),(now[2:],now[:2])))
    reg=min([.01,.1,1.,10.],key=cv)
    return adapter(H,y,past+now,margin,reg),reg
def features():
    data=[json.loads(l) for l in open('base.jsonl')]
    assert data[-1]['type']=='done'
    put=lambda t:next(r for r in data if r['type']==t)
    v=[r for r in data if r['type']=='base' and 'id' in r]
    assert [r['id'] for r in v]==[r['id'] for r in cases]
    h=np.stack([parse(r['vector']) for r in v])
    x=h*parse(put('feature')['difference'])
    z=h/np.linalg.norm(h,axis=1)[:,None]
    H=np.c_[z,np.ones(len(h))]
    return x,H,put('open')['pin'],put('layout')['Y'],put('layout')['N']
cases=json.load(open('examples.json'))
X,H,pin,Y,N=features()
if __name__=='__main__':
    support=json.load(open('support.json'))
    y=np.array([{'YES':1,'NO':-1}[support[r['id']]] if r['pair']<3 else np.nan for r in cases])
    assert len(support)==48
    past={'refund':[],'delivery':[]}
    prior={k:np.zeros((2,9)) for k in ('fixed','evolving')}
    plans,trace,fits={},{},{}
    margin=X.sum(1)
    for block in range(1,13):
        now=[i for i,r in enumerate(cases) if r['block']==block and r['pair']<3]
        policy=cases[now[0]]['policy']
        old=past[policy]
        plans[block]={}
        trace[block]={}
        for arm in prior:
            t=time.perf_counter()
            losses=np.array(trial(X,y,old,now))
            choice=(losses+prior[arm]).argmin(1)
            j,k=map(int,choice)
            rows=(old if j>4 else [])+now
            mask=edit(X[rows],y[rows],j)
            plans[block][arm]=packet(mask)
            shift=offset(X[(old if k>4 else [])+now],k)
            nxt=.65*prior[arm]+.35*losses
            before=prior[arm].tolist()
            if arm=='evolving' or block<=2: prior[arm]=nxt
            trace[block][arm]=dict(j=j,k=k,count=int(mask.sum()),shift=shift,
                prior=before,cv=losses.tolist(),ms=(time.perf_counter()-t)*1000)
        for arm,history in [('adapter',[]),('online',old)]:
            t=time.perf_counter()
            w,reg=tuned(H,y,history,now,margin)
            fits[arm+str(block)]=w.astype('<f4')
            trace[block][arm]=dict(reg=reg,ms=(time.perf_counter()-t)*1000)
        old.extend(now)
    for name,obj in [('plans',plans),('trace',trace)]:
        json.dump(obj,open(name+'.json','w'),indent=1)
    np.savez('adapters.npz',**fits)
