"""Falsify an unsafe short-carry implementation using every BF16 source spelling."""
import ctypes as ct
import hashlib,os,itertools,json,sys
from functools import lru_cache
import numpy as np
import stress as s
from cells_range import choose,enum,good,store,scalar,bounds,ROOT,WORDS,G,SIGN,bits,LIMIT,need
from site_runtime import Sites

SETUPS={'moderate':['A','B','C'],'extreme':['upper','lower','limit']}
MARKS=['accepted','refused','tiny','crossed','ties','readback','error_all','error_tiny']


def sha(x):
    return hashlib.sha256(x.tobytes()).hexdigest()


@lru_cache(maxsize=4)
def api(b):
    choose(b)
    lib=ct.CDLL(os.environ['SMALL'])
    lib.probe.argtypes=s.LIB.probe.argtypes
    lib.probe.restype=ct.c_int
    return lib


def live(b,source,n,r,ops,direction,vary=False):
    # Only words, instruction(s) and direction enter the code under test.
    w=source.copy(order='C')
    raw=np.ascontiguousarray(ops,dtype='i1')
    sign=np.ascontiguousarray(direction,dtype='i1')
    need(raw.shape==(len(n) if vary else len(sign),7) and len(sign)>0,'instruction layout')
    fail=np.empty(len(n),dtype='u1')
    ret=api(b).probe(w.ctypes.data,len(w),3,raw.ctypes.data,7 if vary else 0,
                   sign.ctypes.data,len(sign),fail.ctypes.data)
    need(ret==0,'ABI')
    stop=np.zeros_like(fail)
    expected=n
    for j,t in enumerate(direction):
        expected=s.transform(expected,raw if vary else raw[j],t)
        stop[(stop==0)&~good(b,expected,r).all(1)]=j+1
    need(np.array_equal(stop,fail),'commit status')
    ok=stop==0
    need(np.array_equal(w[~ok],source[~ok]),'write after rejection')
    need(np.array_equal(w[ok],store(b,expected[ok],r[ok])),'code mismatch')
    if not vary:
        need(len(np.unique(w[ok].view('u8')))==int(ok.sum()),'collision')
    return w,expected,ok


def checked(b,source,n,r,ops,direction,vary=False):
    w,q,ok=live(b,source,n,r,ops,direction,vary)
    if ok.any():
        rev,back,valid=live(b,w[ok],q[ok],r[ok],ops[ok] if vary else ops[::-1],
                            [-d for d in direction[::-1]],vary)
        need(valid.all() and np.array_equal(back,n[ok]) and np.array_equal(rev,source[ok]),'inverse')
    return w,q,ok


def maximum(idx,partner,centers):
    # Exhaust all turns. For the second coordinate, discard a turn only
    # if even a full 32768-tick wave cannot improve the incumbent.
    out=[]
    for j in range(0,len(centers),384):
        sub=centers[j:j+384,None]
        a,b=s.shears(np.arange(-128,128,dtype='i8')[None,:])
        x,y=(sub,partner) if not idx else (partner,sub)
        x=x-s.rn(a*y)
        y=y+s.rn(b*x)
        x=x-s.rn(a*y)
        if not idx:
            z=np.stack([x+s.curve(y,p) for p in (-128,127)],axis=2)
            col=abs(z).reshape(len(sub),-1).argmax(1)
            answer=z.reshape(len(sub),-1)[np.arange(len(sub)),col]
            t=col//2-128
            u=(col%2)*255-128
            v=np.zeros(len(sub),dtype='i8')
        else:
            floor=abs(y).max(1)
            row,col=np.where(abs(y)+32768>=floor[:,None])
            tmp=x[row,col,None]+s.curve(y[row,col,None],np.arange(-128,128,dtype='i8')[None,:])
            z=np.stack([y[row,col,None]+s.curve(tmp,p) for p in (-128,127)],axis=2)
            z=z.reshape(len(row),-1)
            pick=abs(z).argmax(1)
            best=z[np.arange(len(row)),pick]
            top=np.zeros(len(sub),dtype='i8')
            np.maximum.at(top,row,abs(best))
            pos=np.full(len(sub),len(row),dtype='i8')
            good=abs(best)==top[row]
            np.minimum.at(pos,row[good],np.flatnonzero(good))
            need((pos<len(row)).all(),'upper bound')
            t=col[pos]-128
            u=pick[pos]//2-128
            v=(pick[pos]%2)*255-128
            answer=best[pos]
        zeros=np.zeros_like(answer)
        sh=np.where(answer>=0,-127,127)
        op=np.stack([t,u,v,zeros,zeros,sh,zeros+5,abs(answer)+127*32*128],axis=1)
        op[:,3+idx]=-128
        out.append(op)
    return np.concatenate(out)


