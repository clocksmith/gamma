"""Per-start profile certificate from complete group enumeration, no assumed prior."""
import json
import hashlib
from functools import lru_cache
from itertools import permutations,product
from math import prod
from pathlib import Path

import numpy as np
import cross_group as cg
import recount as rc

ROOT=Path('../phase_four')
LOW=[32,26,24,23,22]


def check(z):
    if not z:
        raise ValueError('price mismatch')


def read(p):
    return json.loads((ROOT/p).read_bytes())


@lru_cache(None)
def scoring(t):
    x,h,d=rc.shape(t)
    @lru_cache(None)
    def individual(members):
        costs=d[list(members)].min(0)
        check(costs.max()<=4)
        return int.from_bytes(costs.tobytes(),'little')
    def all_costs(seq):
        sets=[[] for _ in range(16)]
        for i,s in enumerate(seq):
            sets[s].append(i)
        # One exact byte per physical start. 16 labels times 4 movements fits.
        n=sum(individual(tuple(a)) for a in sets)
        return n.to_bytes(len(x),'little')
    def average(w):
        return [sum(w),sum(int(q)<<int(j) for q,j in zip(w,h))]
    return all_costs,average,x,h


def lookup(axes,law,w):
    a,b,c,d=([0,1<<j,v] for j,v in enumerate(w))
    return bytes(law[law[law[a[i]][b[j]]][c[k]]][d[l]] for i,j,k,l in axes)


def enumerate_group(i,t,ref):
    cost,_,x,h=scoring(t)
    result={}
    expected=ref[str(i)]['shapes'][str(t)]['1']
    count=0
    for m in range(16):
        if m.bit_count()!=t or (i!=5 and m not in (12,14,15)):
            continue
        points=cg.layout(m)
        for law,weight in cg.quotients(i).items():
            for vals,_ in cg.allowed(m,law):
                count+=weight
                seq=lookup(points,law,vals)
                outcome=cost(seq)
                result.setdefault(outcome,seq)
    check(expected['total']==count and len(result)>0)
    a=np.frombuffer(b''.join(result),dtype='u1').reshape(len(result),len(x))
    check([int(a.sum(1).min()),int((a@(1<<h)).min())]==expected['best'])
    return result


def transformations(t,pts):
    widths=[2]*(4-t)+[3]*t
    digit=np.array([prod(widths[:i]) for i in range(4)])
    output=[]
    for left,right in product(permutations(range(4-t)),permutations(range(4-t,4))):
        p=pts[:,left+right]
        for reverse in product([0,1],repeat=4):
            x=np.where(np.array(reverse),np.array(widths)-1-p,p)
            output.append(x@digit)
    order=np.stack(output)
    check(np.all(np.sort(order,axis=1)==np.arange(len(pts))))
    return order


def family(t,ref,turn):
    cost,average,pts,h=scoring(t)
    check(turn['t']==t)
    order=transformations(t,pts)
    price=cost(turn['code'])
    check(average(price)==turn['bound'])
    proposed=np.frombuffer(price,dtype='u1')
    arms={}
    seen={}
    for i in range(6):
        raw=enumerate_group(i,t,ref)
        matrix=np.frombuffer(b''.join(raw),dtype='u1').reshape(len(raw),-1)
        lower=[int(matrix[:,h==j].min()) for j in range(t+1)]
        check(all(v>=LOW[j] for j,v in enumerate(lower)))
        arms[i]=dict(before=len(raw),low=lower)
        for charges,body in raw.items():
            seen.setdefault(charges,(i,body))
    # Permutations of the four physical indices, their two endpoints and the
    # renaming of all labels are free. Retain one witness per distinct vector.
    samples={}
    for charges,(i,word) in seen.items():
        all_orientations=np.frombuffer(charges,'u1')[order]
        for index,variant in enumerate(all_orientations):
            key=variant.tobytes()
            if key not in samples:
                y=np.frombuffer(word,'u1')[order[index]].tobytes()
                check(cost(y)==key)
                samples[key]=(i,y)
    # With a free group choice, discard every profile dominated pointwise.
    keys=sorted(samples)
    matrix=np.frombuffer(b''.join(keys),'u1').reshape(len(keys),-1)
    smaller=[]
    for axis,col in enumerate(matrix.T):
        if col.min()==col.max():
            continue
        masks={}
        for v in np.unique(col):
            masks[int(v)]=int.from_bytes(np.packbits(col<=v,bitorder='little').tobytes(),'little')
        smaller.append((axis,masks))
    frontier=[]
    for j,p in enumerate(keys):
        live=(1<<j)-1
        # A componentwise cheaper and different profile precedes p
        # in lexical order. Intersect all weakly cheaper sets.
        for axis,mask in smaller:
            live&=mask[p[axis]]
            if not live:
                break
        if not live:
            frontier.append(p)
    overall=np.array([min(arms[k]['low'][j] for k in arms) for j in range(t+1)])
    joint=np.frombuffer(b''.join(frontier),'u1').reshape(len(frontier),-1)
    check(np.array_equal(joint.min(0),overall[h]))
    diff=proposed.astype(int)-overall[h]
    out=dict(t=t,subgroups=arms,profiles=len(samples),retained=len(frontier),
             price=price.hex(),free=overall.tolist(),minimum_table=[int(proposed[h==i].min()) for i in range(t+1)],
             maximum_table=[int(proposed[h==i].max()) for i in range(t+1)],
             wins=int(sum(diff<0)),ties=int(sum(diff==0)),behind=int(sum(diff>0)),
             costs=dict(table=average(price),free=average(overall[h].tolist())))
    # Canonical byte order in the certificate. Costs and example decoder.
    path=Path('profile%d.bin'%t)
    with path.open('xb') as f:
        for p in frontier:
            k,w=samples[p]
            f.write(bytes([k])+p+w)
    out['sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    out['bytes']=path.stat().st_size
    return out


def main():
    refs=read('counts.json')
    tables=read('classes.json')
    info=[]
    for t in range(2,5):
        info.append(family(t,refs,tables[t-2]))
        print('complete',t,info[-1]['profiles'],info[-1]['retained'],file=__import__('sys').stderr)
    for i in range(6):
        l=info[-1]['subgroups'][i]['low']
        check(all(l[:q['t']+1]==q['subgroups'][i]['low'] for q in info))
    print(json.dumps(info,indent=2,sort_keys=True))


if __name__=='__main__':
    main()
