"""Widened interval encoder for the specified four numerical releases.
No changes to the minimum-cost paths in the fitted implementation."""
import hashlib,time
import numpy as np
from coords import LO,LENGTH,HEAD,PILOT,CAST,LIMIT,words,digest,require
from learn import paths,NAMES

HEADER=PILOT*8
MAGIC=b'PC05'


def locations(y):
    words(y)
    a=np.flatnonzero(LENGTH[y.ravel()]>=2)
    require(len(a)>HEADER,'too few editable positions')
    return a


def legs(n,m):
    """n body positions. m body bytes."""
    require(0<m and 8*m<=n<=12*m and n<=64*3072,'leg size')
    # Wide integer boundaries. Only complete legs are convertible to uint32.
    starts=np.arange(0,m,16,dtype='i8')
    ends=np.minimum(starts+16,m)
    first=(starts*n)//m
    length=(ends*n)//m-first
    symbols=4*(ends-starts)
    require(np.all((2*symbols<=length)&(length<=3*symbols)),'occupancy')
    return np.column_stack((first,length,4*starts,symbols)).astype('<u4')


def digits(raw):
    return ((np.frombuffer(raw,'u1')[:,None]>>np.array([0,2,4,6],'u1'))&3).ravel()


def demand(mask,i,t,n):
    # The cost simulation never writes a random label to a model array.
    tag='inkling-quarter-turns-cost-1/%02d/%03d/%02d'%(mask,i,t)
    return digits(hashlib.shake_256(tag.encode('ascii')).digest(n))


def strip(y,origin,i,t,mask,source,identity,start,take,nbits,r):
    words(origin)
    points=locations(y)
    require(0<=i<144 and 0<=t<48 and 1<=mask<=15 and
            0<=start<=start+take<=len(source)<=LIMIT and len(identity)==32
            and len(r)==(nbits+7)//8 and
            take+len(r)+PILOT<=len(points)//8,'location or capacity')
    body=source[start:start+take]+r
    meta=legs(len(points)-HEADER,len(body))
    sample=y.ravel()[points[HEADER:]]
    low=LO[sample]
    cells=((LENGTH[sample]<<4)+(sample-low)).astype('u1')
    return dict(y=y,origin=digest(origin),mask=mask,where=points,i=i,t=t,
        source=len(source),start=start,take=take,bits=nbits,sha=identity,
        body=body,data=digits(body),meta=meta,cells=cells,low=low,runs=LO[y])


def write(x,rule,simulate=False):
    require(type(rule) is bytes and len(rule)==50 and rule[0]<len(NAMES),'rule')
    positions=x['where']
    mode,h=rule[:2]
    k=NAMES[mode]
    y=x['y']
    raw=HEAD.pack(MAGIC,x['i'],x['t'],mode,x['mask'],x['source'],x['start'],
                  x['take'],x['bits'],x['sha'],x['origin'],bytes(32),bytes(8))[:88]
    front=raw+digest(raw,x['runs'],x['body'])+bytes(13)
    z=y.copy()
    p=positions[:HEADER]
    a=y.ravel()[p]
    u=a-LO[a]
    flip=u%2!=np.unpackbits(np.frombuffer(front,'u1'),bitorder='little')
    z.ravel()[p[flip]]=np.where(u[flip]==0,a[flip]+1,a[flip]-1)
    health=dict(header=int(flip.sum()))
    if simulate:
        labels=demand(x['mask'],x['i'],x['t'],len(x['body']))
        start=time.monotonic()
        costs=paths(k,h,rule[2:],x['meta'],x['cells'],labels,write=False)
        health.update(sample_s=time.monotonic()-start,uniform=int(costs.sum()))
    sites=x['cells'].copy()
    start=time.monotonic()
    result=paths(k,h,rule[2:],x['meta'],sites,x['data'])
    health.update(path_s=time.monotonic()-start,body=int(result.sum()))
    z.ravel()[positions[HEADER:]]=x['low']+(sites&15)
    return z,health


def check_words(x,z,d,h):
    y=x['y']
    require(np.array_equal(LO[z],x['runs']) and np.array_equal(CAST[z],CAST[y]),'changed cast')
    diff=np.abs(z.astype('<i4')-y)
    require(int(diff.max())<=1 and int(diff.sum())==h['body']+h['header'],'changes')
    b=z.view('<f2').astype('<f8')
    a=y.view('<f2').astype('<f8')
    db=b-a
    # d is the shared unrounded target, computed outside all arms.
    h.update(squared=float(np.square(db).sum()),error=float(np.square(b-d).sum()),
             max_step=int(diff.max()),peak=float(np.max(abs(db))))
    return h


def endpoints(x):
    v=x['y'].ravel()[x['where']]
    pos=v-LO[v]
    single=int(np.count_nonzero((pos==0)|(pos+1==LENGTH[v])))
    return single,len(v)-single
