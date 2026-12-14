"""Independent center arithmetic for five representations and two deployed operators."""
from __future__ import annotations
import os
import numpy as np
from pathlib import Path
import expect as ex
from cells_range import enum,store,good
from enumerate_codes import need,LIMIT,G
from site_runtime import Sites
import merge12 as inc

CODES={'s23':(1,23),'s16':(1,16),'s9':(1,9),'b3':(3,23),'b7':(7,23)}


def granule(label):
    b,s=CODES[label]
    return 1<<(23-s)


def start(raw,label):
    b,s=CODES[label]
    q=enum(b)[1][raw>>16]
    step=1<<(23-s)
    k=q[:,:,0]*(1<<b)+q[:,:,1]
    d=step<<b
    n=(k+d//2)//d
    return n,k-n*d


def valid(n,r,label):
    b,s=CODES[label]
    p=1<<(23+b-s)
    if b==1:return abs(n*p+r)<LIMIT
    return good(b,n,r)


def spelling(n,r,label):
    b,s=CODES[label]
    p=1<<b
    k=n*(1<<(23+b-s))+r
    z=(k+p//2)//p
    return store(b,z,k-p*z)


def step_near(x,size):
    return np.sign(x)*((abs(x)+size//2)//size)


def lift(x,y,turn,g,h,dx,dy,step):
    a=turn*16
    den=ex.D**2+a*a
    b=np.sign(a)*((2*abs(a)*ex.D**2+den//2)//den)
    x=x-ex.shift(a*y)
    y=y+ex.shift(b*x)
    x=x-ex.shift(a*y)
    def kick(z,coef):
        k=((z*step+512)//1024)%1024
        return step_near(ex.shift(ex.LUT[k]*256*coef),step)
    x+=kick(y,g)
    y+=kick(x,h)
    return x+step_near(dx,step),y+step_near(dy,step)


def image(base,label,arm,params):
    step=granule(label)
    out=np.empty_like(base)
    if arm=='A':
        op,=params
        need(op.axis==0 and op.mode==3,'frozen sibling turn')
        a,g,h,x,y=np.frombuffer(op.factors,'i1').astype('i8').reshape(192,5)[ex.BANDS].T
        rows=np.frombuffer(op.rows,'u1')
        row=np.repeat(rows[288:].astype('i8'),24)*(1<<op.shift)
        row[np.unpackbits(rows[:288],bitorder='little')!=0]*=-1
        ix,iy=ex.columns(0)
    for lo in range(0,len(base),48):
        part=slice(lo,lo+48)
        w=base[part].view('u4')
        need(not (w&65535).any() and np.max(abs(base[part]))<1,'source range')
        n,r=start(w,label)
        if arm=='A':
            scale=row[part,None]
            n[:,ix],n[:,iy]=lift(n[:,ix],n[:,iy],a,g,h,x*scale,y*scale,step)
        else:
            need(arm=='Q','which program')
            n+=ex.nearest(ex.product(params,lo,len(w))/step)
        need(valid(n,r,label).all(),'rejected reference')
        out[part]=spelling(n,r,label).view('f4')
    return out


class Coarse(Sites):
    """Charge the decoded Q packet. Calculate its increments exactly once per split."""
    def __init__(self,arrays,label,packet):
        need(type(packet)==bytes and packet[:4] in (b'GS12',inc.Q_MAGIC),'scope')
        self.packet=packet
        self.label=label
        os.environ['SMALL']=str(Path(os.environ['IMAGES'])/(label+'.so'))
        super().__init__(arrays,3)

    def add_call(self,plan,commit):
        sign,paired,tables=plan
        need(not paired and self.packet[:4]==inc.Q_MAGIC,'Q-only')
        # A coarse increment should not be rounded twice. Combine unit levels with
        # the binary16 scales before the final nearest-integer conversion.
        if self.label not in ('s9','s16'):return super().add_call(plan,commit)
        active={}
        pos=16
        for i in sorted(self.data):
            levels=[]
            mag=1<<CODES[self.label][1]
            for length in (3072,2304):
                mag*=float(np.frombuffer(self.packet,'<f2',count=1,offset=pos)[0])
                pos+=2
                v=np.frombuffer(self.packet,'u1',count=length//4,offset=pos)
                indices=((v[:,None]>>np.arange(0,8,2))&3).reshape(-1)
                levels.append(np.array([-1,-3,1,3],np.int64)[indices])
                pos+=length//4
            unique,index=np.unique(levels[1],return_inverse=True)
            incs=inc.rounding((unique[:,None]*levels[0])*mag)
            active[i]=(index.astype('u1').reshape(2304),np.ascontiguousarray(incs))
            need(active[i][1].shape==tables[i][1].shape,'size')
        need(pos==len(self.packet)-32,'layout')
        return super().add_call((sign,paired,active),commit)

    def move(self,target):
        need(type(target)==tuple and target in ((),(self.packet,)),'bound packet')
        return super().move(target)
