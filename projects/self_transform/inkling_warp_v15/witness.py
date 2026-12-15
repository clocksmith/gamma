"""A compact, exact ordered-route predicate for future FP32 selection biases.

One row of the proof is an original pair of sigmoid scores. The scores,
including the tie order, must come from the same frozen CPU computation.
"""
from hashlib import sha256
import struct

import numpy as np

from compatible import inequalities, need, rank

# Each addition has absolute error <= 2^-23 for magnitudes at most 3.
# The last term dominates the error of subtracting two [0,1] FP32s in
# float64, taking minima and comparing at the band edge.
U=2.**-22
HALO=2*U+2.**-48
LAYERS=24
EXPERTS=128
SIZE=EXPERTS**2*LAYERS
HEADER=struct.Struct('<4sI32s')


def constraints(scores,bias,k):
    need(scores.dtype==bias.dtype==np.float32 and 0<k<len(bias)<=128,'format')
    need(scores.ndim==2 and scores.shape[0]>0 and scores.shape[1]==len(bias)
         and scores.min()>=0 and scores.max()<=1 and np.abs(bias).max()<=2,'domain')
    return inequalities(scores,rank(scores,bias,k))


def compress(table,layer):
    i,j,x,y=table
    code=(128*i+j).reshape(-1)
    x,y=x.ravel(),y.ravel()
    d=x.astype(np.float64)-y
    bound=np.full(128**2,np.inf)
    np.minimum.at(bound,code,d)
    use=d<=bound[code]+HALO
    u,v=x[use],y[use]
    ids=code[use]
    # At fixed expert IDs a smaller left score and a larger right score
    # make the constraint harder. Remove bit-identical or dominated pairs.
    order=np.lexsort((-v,u,ids))
    z,a,b=ids[order],u[order],v[order]
    duplicate=np.r_[False,(z[1:]==z[:-1])&(b[1:]<=b[:-1])]
    use=~duplicate
    return ((z[use]+layer*128**2).astype('<u4'),a[use],b[use])


def unpack_ids(z):
    layer=z//(128*128)
    return (layer*128+(z//128)%128).astype('uint16'),(layer*128+z%128).astype('uint16')


def passes(bias,i,j,a,b):
    # Same stable order as descending CPU argsort. Do not re-round a difference.
    x,y=a+bias[i],b+bias[j]
    return bool(np.all((x>y)|((x==y)&(i<j))))


class Proof:
    def __init__(self,data,key,expected):
        # The expected content hash and binding must come from the trusted
        # capture, never from the arriving program.
        need(type(data) is bytes and len(data)>HEADER.size+32 and
             sha256(data).digest()==expected and sha256(data[:-32]).digest()==data[-32:],'integrity')
        tag,n,id0=HEADER.unpack_from(data)
        need(tag==b'PW01' and id0==key and len(data)==HEADER.size+n*12+32,'identity')
        z=np.frombuffer(data,dtype='<u4',offset=HEADER.size,count=n)
        self.i,self.j=unpack_ids(z)
        self.i.flags.writeable=self.j.flags.writeable=False
        p=np.frombuffer(data,dtype='<f4',offset=HEADER.size+4*n,count=n*2)
        self.x,self.y=p.reshape(2,n)
        need(np.all(z<SIZE) and np.all(self.i!=self.j) and p.min()>=0 and p.max()<=1,'domain')

    def ok(self,bias):
        need(bias.shape==(24,128) and bias.dtype==np.float32 and np.abs(bias).max()<=2,'bias')
        return passes(bias.ravel(),self.i,self.j,self.x,self.y)


def encode(columns,key):
    need(type(key) is bytes and len(key)==32 and len(columns)==24,'spec')
    for layer,(z,a,b) in enumerate(columns):
        need(len(z)==len(a)==len(b)>0 and (z//128**2==layer).all(),'missing or misbound layer')
    z,a,b=[np.concatenate(t) for t in zip(*columns,strict=True)]
    p=HEADER.pack(b'PW01',len(z),key)+z.tobytes()+a.astype('<f4').tobytes()+b.astype('<f4').tobytes()
    return p+sha256(p).digest()


def challenge():
    # Every possible bias tuple on a small irregular grid, including exact
    # equality and examples where binary32 rounding erases a positive gap.
    import itertools
    rng=np.random.default_rng(151172)
    edge=np.float32(.5)
    u=np.spacing(edge)
    support=np.asarray([0,np.nextafter(np.float32(0),np.float32(1)),
        edge-u,edge-u/2,edge,edge+u,edge+2*u,1],dtype='f')
    vals=[-2.,-.5,-float(u),0.,float(u),.5,2.]
    alts=np.asarray(list(itertools.product(vals,repeat=4)),dtype='f')
    total=admit=0
    for k in [1,2,3]:
        for _ in range(7):
            x=rng.choice(support,size=(13,4))
            b=rng.choice(support,size=4)
            if k==2:
                b[:]=0
            table=constraints(x,b,k)
            z,a,c=compress(table,0)
            i,j=unpack_ids(z)
            full=np.argsort(-(x[None,:,:]+alts[:,None,:]),axis=2,kind='stable')[:,:,:k]
            truth=np.all(full==rank(x,b,k),axis=(1,2))
            got=np.asarray([passes(w,i,j,a,c) for w in alts])
            need(np.array_equal(got,truth),'exhaustive predicate')
            total+=len(alts)
            admit+=int(got.sum())
    return total,admit


def corner():
    # A common bias can change ordering under FP32 addition. The smaller
    # raw gap stays strict, while the larger one rounds to a losing tie.
    biases=np.zeros((24,128),dtype='f')
    x=np.zeros((2,128),dtype='f')
    x[:,0]=[0,.5]
    x[:,1]=[3*2.**-25,.5+2.**-23]
    table=constraints(x,biases[0],1)
    columns=[compress(table,i) for i in range(24)]
    key=sha256(b'fixture').digest()
    data=encode(columns,key)
    h=sha256(data).digest()
    p=Proof(data,key,h)
    need(p.ok(biases),'original')
    biases[:]=1.5
    need(rank(x,biases[0],1).ravel().tolist()==[1,0] and not p.ok(biases),'tie')
    for unsafe in [np.inf,np.nan,-np.inf,63.5,-2.1]:
        biases[23,-1]=unsafe
        try:
            p.ok(biases)
        except ValueError:
            continue
        raise AssertionError('invalid domain')
    for blob,bind,root in [(data,h,h),(data,key,key),(data[:-1],key,h),
                           (bytearray(data),key,h)]:
        try:
            Proof(blob,bind,root)
        except ValueError:
            continue
        raise AssertionError('invalid proof')
    return True


if __name__=='__main__':
    print(challenge(),corner())
