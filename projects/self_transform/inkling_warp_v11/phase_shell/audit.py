"""Separate finite verifier. No dependence on the encoder or learned model."""
import json,math,struct
from fractions import Fraction as F
from pathlib import Path
import numpy as np

H=15232
S=1<<24
def check(v):
    if not v:raise ArithmeticError('orbit proof')
def value(u):
    # Unit is 2^-133. Handle the subnormal grid by a separate case.
    return (u if u<256 else (u%128+128)*2**(u//128-1))
U=[value(i) for i in range(H)]
sq=[v*v for v in U]

def summary(z):
    bits=z['bits'];n=2**bits
    check(z['states']==n and z['tests']==4*n)
    runs=list(struct.iter_unpack('<IHH',bytes.fromhex(z['table'])))
    check(z['packed']==len(runs)*8 and z['expanded']==(H+1)*4 and runs[0][1]==0)
    # Rebuild legal intervals by exact squared-radius inequalities. Check
    # the last accepted tie, rather than taking a generating rule on trust.
    cutoff=int(z['rad2'])
    limit=tuple(z['cut'][-1])
    total=0;hits=[]
    regions=[]
    last=-1
    for i,(offset,x,count) in enumerate(runs):
        end=runs[i+1][1] if i+1<len(runs) else H
        check(last<count<=H and 0<=x<end<=H and offset==total)
        last=count
        first=H-count
        if count:regions.append([x,end,first])
        for j in range(x,end):
            def accepted(y):
                v=sq[j]+sq[y]
                return v>cutoff or v==cutoff and (j,y)<=limit
            if first:
                check(not accepted(first-1))
            if first<H:
                check(accepted(first))
                if sq[j]+sq[first]==cutoff:hits.append([j,first])
            total+=count
    check(hits==z['cut'] and total==n)
    # Independent rational enclosures. In units of the cap, truncate each
    # coordinate downward to 24 fractional bits. Radius/sqrt(2) then changes
    # by less than one unit on this grid. One more unit covers root rounding.
    mag=np.array([v*S//2**125 for v in U],dtype=np.int64)
    def bins(a,b):
        return np.unique(mag[a:b],return_counts=True)
    floor_sum=0;min_sum=0
    for left,right,lo in regions:
        x,k=bins(left,right)
        y,j=bins(lo,H)
        for a,g in zip(x,k):
            v=(a*a+y*y)//2
            root=np.sqrt(v).astype('i8')
            check(np.all(root*root<=v) and np.all((root+1)*(root+1)>v))
            floor_sum+=int(g)*int(root@j)
            min_sum+=int(g)*int(np.minimum(a,y)@j)
    p=z['measure']['phase']
    sign=z['measure']['sign']
    scalar=z['measure']['scalar']
    check(0<=p[0]-floor_sum/(n*S)<=2/S)
    check(0<=sign[0]-min_sum/(n*S)<=1/S)
    check(math.isclose(p[1],math.sqrt(cutoff/2)/2**125,rel_tol=1e-14))
    # Histogram of minima over the optimal sign square.
    width=math.isqrt(n)
    exact=sum((2*j-1)*U[H-j] for j in range(1,width+1))
    mean=F(exact,n*2**125)
    check(abs(float(mean)-scalar[0])<1e-14 and scalar[1]==float(F(U[H-width],2**125)))
    check(abs(p[0]/scalar[0]-z['ratio'])<1e-13)
    check(abs(p[1]/scalar[1]-z['min_ratio'])<1e-13)
    return dict(states=n,common_denom=S*n,lower=floor_sum,upper=floor_sum+2*n,
                optimal_sign=str(mean),tie=hits,explicit_bytes=z['packed'])
def grade(path):
    data=json.loads(Path(path).read_bytes())
    check(data['ceiling']==H and [v['bits'] for v in data['summary']]==[22,24,26])
    costs=[summary(v) for v in data['summary']]
    r=data['actual']
    check(r['start']==json.loads(Path('../fold/initial.json').read_bytes())['initial'])
    check(r['slot']==3168 and r['words']==147456)
    check(sorted(i for i,n in r['exp_bits']+r['rejected'])==list(range(64)))
    check(all(0<k<=6912 for i,k in r['exp_bits']))
    check(data['elapsed_s']<1800 and 0<data['rss']<5*2**30)
    check(not data['hundred_uniform'])
    if not r['rejected']:
        check(r['recovered']==12 and sum(n*f for n,f in r['frequencies'])==73728)
        check(sum(f for n,f in r['frequencies'])==r['distinct'])
        # Descending probability rearrangement for both competing alphabets.
        counts=np.array([n for n,f in sorted(r['frequencies'],reverse=True) for _ in range(f)])
        freq=counts/73728
        rank=np.arange(1,len(counts)+1)
        sign=float(freq@np.array([U[i]/2**125 for i in H-np.ceil(np.sqrt(rank)).astype(int)]))
        # Heap over sorted squared distances. No sorting by truncated scores.
        import heapq
        queue=[(-v-sq[-1],i,H-1) for i,v in enumerate(sq)]
        heapq.heapify(queue)
        def pop():
            neg,i,j=heapq.heappop(queue)
            if j:heapq.heappush(queue,(-sq[i]-sq[j-1],i,j-1))
            return math.sqrt(-neg/2)/2**125
        phase=math.fsum(float(a)*pop() for a in freq)
        check(math.isclose(phase,r['ideal_phase'],rel_tol=1e-13))
        check(math.isclose(sign,r['ideal_sign'],rel_tol=1e-13))
        check(phase>=r['observed']['phase'][0] and sign>=r['observed']['scalar'][0])
        check(math.isclose(r['empirical'],r['observed']['phase'][0]/sign,rel_tol=1e-13))
        check(not data['hundred_observed'])
    check(sum((2*j-1)*F(1,2**j) for j in range(1,17))/256>F(1,100))
    return dict(cutoffs=costs,all_rows=not bool(r['rejected']))
if __name__=='__main__':
    print(json.dumps(grade('measured.json'),indent=2,sort_keys=True))
