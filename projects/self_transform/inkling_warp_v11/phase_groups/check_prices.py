"""Strong product alternatives. All arithmetic on exact integers."""
import hashlib,json,sys
from itertools import product
from math import prod
from pathlib import Path

def load(p):return json.loads(Path(p).read_bytes())
def need(x):
    if not x:raise ValueError('failed price certificate')

def check(t,info):
    b=Path('all%d.bin'%t).read_bytes()
    rad=[2]*(4-t)+[3]*t
    n=prod(rad)
    points=[tuple(i//prod(rad[:j])%rad[j] for j in range(4)) for i in range(n)]
    heights=[sum(z==1 for z in v[4-t:]) for v in points]
    need(len(b)==info['bytes']==info['growth'][-1]*(2*n+1) and
          hashlib.sha256(b).hexdigest()==info['sha'])
    # Per-origin order of possible destinations. Recover the smallest
    # distance to each label from an independently decoded witness.
    cost=[]
    for start in points:
        choices=[]
        for k,end in enumerate(points):
            delta=[abs(x-y) for x,y in zip(start,end)]
            if max(delta)<=1:choices.append((sum(delta),k))
        cost.append(sorted(choices))
    vectors=[]
    for i in range(0,len(b),2*n+1):
        known=b[i:i+n]
        code=b[i+n+1:i+2*n+1]
        need(b[i+n]<14 and max(code)==15)
        for j,row in enumerate(cost):
            seen=weight=0
            for d,k in row:
                token=1<<code[k]
                if token&seen:continue
                weight+=d
                seen|=token
                if seen==65535:break
            need(seen==65535 and weight==known[j])
        vectors.append(known)
    need(vectors==sorted(set(vectors)))
    floor=bytes(map(min,zip(*vectors,strict=True)))
    need(list(floor)==[info['pointwise'][j] for j in heights])
    return vectors,floor

def certify():
    x=load('enumeration.json')
    basis=load('../phase_four/classes.json')
    regs=x['groups']
    need(len(regs)==14 and [a['t'] for a in x['profiles']]==[2,3,4])
    tests=[]
    for i,s in enumerate(x['profiles']):
        t=i+2
        values,floor=check(t,s)
        result={}
        for method in [0,1]:
            scores=[r['shapes'][str(t)][str(method)]['best'] for r in regs]
            lower=list(map(min,zip(*scores)))
            if method==1:
                mul=[1<<sum(y==1 for y in p[:t]) for p in product(*([range(3)]*t+[range(2)]*(4-t)))]
                need(min(map(sum,values))==lower[0] and
                     min(sum(a*b for a,b in zip(z,mul,strict=True)) for z in values)==lower[1])
            result[('powers','free')[method]]=dict(best=lower,
                methods=[[j for j,v in enumerate(scores) if v[k]==lower[k]] for k in range(2)])
        ref=basis[i]['bound']
        out=result['free']['best']
        need(all(a<=b for a,b in zip(ref,out)))
        tests.append(dict(t=t,joint=ref,strict=all(a<b for a,b in zip(ref,out)),**result))
    need(floor[40]==min(x['profiles'][-1]['middle']))
    return dict(uniform=tests,strict_both=all(q['strict'] for q in tests[1:]),center=floor[40],center_strict=floor[40]>22)

def physical():
    old=load('../phase_many/verdict.json')
    if not old['all_fit']:return dict(eligible=False)
    ref=load('enumeration.json')
    curves=[]
    for info in ref['profiles']:
        vectors,low=check(info['t'],info)
        curves.append((vectors,low))
    result=[]
    for k in range(1,16):
        data=load('../phase_many/observed/s%02d.json'%k)
        prior=old['rows'][k-1]
        hist=data['histogram']
        pos=best=free=0
        witness=[]
        for v,floor in curves:
            q=hist[pos:pos+len(floor)]
            def dot(z):return sum(x*y for x,y in zip(z,q,strict=True))
            val,j=min((dot(w),i) for i,w in enumerate(v))
            witness.append(j)
            best+=val
            free+=dot(floor)
            pos+=len(floor)
        need(pos==len(hist) and free<=best<=prior['group'] and free<=prior['free'] and prior['state']==k)
        p=prior['phase']
        result.append(dict(mask=k,profiles=witness,single=best,free=free,phase=p,
                           diff_single=best-p,diff_free=free-p))
    return dict(eligible=True,pass_single=all(r['diff_single']>=16000000 for r in result),
                pass_free=all(r['diff_free']>=16000000 for r in result),rows=result)

if __name__=='__main__':
    need(sys.argv[1:] in ([],['physical']))
    print(json.dumps(physical() if sys.argv[1:] else certify(),sort_keys=True,indent=2))
