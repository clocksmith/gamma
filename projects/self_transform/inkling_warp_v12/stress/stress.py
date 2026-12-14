"""Exhaustive BF16 source family, exact integer oracle, FP32 stores, no model."""
import ctypes as c
import hashlib
import itertools
import json
import os
from functools import lru_cache
from pathlib import Path
import numpy as np
from enumerate_codes import SIGN,LIMIT,G,F,assign,ideal,interface,bits,need,real
import group_ops as gs
from site_runtime import Sites

LIB=c.CDLL(os.environ['SMALL'])
P=c.c_void_p
I=c.c_int
LIB.probe.argtypes=(P,I,I,P,I,P,I,P)
LIB.probe.restype=I
ROOT=Path(__file__).resolve().parent.parent
MAX={int(i):x['max_abs'] for i,x in json.loads((ROOT/'response/domain.json').read_bytes())['matrices'].items()}
WAVE=np.array([int(x) for x in (ROOT/'lifts/cycle.inc').read_text().split(',') if x.strip()],dtype='i8')
WORDS=np.concatenate([np.arange(16384,dtype='u4')<<16,(np.arange(16384,dtype='u4')<<16)|SIGN])
TINY=(WORDS&0x7fffffff)<bits(1/G)
OPS=dict(A=(-4,14,1,-15,-16,45,2),B=(3,-8,-21,13,-9,31,3),C=(-2,6,7,17,3,21,2),
         plus=(0,0,0,64,64,32,0),minus=(0,0,0,-64,-64,32,0),
         limit=(0,0,0,-128,-128,-127,5),reverse=(0,0,0,-128,-128,127,5),
         wave=(0,-128,127,0,0,0,0),phase=(-128,0,0,0,0,0,0),
         upper=(127,-128,127,-128,-128,-127,5),lower=(-128,127,-128,-128,-128,127,5),
         D=(0,0,0,70,70,125,3),E=(0,0,0,68,68,125,3),J=(0,0,0,-70,-70,125,3))
D=16384
PITCH=128

def counts():
    def size(s):
        subset=(WORDS&0x7fffffff)<bits(2.**-s)
        return {'total':int(subset.sum()),'nonzero':int((subset&((WORDS&0x7fffffff)!=0)).sum())}
    return {str(s):size(s) for s in [23,16]}


