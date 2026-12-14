"""Independent scalar-code enumeration and 48-row FP64 reference. No C results are inputs."""
from pathlib import Path
import hashlib,math,struct
from functools import lru_cache
import numpy as np
from enumerate_codes import assign,need,G,F,SIGN,LIMIT
import group_ops as gs
from live_menu import changes

H,W=2304,3072
D=16384
SUB=F//G
U8=np.uint32
LUT=np.array([int(x) for x in (Path(__file__).resolve().parent.parent/'lifts/cycle.inc').read_text().split(',') if x.strip()],dtype='i8')
X=np.array([384*i+d for i in range(8) for d in range(128)])
BANDS=np.array([24*i+(d*24)//128 for i in range(8) for d in range(128)])


def nearest(x):
    return np.copysign(np.floor(abs(x)+.5),x).astype('i8')


def shift(x):
    return np.sign(x)*((abs(x)+8192)//D)


@lru_cache(maxsize=4)
def lookup(mode):
    f=np.zeros(65536,dtype='i4')
    z=np.zeros(32769,dtype='u4')
    for u,k in assign(mode).items():
        f[u>>16]=k
        z[k+16384]=u
    return f,z


def split(x,mode):
    word=x.view('u4')
    need(not (word&65535).any(),'reference takes raw BF16 only')
    need(np.max(abs(x))<2,'source range')
    raw=x.astype('f8')
    code=raw*G
    center=np.floor(code+.5).astype('i8')
    if mode==0:
        return center,np.zeros_like(center),(word!=SIGN)&(code==center)
    fine=F*raw
    ok=(np.abs(fine)<LIMIT)&(fine==np.trunc(fine))&(word!=SIGN)
    ok|=(code==center)&(word!=SIGN)
    k=fine.astype('i8')
    if mode>=2:
        k[~ok]=lookup(mode)[0][word[~ok]>>16]
        need(k[~ok].all(),'exception')
        ok[:]=True
    n=(k+64)//128
    return n,k-128*n,ok


def assemble(n,r,ok,x,mode):
    k=n*128+r
    need((abs(n[ok])<LIMIT).all() and (abs(k[ok&(r!=0)])<LIMIT).all(),'range')
    y=(k/F).astype('f4')
    if mode>=2:
        special=(abs(k)<16384)&(r!=0)
        vals=lookup(mode)[1][k[special]+16384]
        y.view('u4')[special]=np.where(vals!=0,vals,y.view('u4')[special])
    y.view('u4')[~ok]=x.view('u4')[~ok]
    return y


def columns(axis):
    return X,128+(X//384^axis)*384+(X%128)


def group(n,allow,op,lo):
    ix,jy=columns(op.axis)
    can=allow[:,ix]&allow[:,jy]
    x=n[:,ix]
    y=n[:,jy]
    factors=np.frombuffer(op.factors,'i1').reshape(192,5).astype('i8')
    a,u,v,dx,dy=factors[BANDS].T
    if op.mode in (1,3,4):
        a=a*16
        if op.mode==4:b,c=u*16,v*16
        else:
            # Round the analytic sine via the exact fraction.
            den=D*D+a*a
            b=np.sign(a)*((2*abs(a)*D*D+den//2)//den)
            c=a
        x-=shift(a*y)
        y+=shift(b*x)
        x-=shift(c*y)
    if op.mode in (2,3):
        x+=shift(u*256*LUT[((y+512)//1024)%1024])
        y+=shift(v*256*LUT[((x+512)//1024)%1024])
    rr=np.array([(-1 if op.rows[i//8]&(1<<(i%8)) else 1)*op.rows[288+i//24]*(2**op.shift)
                 for i in range(lo,lo+len(n))])[:,None]
    n[:,ix]=np.where(can,x+dx*rr,n[:,ix])
    n[:,jy]=np.where(can,y+dy*rr,n[:,jy])
    return int(2*(~can).sum())


def product(spec,lo,width):
    paired,parts=spec
    x=parts[0]*parts[1][lo:lo+width]
    return (x*parts[2] if paired else x).astype('f8')


def elemental(n,ok,params,lo):
    paired,_=params
    valid=ok.copy()
    if paired:
        left,right=columns(0)
        use=ok[:,left]&ok[:,right]
        valid.fill(False)
        valid[:,left]=valid[:,right]=use
        skipped=2*(~use).sum()
    else:skipped=(~valid).sum()
    n+=np.where(valid,nearest(product(params,lo,len(n))),0)
    return int(skipped)


def spec(state,packets):
    if state in ('U','Q'):
        return {i:(paired,parts) for i,paired,parts in changes(packets[state])}
    return {site:[gs.decode(packets[t])[j] for t in state] for j,site in enumerate(gs.SITES)}


def reference(data,state,packets,mode):
    exp=spec(state,packets)
    comp=state not in ('Q','U')
    result={}
    for site,x in data.items():
        dest=hashlib.sha256()
        allowed=bad=changed=n=0
        energy=loss=maximum=grid_energy=grid_loss=0.
        for lo in range(0,len(x),48):
            source=x[lo:lo+48]
            q,r,ok=split(source,mode)
            allowed+=int(ok.sum())
            if comp:
                for op in exp[site]:
                    bad+=group(q,ok,op,lo)
                    need((abs(q[ok])<LIMIT).all() and
                         (abs((q*128+r)[ok&(r!=0)])<LIMIT).all(),'intermediate')
            else:
                bad+=elemental(q,ok,exp[site],lo)
            y=assemble(q,r,ok,source,mode)
            changed+=int(np.sum(y.view('u4')!=source.view('u4')))
            n+=source.size
            dest.update(memoryview(y).cast('B'))
            if len(state)>1:continue
            observed=(y.astype('f8')-source)*G
            if comp:
                before=np.floor(source.astype('f8')*G+.5).astype('i8')
                center=before.copy()
                group(center,np.ones(center.shape,bool),exp[site][0],lo)
                target=(center-before).astype('f8')
                grid=target
            else:
                target=product(exp[site],lo,len(q))
                grid=nearest(target).astype('f8')
            error=observed-target
            energy+=float((target**2).sum())
            loss+=float((error**2).sum())
            maximum=max(maximum,float(abs(error).max())/G)
            grid_energy+=float((grid**2).sum())
            grid_loss+=float(((observed-grid)**2).sum())
        result[str(site)]=dict(digest=dest.hexdigest(),words=n,accepted=allowed,skipped=bad,changed=changed)
        if len(state)==1:
            result[str(site)].update(energy=energy,loss=loss,max_error=maximum,
                                     grid_energy=grid_energy,grid_loss=grid_loss)
    return result
