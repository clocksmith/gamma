"""A lower bound from parity on every touched column, and a separate spectral test."""
from __future__ import annotations
import numpy as np
import sys,json,os,hashlib
from pathlib import Path
import matrix_rank as mr
from handoff import need
from check_minor import check
import real_sites
import group_ops as op

SELECT=np.array([j for j in range(3072) if j%384<256])


def scalar(bits):
    rows=np.packbits(bits,axis=1,bitorder='little')
    piv={}
    for v in rows:
        b=int.from_bytes(v.tobytes(),'little')
        while b:
            j=b.bit_length()-1
            if j in piv:b^=piv[j]
            else:
                piv[j]=b
                break
    return len(piv)


def transpose(bits):
    a=np.packbits(bits.T,axis=1,bitorder='big')
    rank=0
    for j in range(bits.shape[0]):
        z=a[rank:,j//8]&(128>>(j%8))
        rows=np.flatnonzero(z)+rank
        if not rows.size:continue
        pivot=rows[0]
        if rows.size>1:
            s=slice(j//8,None)
            a[rows[1:],s]^=a[pivot,s]
        if pivot!=rank:a[pivot]=a[rank]
        rank+=1
        if rank==len(a):break
    return rank


def report(x,y):
    d=mr.image(x,y)
    need(np.all(d.reshape((2304,8,384))[:,:,256:]==0),'third sibling changed')
    vals=d[:,SELECT]
    u=(vals&1).astype('u1')
    n=scalar(u)
    need(n==transpose(u),'binary elimination')
    m=d[:128,:128]
    cert=mr.pivot(m)
    need(check(m,cert)==cert['rank'],'minor')
    delta=mr.spectrum(vals)
    total=float(np.sum(x.astype('f8')**2))
    return dict(rank_lo=max(n,cert['rank']),parity=n,rank_hi=len(SELECT),
                parity_sha=hashlib.sha256(np.packbits(u).tobytes()).hexdigest(),minor=cert,
                spectrum=delta,relative=(delta['energy']/total)**.5/op.old.GRID,
                moves=int(np.count_nonzero(d)))


def main():
    need(len(sys.argv)==2,'real_sites.json or directory')
    root=Path(sys.argv[1])
    matrices=real_sites.domain()
    initial={k:x.copy() for k,x in matrices.items()}  # offline only
    rt=op.Runtime(matrices,os.environ['LIFT'])
    if root.is_dir():
        jobs=[(p.name,p.read_bytes(),None) for p in sorted(root.glob('*.gs12'))]
    else:
        info=json.loads(root.read_bytes())
        jobs=[(str(q['axis'])+'-'+str(q['mode']),real_sites.make(0,q['axis'],q['mode'])[0],q['sha'])
              for q in info['proof']]
    need(len(jobs)>0,'programs')
    results=[]
    for label,packet,digest in jobs:
        s=rt.move([packet])
        need(not digest or digest==s['states'],'matrix identity')
        weights={k:report(initial[k],v) for k,v in matrices.items()}
        need(all(weights[k]['moves']==s['counts'][k][3] for k in matrices),'word count')
        need(rt.move([])['states']==rt.root,'restore')
        results.append(dict(label=label,states=s['states'],weights=weights,packet=op.sha(packet).hex()))
        print(label,[weights[k]['parity'] for k in matrices],file=sys.stderr,flush=True)
    print(json.dumps(results,sort_keys=True,allow_nan=False,separators=(',',':')))


if __name__=='__main__':main()
