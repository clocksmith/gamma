"""Exact original score comparisons via bounded dots, followed by a disjoint triangle packing."""
from pathlib import Path
import os,sys,json,math
import numpy as np
from upper import check,sha,inputs,ints,N,D
from calibrate import read

def decompose(bits,n):
    sig,e=ints(bits,n)
    # Split every represented number in base 2^19 at a common exponent.
    minimum=int(e[sig!=0].min())
    highest=int(e[sig!=0].max())+n
    limbs=[]
    q=np.abs(sig)
    sign=np.sign(sig)
    for lo in range(minimum,highest+1,19):
        dist=e-lo
        left=np.left_shift(q,np.clip(dist,0,18))
        right=np.right_shift(q,np.clip(-dist,0,n+1))
        limb=np.where(dist<=-n-1,0,np.where(dist<0,right,np.where(dist>=19,0,left&524287)))
        # For a negative shift the mantissa can exceed the limb by several bits.
        limbs.append(((limb&524287)*sign).astype('float64'))
    return limbs,minimum

def logits(h,w):
    import numpy as np
    x,i=decompose(h.view('<u4'),23)
    y,j=decompose(w,7)
    n=h.shape[1]
    check(n*(2**19-1)**2 < 2**53,'exact sums')
    result=np.zeros((len(h),len(w)),dtype=object)
    for a,p in enumerate(x):
        for b,q in enumerate(y):
            # Each float64 product and every partial sum is an integer exactly
            # representable in 53 bits even in a reordered reduction.
            z=p@q.T
            check(np.all(z==np.trunc(z)),'inexact')
            result+=z.astype(np.int64).astype(object)*(1<<(19*(a+b)))
    return result,i+j

def triples(score,labels):
    # Two requests are compatible when each other's label beats the true one on both.
    superior=score>score[np.arange(len(score)),labels][:,None]
    matrix=superior[:,labels] & superior[:,labels].T
    adj=[]
    for r in np.packbits(matrix,axis=1,bitorder='little'):
        adj.append(int.from_bytes(r.tobytes(),'little'))
    left=(1<<len(score))-1
    def each(bits):
        while bits:
            low=bits&-bits
            yield low.bit_length()-1
            bits-=low
    def hardest(k):return ((left&adj[k]).bit_count(),k)
    groups=[]
    while left:
        i=min(each(left),key=hardest)
        left^=1<<i
        pool=left&adj[i]
        for j in sorted(each(pool),key=hardest):
            common=pool&adj[j]
            if common:
                k=min(each(common),key=hardest)
                left^=(1<<j)|(1<<k)
                groups.append([i,j,k])
                break
    return groups

def witness(root,src):
    h,y,source=inputs(src)
    vocab=read(root)
    check(sha(vocab)=='bc4292c5a0e42cf479f15dc118ccbe030d34d1fd642922c171f373c39fc30c1f','wrong rows')
    scores,exponent=logits(h,vocab)
    groups=triples(scores,y)
    assert max(abs(int(z)) for z in scores.flat)<(1<<256)
    result=[]
    for rows in groups:
        cols=[int(y[r]) for r in rows]
        marks=[[int(scores[row,k]) for k in cols] for row in rows]
        result.append(dict(rows=rows,labels=cols,scores=marks))
    return dict(source=source,base=sha(vocab),units=exponent,triples=result,ntriples=len(result),
                upper_bound=N-len(result),rank_ge_2=bool(result),
                scores_digest=sha(b''.join(int(v).to_bytes(32,'little',signed=True) for v in scores.flat)))
if __name__=='__main__':
    print(json.dumps(witness(Path(os.environ['MODEL']),Path(sys.argv[1])),indent=1))
