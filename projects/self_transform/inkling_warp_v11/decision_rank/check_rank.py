"""Verify the saved witnesses without calling either search procedure."""
from functools import lru_cache
import hashlib
import math
from pathlib import Path
import os
import struct
import sys
import json

import numpy as np

N,D,P=512,2304,65521
SOURCE='d9c8f599890f08edcd0bd66bfce11271dc69a9ee105cbd506d802cf8a0345e6b'
PANEL='dda8f87e553305b6e52702f2e854149044360c9df5ba2fed80585e83ba3ba41c'
BASE='bc4292c5a0e42cf479f15dc118ccbe030d34d1fd642922c171f373c39fc30c1f'

def require(ok,why):
    if not ok:raise ValueError(why)

def sha(x):
    return hashlib.sha256(x).hexdigest()

def fitting(directory):
    raw=(directory/'runs'/'nearest.bin').read_bytes()
    require(sha(raw)==SOURCE,'training packet pin')
    packed=raw[64:-N]
    y=raw[-N:]
    x=np.frombuffer(packed,dtype='<f4').reshape(N,D)
    trace=(json.loads(t) for t in (directory/'trace.jsonl').read_text().splitlines())
    records=[t for t in trace if t['event']=='features' and t['part']=='fit' and not t['repeat']]
    require(len(records)==1 and sha(packed)==records[0]['sha'],'hidden states')
    panel=(directory/'panel.json').read_bytes()
    require(sha(panel)==PANEL and y==bytes(i[1] for i in json.loads(panel)['fit']),'class order')
    return x,y

@lru_cache(maxsize=1024)
def invert(n):
    return pow(n,P-2,P)

def residue(a):
    n,d=float(a).as_integer_ratio()
    return (n*invert(d))%P

def determinant(m):
    # Eliminate below each pivot only. Fold the modular inverses into
    # row multipliers, without changing the pivot row.
    a=m.astype(np.int64)
    v=1
    for i in range(len(a)):
        for j in range(i,len(a)):
            if a[j,i]:
                if i!=j:
                    a[[j,i]]=a[[i,j]]
                    v=-v
                break
        else:
            return 0
        v=v*int(a[i,i])%P
        coef=a[i+1:,i]*invert(int(a[i,i]))%P
        a[i+1:,i:]=(a[i+1:,i:]-coef[:,None]*a[i,i:])%P
    return v

def check_upper(x,y,record,inv_bytes):
    require(all(P%j for j in range(2,math.isqrt(P)+1)) and P==record['p'],'prime')
    require(record['source']==SOURCE and sha(x)==record['feature_sha']
            and sha(y)==record['labels'],'source')
    require(record['columns']==list(range(N)) and record['rank']==N and
            record['full_rank'] is True,'first minor')
    m=np.fromiter(map(residue,x[:,:N].flat),dtype='<u2',count=N*N).reshape(N,N)
    require(sha(m)==record['minor_sha'] and sha(inv_bytes)==record['inverse_sha'],'certificate pin')
    inv=np.frombuffer(inv_bytes,'<u2').reshape(N,N)
    require(inv.max()<P and (P-1)**2*N<2**53,'bounds')
    z=m.astype('float64')@inv.astype('float64')
    require(np.array_equal(z.astype('int64')%P,np.eye(N)),'inverse')
    d=determinant(m)
    require(d and d==record['determinant_mod_prime'],'determinant')
    return d

def check_lower(y,record):
    require(record['base']==BASE and record['source']==SOURCE,'lower pins')
    require(type(record['units'])==int and -282<=record['units']<=208,'scale')
    used=set()
    for t in record['triples']:
        rr=t['rows']
        require(len(rr)==3 and len(set(rr))==3 and not set(rr)&used and
                all(type(j)==int and 0<=j<N for j in rr),'disjoint')
        used.update(rr)
        require(t['labels']==[y[j] for j in rr] and len(set(t['labels']))==3,'class')
        require(len(t['scores'])==3,'triple size')
        for i,s in enumerate(t['scores']):
            require(len(s)==3 and all(type(v)==int for v in s) and
                    all(s[j]>s[i] for j in range(3) if j!=i),'strict comparisons')
    n=len(record['triples'])
    require(record['rank_ge_2']==bool(n) and record['ntriples']==n and record['upper_bound']==N-n,
            'reported counts')
    return n

def exact_factor(value,power):
    n,d=float(value).as_integer_ratio()
    require(1<<power>=d,'denominator')
    return n*((1<<power)//d)

def check_checkpoint(record,x,root):
    from independent import read_selected,ROWS
    words=read_selected(root)
    require(sha(words)==BASE and len(ROWS)==64,'checkpoint bytes')
    w=np.frombuffer(words,dtype='<u2').astype('<u4')
    w=(w<<16).view('<f4').reshape(64,D)
    weights=[[exact_factor(z,133) for z in row] for row in w]
    triples={row:(t['labels'],s) for t in record['triples'] for row,s in zip(t['rows'],t['scores'])}
    seal=hashlib.sha256()
    for i,row in enumerate(x):
        h=[exact_factor(z,149) for z in row]
        scores=[]
        for v in weights:
            value=sum(a*b for a,b in zip(h,v))
            q,rem=divmod(value,1<<(282+record['units']))
            require(not rem,'reported unit not exact')
            seal.update(q.to_bytes(32,'little',signed=True))
            scores.append(q)
        if i in triples:
            ids,sc=triples[i]
            require(sc==[scores[k] for k in ids],'exact original comparison')
    require(seal.hexdigest()==record['scores_digest'],'all 32,768 exact inner products')
    return seal.hexdigest()

def main(src,certs,checkpoint):
    x,y=fitting(src)
    up=json.loads((certs/'upper.json').read_text())
    det=check_upper(x,y,up,(certs/'inverse.u16').read_bytes())
    lo=json.loads((certs/'lower.json').read_text())
    n=check_lower(y,lo)
    out=dict(checked_training_rows=N,independent_columns=N,determinant_mod_65521=det,
             disjoint_triples=n,forced_errors_rank_one=n,rank_one_max_correct=N-n,
             required_real_rank=2 if n else None,strict_inequalities=6*n)
    if checkpoint:
        out['all_original_scores']=check_checkpoint(lo,x,Path(os.environ['MODEL']))
    print(json.dumps(out,indent=2))

if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:]==['--checkpoint'])