def single(b,source,n,r,op,idx,vary=False):
    w,q,ok=checked(b,source,n,r,op,[1],vary)
    small=ok if vary else ok&s.TINY
    cross=ok&((w[:,idx]^source[:,idx])>>31!=0)&(r[:,idx]!=0)
    # Ideal movement on the nearest unpermuted centers. Compare in weight units.
    x=source.view('f4').astype('f8')
    base=np.floor(x*G+.5).astype('i8')
    expected=x+(s.transform(base,op if vary else op[0],1)-base)/G
    e=np.max(abs(expected-w.view('f4').astype('f8')),axis=1)
    return [int(ok.sum()),int((~ok).sum()),int(small.sum()),int(cross.sum()),
            int((ok&(r[:,idx]==-(1<<(b-1)))).sum()),sha(w),float(e[ok].max(initial=0)),float(e[small].max(initial=0))]


def chain(b,source,n,r,program):
    a,c,d=[s.OPS[k] for k in program]
    trace=[]
    remain=np.arange(len(n))
    w,q=source,n
    for ops,direction in [([a],[1]),([c],[1]),([d],[1]),([d,c,a,c,d],[-1,-1,-1,1,1]),
                                ([d,c],[-1,-1])]:
        if not len(remain):
            trace.append([0,0,sha(w)])
            continue
        w,q,ok=checked(b,w,q,r[remain],ops,direction)
        remain,w,q=remain[ok],w[ok],q[ok]
        trace.append([len(remain),int(s.TINY[remain].sum()),sha(w)])
        if len(trace)==4 and len(remain):
            direct,t,valid=checked(b,source[remain],n[remain],r[remain],[c,d],[1,1])
            need(valid.all() and np.array_equal(direct,w) and np.array_equal(q,t),'independent BC')
    need(np.array_equal(w,source[remain]) and np.array_equal(q,n[remain]),'stack')
    if b==1 or program==SETUPS['moderate']:
        need(int(s.TINY[remain].sum())==int(s.TINY.sum()),'required path')
    return trace


def trial(b,site,sign,idx):
    val=s.MAX[site]*sign
    u=np.full((len(WORDS),2),bits(val),dtype='u4')
    u[:,idx]=WORDS
    centers=enum(b)[1][u>>16]
    n,r=centers[:,:,0],centers[:,:,1]
    need(np.array_equal(u,store(b,n,r)),'input')
    tests={name:single(b,u,n,r,[op],idx) for name,op in s.OPS.items()}
    turns,back=np.unique(n[s.TINY,idx],return_inverse=True)
    maximize=maximum(idx,int(val*G),turns)
    worst=maximize[back]
    target=s.transform(n[s.TINY],worst[:,:7],1)
    need(np.array_equal(abs(target[:,idx]),worst[:,7]),'maximal instruction')
    if b==7:
        original=s.maximize(idx,int(val*G),tuple(int(j) for j in turns))
        need(np.array_equal(maximize[:,7],original[:,7]),'old search')
    measured=single(b,u[s.TINY],n[s.TINY],r[s.TINY],worst[:,:7],idx,True)
    if b in (1,3):
        need(measured[1]==0 and all(t[2]==int(s.TINY.sum()) for t in tests.values()),'range')
    need(tests['minus'][3] and tests['plus'][3],'crossings')
    stacks={k:chain(b,u,n,r,ops) for k,ops in SETUPS.items()}
    return dict(bits=b,member=idx,site=site,sign=sign,each=tests,chains=stacks,
                distinct=len(turns),maximum=int(maximize[:,7].max()),worst=measured)


def bank(b):
    # Use a whole-writer test with one failing last pair. All other
    # members have been checked before the fault is encountered.
    choose(b)
    data={i:np.zeros((32,3072),dtype='f4') for i in s.MAX}
    for i,v in data.items():
        grid=v.reshape(32,8,3,128)
        grid[:,:,0]=np.resize(WORDS[s.TINY],(32,8,128)).view('f4')
        grid[:,:,1]=s.MAX[i]
    e=Sites(data,3)
    for label,leg in SETUPS.items():
        if label=='extreme' and b!=1:continue
        a,c,d=map(s.packet,leg)
        for step in [(a,),(a,c),(a,c,d),(c,d),()]:
            record=e.move(step)
            need(record['total'][:3]==[0,0,0],'bank')
            if len(step)==2 and step[0]==c:peeled=record['sha']
        need(e.move((c,d))['sha']==peeled and e.move(())['sha']==e.origin,'direct bank')
    for v in data.values():v.fill(0.)
    data[23][-1,7*384+127]=(LIMIT-1)/(G<<b)
    m=Sites(data,3)
    try:m.move((s.packet('plus'),))
    except OverflowError as why:
        need([item[1] for item in why.args[0].values()]==[0,0,1],'veto site')
        need(m.good and not m.stack and m.current==m.origin==s.gs.anchors(data),'no partial write')
        return dict(bits=b,root=e.origin,refused=m.origin)
    raise AssertionError('unsafe')


def run():
    totals=[]
    for b in (7,3,1):
        choose(b)
        header=scalar(b)
        need(header['nonzero_center']<=G//512,'bound')
        report=[trial(b,*q) for q in itertools.product(s.MAX,[-1,1],range(2))]
        totals.append(dict(code=header,trials=report,bank=bank(b)))
        print('passed',b,file=sys.stderr)
    print(json.dumps(dict(fixed=s.OPS,fields=MARKS,chains=SETUPS,proof=bounds(),trials=totals),
                     sort_keys=True,indent=1))


if __name__=='__main__':run()