def rn(x):
    return np.sign(x)*((abs(x)+D//2)//D)


def curve(z,g):
    return rn(WAVE[((z+512)//1024)%1024]*g*256)


def shears(t):
    a=t*16
    den=D*D+a*a
    return a,np.sign(a)*((2*abs(a)*D*D+den//2)//den)


def transform(n,op,direction):
    t,p,q,cx,cy,row,pow2=np.asarray(op,dtype='i8').T
    a,b=shears(t)
    f=row*(1<<pow2)
    x,y=n.T
    if direction==1:
        x=x-rn(a*y)
        y=y+rn(b*x)
        x=x-rn(a*y)
        x=x+curve(y,p)
        y=y+curve(x,q)
        x,y=x+cx*f,y+cy*f
    else:
        x,y=x-cx*f,y-cy*f
        y=y-curve(x,q)
        x=x-curve(y,p)
        x=x+rn(a*y)
        y=y-rn(b*x)
        x=x+rn(a*y)
    return np.stack((x,y),axis=1)


def allowed(n,r):
    return (abs(n)<LIMIT)&((r==0)|(abs(PITCH*n+r)<LIMIT))


@lru_cache(maxsize=2)
def maps(mode):
    table=assign(mode)
    back=np.zeros(32769,dtype='u4')
    for u,k in table.items():back[16384+k]=u
    return np.array([ideal(int(u),mode,table)[1] for u in WORDS],dtype='i8'),back


def store(n,r,mode):
    k=PITCH*n+r
    y=(k/F).astype('f4').view('u4')
    i=abs(k)<16384
    z=maps(mode)[1][16384+k[i]]
    y[i]=np.where(z,z,y[i])
    return y


def run(source,n,r,mode,ops,dirs,vary=False):
    """Only the test oracle gets n,r. Forward and inverse C receive words."""
    tmp=source.copy(order='C')
    raw=np.ascontiguousarray(ops,dtype='i1')
    way=np.ascontiguousarray(dirs,dtype='i1')
    need(raw.shape==((len(n),7) if vary else (len(dirs),7)),'parameter extent')
    need(not vary or len(dirs)==1,'one worst case')
    stop=np.empty(len(tmp),dtype='u1')
    status=LIB.probe(tmp.ctypes.data,len(tmp),mode,raw.ctypes.data,7 if vary else 0,
                     way.ctypes.data,len(dirs),stop.ctypes.data)
    need(status==0,('ABI',status))
    reject=np.zeros(len(n),dtype='u1')
    goal=n
    for i,d in enumerate(dirs):
        goal=transform(goal,raw if vary else raw[i],d)
        reject[(reject==0)&~allowed(goal,r).all(1)]=i+1
    ok=reject==0
    need(np.array_equal(stop,reject),'preflight')
    need(np.array_equal(tmp[~ok],source[~ok]),'rejection write')
    need(np.array_equal(tmp[ok],store(goal[ok],r[ok],mode)),'FP32 rounding or rank')
    if not vary:
        need(len(np.unique(tmp[ok].view('u8')))==int(ok.sum()),'pair collision')
    return tmp,goal,ok


def trial(source,n,r,mode,op,ix,vary=False):
    fwd,goal,ok=run(source,n,r,mode,op,[1],vary)
    if ok.any():
        restored,back,clear=run(fwd[ok],goal[ok],r[ok],mode,op[ok] if vary else op,[-1],vary)
        need(clear.all() and np.array_equal(back,n[ok]) and np.array_equal(restored,source[ok]),'inverse')
    flips=ok&(((source[:,ix]^fwd[:,ix])&SIGN)!=0)&(r[:,ix]!=0)
    return [int(ok.sum()),int((~ok).sum()),int((ok&TINY[:len(ok)]).sum()) if not vary else int(ok.sum()),
            int(flips.sum()),int((ok&(abs(r[:,ix])==64)).sum()),hashlib.sha256(fwd.tobytes()).hexdigest()]


@lru_cache(maxsize=16)
def maximize(coord,partner,centers):
    """Maximize |tiny final n|. Condition on both wave arguments as needed.
    Endpoint extrema suffice only for the last gain acting on the objective.
    Row * shift can attain either sign of 127 * 32 * 128 independently.
    """
    best=[]
    for u in centers:
        x,y=(u,partner) if not coord else (partner,u)
        t=np.arange(-128,128,dtype='i8')[:,None]
        a,b=shears(t)
        x=x-rn(a*y)
        y=y+rn(b*x)
        x=x-rn(a*y)
        # Include every first-wave gain for y since it changes y's table index.
        p=np.arange(-128,128,dtype='i8')[None,:] if coord else np.array([[-128,127]],dtype='i8')
        x=x+curve(y,p)
        if coord:
            q=np.array([-128,127],dtype='i8')
            z=y[...,None]+curve(x[...,None],q)
        else:q=np.array([0]);z=x[...,None]
        i,j,k=np.unravel_index(abs(z).argmax(),z.shape)
        pos=int(z[i,j,k])
        row=-127 if pos>=0 else 127
        op=[int(t[i,0]),int(p[0,j]),int(q[k]),0,0,row,5]
        op[3+coord]=-128
        best.append([*op,abs(pos)+127*32*128])
    return np.array(best,dtype='i8')


def stress(site,sign,coord,mode):
    partner=sign*MAX[site]
    other=bits(partner)
    q=maps(mode)[0]
    n=np.empty((len(q),2),dtype='i8')
    r=np.zeros_like(n)
    n[:,coord],r[:,coord]=q.T
    n[:,1-coord]=int(partner*G)
    src=np.full(n.shape,other,dtype='u4')
    src[:,coord]=WORDS
    need(np.array_equal(src,store(n,r,mode)),'input spelling')
    singles={key:trial(src,n,r,mode,[val],coord) for key,val in OPS.items()}
    centers,back=np.unique(n[TINY,coord],return_inverse=True)
    best=maximize(coord,int(partner*G),tuple(int(c) for c in centers))[back]
    v=transform(n[TINY],best[:,:7],1)
    need(np.array_equal(abs(v[:,coord]),best[:,7]),'maximizer')
    worst=trial(src[TINY],n[TINY],r[TINY],mode,best[:,:7],coord,True)
    need(worst[0]==1 and worst[1]==len(v)-1,'only +0 can accept')
    need(singles['plus'][3]>=13311 and singles['minus'][3]>=13311,'zero crossing')
    def path(route):
        data,idx=src,n
        visited=[]
        for leg in route:
            data,idx,ok=run(data,idx,r,mode,[OPS[s.upper()] for s in leg],
                            [1 if s.isupper() else -1 for s in leg])
            need(ok.all(),('unexpected rejection',site,coord,sign,mode,leg,int(ok.sum())))
            visited.append(data)
        return visited
    A,AB,ABC,BC,C,clear=path(['A','B','C','cbaBC','cbC','c'])
    BA=path(['B','A'])[-1]
    direct=path(['B','C'])[-1]
    need(np.array_equal(BC,direct) and np.array_equal(clear,src),'peel and restore')
    neq=int((AB!=BA).any(axis=1).sum())
    need(neq>0,'commuting example')
    # D+E oversteps even if J cancels D. J,E,D are safe on entry but
    # ejecting J would leave E+D, which is not an admissible state.
    tri=[OPS[k] for k in 'DEJ']
    _,final,ok=run(src,n,r,mode,tri,[1]*3)
    hidden=(~ok)&allowed(final,r).all(1)
    need(int(hidden.sum())>0,'hidden overflow')
    jed,jn,valid=run(src,n,r,mode,tri[::-1],[1]*3)
    # Use only the rows on which JED was accepted to test its removal.
    seq=[OPS[k] for k in 'DEJED']
    _,_,peel=run(jed[valid],jn[valid],r[valid],mode,seq,[-1,-1,-1,1,1])
    ret,_,all_ok=run(jed[valid],jn[valid],r[valid],mode,tri,[-1]*3)
    need(all_ok.all() and np.array_equal(ret,src[valid]) and not peel.all(),'revert refused removal')
    return dict(site=site,sign=sign,member=coord,mode=mode,each=singles,worst=worst,
                centers=len(centers),worst_min=int(best[:,7].min()),worst_max=int(best[:,7].max()),
                noncommuting=neq,hidden=int(hidden.sum()),peel_rejections=int((~peel).sum()),
                stack=[hashlib.sha256(x.tobytes()).hexdigest() for x in (A,AB,ABC,BC,C,clear,direct,src)])


def edges(mode):
    decode,encode=interface()
    tested=accepted=denied=ties=0
    for sign,magnitude,delta,r in itertools.product([-1,1],[0,1<<17,LIMIT],range(-3,4),range(-64,64)):
        n=sign*(magnitude+delta)
        want=abs(n)<LIMIT and (r==0 or abs(n*128+r)<LIMIT)
        word=encode(n,r,mode)
        tested+=1
        need((word is not None)==want,'wrong boundary')
        if want:
            need(decode(word,mode)==(1,(n,r)),'loss of residue')
            accepted+=1
            ties+=int(r==-64)
        else:denied+=1
    # FP32 spacing doubles here. At either sign the next odd fine tick is lost.
    bad=[]
    for s in (1,-1):
        x=s*LIMIT
        need(bits(x/F)==bits((x+s)/F),'naive FP32 should alias')
        need(encode(s*(1<<17),0,mode)==bits(x/F) and encode(s*(1<<17),s,mode) is None,'safe store')
        # A fixed shift sends +0 and +/-2^-30 (both legal BF16 sources)
        # to these colliding words if the cap is removed.
        bad.append([f'{bits(u/F):08x}' for u in [0,s,x,x+s]])
    return dict(probes=tested,accepted=accepted,refused=denied,ties=ties,unsafe=bad)


def packet(key):
    a,b,c,x,y,row,s=OPS[key]
    rows=bytes([255 if row<0 else 0])*288+bytes([abs(row)])*96
    f=bytes(t&255 for t in [a,b,c,x,y])*gs.BANDS
    return gs.encode(tuple(gs.Step(k,0,3,s,rows,f) for k in gs.SITES))


def writer(mode,coord,sign):
    data={}
    for i in gs.SITES:
        z=np.zeros((32,8,3,128),dtype='u4')
        z[:,:,coord]=WORDS.reshape(32,8,128)
        z[:,:,1-coord]=bits(sign*MAX[i])
        data[i]=z.view('f4').reshape(32,-1)
    runner=Sites(data,mode)
    hashes={}
    for case in ('A','AB','ABC','BC','C','','B','BC','BA','A',''):
        rec=runner.move(tuple(packet(k) for k in case))
        need(rec['sha']==hashes.setdefault(case,rec['sha']),'multi-site revisit')
        need(rec['total'][:3]==[0]*3,'skipped')
    need(hashes['AB']!=hashes['BA'] and hashes['']==runner.origin,'multi-site chain')
    # Only the last site has an off-grid member. At 23 the final visited pair
    # must veto the entire commit, including earlier matrices and rows.
    for z in data.values():z.fill(0.)
    data[23].view('u4').reshape(32,8,3,128)[31,7,coord,127]=0x80000000
    data[23].reshape(32,8,3,128)[31,7,1-coord,127]=sign*MAX[23]
    r=Sites(data,mode)
    no=[]
    for name,admit in [('limit',False),('DEJ',False),('D',True),('DE',False),('',True),
                       ('J',True),('JE',True),('JED',True),('ED',False),('',True)]:
        before=(r.stack,r.current)
        try:r.move((packet(name),) if name=="limit" else tuple(packet(k) for k in name))
        except OverflowError as ex:
            need(not admit and r.good and before==(r.stack,r.current) and r.current==gs.anchors(data),
                 'rejection changed state')
            bad=[z[1] for z in ex.args[0].values()]
            need(bad==[0,0,1],('site',bad))
            no.append(name)
        else:need(admit,'missing refusal')
    need(r.origin==gs.anchors(data),'return after rejection')
    return dict(mode=mode,member=coord,sign=sign,addresses=hashes,rejected=no)


def main():
    trials=[]
    for mode,site,sign,j in itertools.product([2,3],gs.SITES,[-1,1],range(2)):
        trials.append(stress(site,sign,j,mode))
    checks=[writer(*config) for config in itertools.product([2,3],range(2),[-1,1])]
    result=dict(ops=OPS,tiny=counts(),maxima=MAX,patterns=len(WORDS),
                fields=['accepted','refused','accepted_below_grid','crossings_with_residue',
                        'accepted_negative_tie','sha256_including_unchanged_rejections'],
                boundaries=[edges(m) for m in [2,3]],trials=trials,writers=checks)
    print(json.dumps(result,indent=1,sort_keys=True))


if __name__=='__main__':main()
