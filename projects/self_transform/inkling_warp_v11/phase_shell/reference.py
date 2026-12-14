"""Standard-library implementation of the carrier and its directional response."""
from array import array
import struct,hashlib,math,sys

def must(b):
    if not b:raise ValueError('reference disagreement')
def compress(words):
    # Counts by raw exponent. The C implementation maintains a cumulative table.
    q=[1]*32
    result=[]
    frac=bytearray()
    deferred=0
    def send(bit):
        nonlocal deferred
        result.append(bit)
        result.extend([1-bit]*deferred)
        deferred=0
    step=2**30
    lo,hi=0,step*4
    for i,v in enumerate(words):
        f=(v//128)%256-96
        if f<0 or f>=32:return None
        frac.append(v%128+128*(v>>15))
        scale=hi-lo
        floor=sum(q[:f]);size=sum(q)
        hi=lo+scale*(floor+q[f])//size
        lo+=scale*floor//size
        q[f]+=1
        while True:
            if hi<=2*step:send(0);k=0
            elif lo>=2*step:send(1);k=2*step
            elif lo>=step and hi<=3*step:deferred+=1;k=step
            else:break
            lo=2*(lo-k);hi=2*(hi-k)
    deferred+=1
    send(int(lo>=step))
    n=len(result)
    if n>6912:return None
    result.extend([0]*(6912-n))
    for i in range(0,6912,8):
        frac.append(sum(z<<j for j,z in enumerate(result[i:i+8])))
    return bytes(frac),n

def reference(source,r,table):
    must(sys.byteorder=='little')
    groups=list(struct.iter_unpack('<IHH',bytes.fromhex(table)))
    address=array('I')
    out=bytearray()
    for i in range(64):
        data=compress(source[i])
        if data is None:must(i in {j for j,_ in r['rejected']});continue
        msg,size=data
        must((i,size) in map(tuple,r['exp_bits']))
        out.extend(msg)
        start=int.from_bytes(msg,'little')
        for j in range(1152):
            m=(i*1152+j+0x9e3779b9)%(2**32)
            m=((m^(m>>16))*0x7feb352d)%(2**32)
            m=((m^(m>>15))*0x846ca68b)%(2**32)
            address.append((start^m^(m>>16))%(2**22))
            start>>=22
        must(start==0)
    if r['rejected']:return
    must(hashlib.sha256(out).hexdigest()==r['hash'])
    must(hashlib.sha256(address.tobytes()).hexdigest()==r['state_hash'])
    from bisect import bisect_right
    offsets=[g[0] for g in groups]
    v=[struct.unpack('<f',struct.pack('<HH',0,w))[0]*256 for w in range(15232)]
    price={k:[] for k in ['phase','sign','scalar']}
    for state in address:
        start,x0,n=groups[bisect_right(offsets,state)-1]
        dx,dy=divmod(state-start,n)
        a,b=v[x0+dx],v[15232-n+dy]
        price['phase'].append(abs(complex(a,b))/math.sqrt(2))
        price['sign'].append(min(a,b))
        price['scalar'].append(v[15231-max(divmod(state,2048))])
    for name,cost in price.items():
        for a,b in zip([math.fsum(cost)/len(cost),min(cost),max(cost)],r['observed'][name]):
            must(math.isclose(a,b,rel_tol=1e-13))
