"""Independent checks. Represent 512 requests as the bits of one integer.
The selection code counts degrees and updates adjacent edges in C. Here
there is no queue and no choice of the next vertex."""
from itertools import combinations_with_replacement
import hashlib,math,sys,json
import numpy as np
from graphs import R, FAMILIES, need, edges, menu, endpoints, PROFILES
from recover_graph import cover_pairs


def integer(bits):
    return int.from_bytes(np.packbits(bits,bitorder='little').tobytes(),'little')


def certified(a,edges_at,n):
    # Repeatedly drop every edge with any endpoint of degree less than
    # three. The end condition is a fixed point, including the empty case.
    while True:
        once=[0]*n;twice=[0]*n;third=[0]*n
        for mask,verts in zip(a,edges_at,strict=True):
            if mask:
                for v in verts:
                    third[v]|=twice[v]&mask
                    twice[v]|=once[v]&mask
                    once[v]|=mask
        change=False
        new=[]
        for mask,verts in zip(a,edges_at):
            b=mask
            for v in verts:b&=third[v]
            new.append(b)
            change|=mask!=b
        if not change:
            core=0
            for mask in new:core|=mask
            return ~core
        a=new


def lengths(kind,seed,profiles):
    n=len(profiles)
    a=[integer(y) for y in profiles[:,4:].T]
    pending=2**n-1
    l=[600]*n
    m=[0]*n
    for k,r in enumerate(R):
        admissible=certified([b&pending for b in a],edges(kind,seed,r),r+(kind=='graph'))&pending
        pending&=~admissible
        while admissible:
            lo=admissible&-admissible
            index=lo.bit_length()-1
            m[index]=k+1
            l[index]=int((600-r)*math.log2(3))
            need(1<<l[index]<=3**(600-r)<1<<(l[index]+1))
            admissible^=lo
        if not pending:break
    return bytes(m),l


def reference(groups,y):
    # Enumerate every possible covering using the 9 physical points.
    masks=np.zeros((4,4,4,4),bool)
    for a in np.ndindex(masks.shape):masks[a]=cover_pairs(a)
    expected={'relative':13,'shared':13,'two_shifts':13,'quarter':4}
    need(set(groups)==set(expected))
    for k,nrows in expected.items():
        need(len(groups[k])==nrows)
        for idx,rec in enumerate(groups[k]):
            n=rec['length']
            need(n==(1<<(idx+2) if k=='quarter' else idx+4))
            count=y.size//n
            need(rec['blocks']==count and rec['label']==k)
            b=y.ravel()[:count*n].reshape(count,n)[:,1:]
            if k=='two_shifts':
                tally=[np.minimum(3,b[:,j::4].sum(axis=1)) for j in range(4)]
                trials=masks[tuple(tally)]
                alphabet=3**(n-3)
            elif k=='quarter':
                # On every failed group, the available columns lie inside
                # at least one union of two kernels.
                missing=np.zeros(count,dtype=bool)
                for x,z in combinations_with_replacement(range(1,n),2):
                    p=[i-1 for i in range(1,n) if ((x&i).bit_count()*(z&i).bit_count())%2]
                    missing|=b[:,p].min(axis=1)>0
                trials=~missing
                alphabet=(1<<(n-2+idx+2))
            else:
                trials=np.count_nonzero(b,axis=1)<3
                alphabet=3**(n-2)+int(k=='shared')
            u=int(trials.sum())
            whole=alphabet**u << ((n-1)*(count-u)+y.size%n)
            need(rec['bits_ceil']==(whole-1).bit_length() and rec['successes']==u)


def audit(fit):
    with open('structures.json') as f:train=json.load(f)
    with open('rates.json') as f:res=json.load(f)
    need(res['selected']==train and res['elapsed_s']<3600 and res['rss']<6*2**30)
    for record,method in zip(train,FAMILIES,strict=True):
        marks=record['values']
        need(method==record['family'] and len(marks)==32)
        j=marks.index(max(marks))
        need(j==record['seed'] and hashlib.sha256(menu(method,j)).hexdigest()==record['graph'])
    if fit:
        inputs=np.concatenate([endpoints('train',p,q,128) for p,q in PROFILES])
        for item in train:
            for j,x in enumerate(item['values']):
                need(sum(lengths(item['family'],j,inputs)[1])==x)
    rows=res['measurements']
    for item,(p,q) in zip(rows,PROFILES,strict=True):
        y=endpoints('check',p,q,512)
        need(y.size==item['total']==item['binary'] and item['endpoints']==int(y.sum()))
        need((item['num'],item['den'])==(p,q) and item['available']==int(y[:,4:].sum()))
        a=int(y.sum())
        need(abs(item['volume']-a-(y.size-a)*math.log2(3))<1e-8)
        need(abs(item['balanced_free']-a%2-(y.size-(a+1)//2)*math.log2(3))<1e-8)
        roster=[]
        for k,r in zip(FAMILIES,train):
            pattern,l=lengths(k,r['seed'],y)
            saved=item['all'][k]
            need(pattern.hex()==saved['modes'] and sum(l)==saved['bits'])
            need(saved['pattern']==[pattern.count(i) for i in range(16)])
            need(saved['rate']==sum(l)/y.size)
            roster.append(l)
        need(sum(map(max,*roster[1:]))==item['strong_ordinary'])
        reference(item['local'],y)
        for k,values in item['local'].items():
            need(item['best'][k]==max(values,key=lambda f:f['bits_ceil']))
    gate=all(100*rec['all']['graph']['bits']>=bar*rec['total'] for rec,bar in zip(rows[2:],(118,105)))
    need(gate is res['authorize'])
    print('Selection scores recomputed',96 if fit else 0,'Assessment blocks',3*4*512,
          'Local rates',4*(3*13+4),'Open screen',gate)


if __name__=='__main__':audit('--fit' in sys.argv)
