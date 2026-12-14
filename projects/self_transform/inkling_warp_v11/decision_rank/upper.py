"""FP32 rank via the integer mantissas. Only fitting features enter this program."""
from pathlib import Path
import hashlib,struct,json,sys,math
import numpy as np

P=65521
N=512
D=2304
def check(c,msg):
    if not c:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_text())
def inputs(path):
    raw=(path/'nearest.bin').read_bytes()
    lock=read(path/'locked.json')
    best=lock['records']['nearest'][lock['chosen']['nearest']]
    check(sha(raw)==best['sha256'] and len(raw)==64+N*D*4+N,'source')
    kind,setting,f,d,pin=struct.unpack('<4sBBH24s',raw[:32])
    check(kind==b'NN01' and f==32 and d==D and pin.hex()==lock['base_head'][:48],'header')
    check(sha(raw[:32]+raw[64:])==raw[32:64].hex(),'contents')
    x=np.frombuffer(raw,dtype='<f4',count=N*D,offset=64).reshape(N,D)
    y=np.frombuffer(raw,dtype='u1',offset=64+N*D*4)
    check(np.isfinite(x).all() and list(np.bincount(y))==[8]*64,'features')
    return x,y,sha(raw)

def ints(x,n):
    """x is contiguous BF16 or FP32 words. For any finite x, value = m * 2**e."""
    z=x.astype(np.int64)
    e=(z>>n)&255
    check((e<255).all(),'non-finite')
    m=((z&((1<<n)-1))|((e>0).astype(np.int64)<<n))*(1-2*(z>>(n+8)))
    return m,np.maximum(1,e)-127-n
def residues(features):
    sig,exp=ints(features.view('<u4'),23)
    table=np.array([pow(2,k,P) for k in range(-149,105)],dtype=np.int64)
    return sig*table[exp+149]%P

def solve(x):
    n=len(x)
    a=np.concatenate([x,np.eye(n,dtype=np.int64)],axis=1)
    here=0
    cols=[]
    det=1
    for j in range(x.shape[1]):
        nz=np.nonzero(a[here:,j])[0]
        if not nz.size:continue
        i=here+int(nz[0])
        if i!=here:
            a[[i,here]]=a[[here,i]]
            det=-det
        val=int(a[here,j])
        det=det*val%P
        a[here]=a[here]*pow(val,-1,P)%P
        factors=a[:,j].copy()
        factors[here]=0
        a -= factors[:,None]*a[here]
        a %= P
        cols.append(j)
        here+=1
        if here==n:break
    if here<n:return cols,None,None
    check(np.array_equal(a[:,cols],np.eye(n)),'reduction')
    return cols,det,a[:,-n:].astype('<u2')

def witness(src):
    check(all(P%j for j in range(2,math.isqrt(P)+1)),'modulus')
    h,y,pin=inputs(src)
    r=residues(h)
    cols,det,inv=solve(r[:,:N])
    if det is None:cols,det,inv=solve(r)
    result=dict(p=P,rank=len(cols),columns=cols,determinant_mod_prime=det,source=pin,
                feature_sha=sha(h),labels=sha(y),full_rank=(len(cols)==N))
    if inv is not None:
        result.update(minor_sha=sha(r[:,cols].astype('<u2').tobytes()),inverse_sha=sha(inv))
    return result,inv

if __name__=='__main__':
    record,mat=witness(Path(sys.argv[1]))
    if mat is not None:
        with open(sys.argv[2],'xb') as f:f.write(mat.tobytes())
    print(json.dumps(record,indent=2))
