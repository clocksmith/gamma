"""A task-independent rank and distance certificate for a family of 2**3072 edits."""
import hashlib, struct, json, os
from pathlib import Path
from math import isqrt
import numpy as np
from independent_fields import file_codes

RANKS=(1,4,8,16,64)
FIXED=10**12
ROWS=2304
KEY=0x9e2ca6d475812fbb
def sha(buf):return hashlib.sha256(buf).hexdigest()

def readout(directory):
    data=(directory/'manifest.json').read_bytes()
    if sha(data)!='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17':
        raise ValueError('model identity')
    doc=json.loads(data)
    src=doc['tensors']['lm_head.weight']
    assert src['dtype']=='BF16' and src['shape']==[200058,2304]
    def extract(row):
        start=row*2*ROWS
        stop=start+2*ROWS
        used=0
        record=bytearray()
        for part in src['spans']:
            a=max(start-used,0)
            b=min(stop-used,part['size'])
            if b>a:
                file=doc['shards'][part['shardIndex']]['filename']
                with (directory/file).open('rb') as f:
                    f.seek(part['offset']+a)
                    record+=f.read(b-a)
            used+=part['size']
        assert len(record)==2*ROWS
        return (np.frombuffer(record,'<u2').astype('<u4')<<16).view('<f4').astype('<f2')
    return np.stack([extract(r) for r in (146946,145914)])

def amplitudes(head):
    h=np.ldexp(head.astype('f8'),24).astype('i8')
    diff=(h[0]-h[1]).tolist()
    denom=sum(d**2 for d in diff)
    assert denom>0 and len(diff)==ROWS
    def one(x):
        four=4*16**2*ROWS*x*x
        twice=isqrt(four//denom)
        return (-1 if x<0 else 1)*((twice+1)//2)
    return np.array([one(x) for x in diff],'<i2')

def masks(q):
    h,w=q.shape
    assert (h,w)==(2304,3072)
    yield 'translation',np.zeros((h,w//2),bool)
    yield 'coupling',abs(q[:,1::2].astype('i4'))>=4096
    random=np.empty((h,w//2),bool)
    for j in range(0,h,64):
        values=hashlib.shake_256(b'CS01/placebo'+struct.pack('<QI',KEY,j)).digest(64*w)
        random[j:j+64]=np.frombuffer(values,'u1').reshape(64,w)[:,::2]<32
    yield 'placebo',random

def rank(bits,width):
    """Coordinate 0 becomes 1. The others record whether each sign differs from it."""
    pivots={}
    for z in bits:
        if z&1:z^=(1<<width)-1
        z|=1
        while z:
            b=z.bit_length()-1
            if b not in pivots:
                pivots[b]=z
                break
            z^=pivots[b]
    return len(pivots)

def moments(bits,d,n):
    sums=[n-2*x.bit_count() for x in bits]
    tr=ss=0
    for i,a in enumerate(bits):
        for j in range(i+1):
            v=d[i]*d[j]*(n*(n-2*(a^bits[j]).bit_count())-sums[i]*sums[j])
            if i==j:tr+=v
            ss+=(1 if i==j else 2)*v*v
    return tr,ss

def ceil_sqrt_div(num,den):
    x=isqrt(num//den)
    return x+int(x*x*den<num)

def limits(n,tr,ss,energy,initial,r):
    # Relative errors in units of 10^-12. Round every lower bound down.
    value=tr-ceil_sqrt_div(r*ss,1)
    exact=isqrt(max(0,value)*FIXED**2//(energy*n))
    # At each endpoint the FP32 conversion error is no more than
    # 2^-24 of the exact norm. All nonzero weights here are normal.
    correction=(FIXED+ceil_sqrt_div(4*initial*FIXED**2,energy)+2**24-1)//(2**24)
    fp=max(0,exact-correction)*FIXED//(FIXED+correction)
    return {'exact_floor':exact,'conversion_ceiling':correction,'fp32_floor':fp}

def certify(mask,amplitude,initial):
    active=amplitude!=0
    packed=np.packbits(mask[active],axis=1,bitorder='little')
    bits=[int.from_bytes(row,'little') for row in packed]
    n=mask.shape[1]
    d=[int(x) for x in amplitude[active]]
    tr,ss=moments(bits,d,n)
    energy=2*n*sum(x*x for x in d)
    lb=rank(bits,n)
    output={str(r):limits(n,tr,ss,energy,initial,r) for r in RANKS}
    return dict(fingerprint=sha(packed),rows=len(d),cols=n,negative=sum(x.bit_count() for x in bits),
                binary_rank=lb,trace=tr,square_sum=ss,energy=energy,limits=output,
                passed=lb>512 and output['4']['exact_floor']>=FIXED//10)

def compute(directory):
    q,scale=file_codes(directory,1)
    head=readout(directory)
    u=amplitudes(head)
    peak=np.ldexp(scale.ravel().astype('f8'),38).astype('<i8')
    assert (peak>0).all() and (abs(q).max(1)==16384).all()
    amp=peak*u.astype('i8')
    row_squares=(q.astype('i8')**2).sum(1)
    initial=sum(r*v*v for r,v in zip(row_squares.tolist(),peak.tolist(),strict=True))
    arms={name:certify(mask,amp,initial) for name,mask in masks(q)}
    four_rounding=3072*sum(int(x)**2 for x in peak)
    for a in arms.values():
        ep=ceil_sqrt_div(four_rounding*FIXED**2,4*a['energy'])
        a['rounding_ceiling']=ep
        a['rounded4_floor']=max(0,a['limits']['4']['exact_floor']-ep)
    return dict(q16=sha(q.tobytes()+scale.tobytes()),head=sha(head),step=sha(u),
                frobenius_squared=initial,fixed=FIXED,programs=2**3072,
                four_rounding=four_rounding,arms=arms)
if __name__=='__main__':
    print(json.dumps(compute(Path(os.environ['MODEL'])),indent=2))
