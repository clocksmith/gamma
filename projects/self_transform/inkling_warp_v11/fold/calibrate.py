"""Only the declared 64 rows are read. Compute prior and residual norms without keeping their values."""
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import numpy as np

from foldcode import (IDS,BANK,D,K,STEP,SHIFT,fold,unfold,digest,encode,decode,change)
from bound import bounds,check

MANIFEST='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'


def read(directory):
    raw=(directory/'manifest.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==MANIFEST
    meta=json.loads(raw)
    desc=meta['tensors']['lm_head.weight']
    assert desc['shape']==[200058,D] and desc['dtype']=='BF16'
    arr=np.empty((K,D),'<u2')
    offset=0
    got=0
    for s in desc.get('spans',[desc]):
        shard=meta['shards'][s.get('shardIndex',s.get('shard'))]['filename']
        with (directory/shard).open('rb') as fp:
            for i,r in enumerate(IDS):
                start=r*2*D
                left=max(start,offset)
                right=min(start+2*D,offset+s['size'])
                if left<right:
                    fp.seek(s['offset']+left-offset)
                    n=fp.readinto(memoryview(arr[i]).cast('B')[left-start:right-start])
                    assert n==right-left
                    got+=n
        offset+=s['size']
    assert offset==desc['size']==200058*D*2 and got==arr.nbytes
    return arr


def bf_numerator(raw):
    # BF16 lattice unit is 2^-133, including subnormals.
    sign=1 if raw<32768 else -1
    m=raw&127
    e=(raw>>7)&255
    if e==255:
        raise ValueError('nonfinite')
    return sign*(m if not e else ((128+m)<<(e-1)))


def moments(words):
    base=deviation=0
    lowest,highest=32767,-32768
    for col in range(D):
        a=[bf_numerator(x) for x in words[:,col].tolist()]
        q=fold(words[:,col]).tolist()
        lowest=min(lowest,min(q))
        highest=max(highest,max(q))
        base+=K*sum(x*x for x in a)-sum(a)**2
        deviation+=K*sum(x*x for x in q)-sum(q)**2
    return base,deviation,lowest,highest


def witness():
    c=np.ones((1,1),np.int32)
    while len(c)<K:
        c=np.block([[c,c],[c,-c]])
    target=np.tile(c,D//K)
    assert np.array_equal(target@target.T,D*np.eye(K))
    index={tuple(b):j for j,b in enumerate(BANK)}
    codes=np.asarray([index[tuple(z)] for z in target.reshape(-1,8)],dtype=np.uint8).reshape(K,D//8)
    return target,codes


def diagnostics(words,target):
    w=(words.astype('<u4')<<16).view('<f4').astype(np.float64)
    delta=target/16-w
    cov=delta-delta.mean(0)
    s=np.linalg.svd(cov,compute_uv=False)
    del w,delta,cov
    return {str(r):float(np.linalg.norm(s[r:])/(D*63/256)**.5) for r in (0,1,4,8,15,16,32,48,63)}


def reference(initial,target):
    # Independent scalar formula, no packed table or production fold/unfold helper.
    h=hashlib.sha256()
    for row,signs in zip(initial,target,strict=True):
        for bits,sgn in zip(row.tolist(),signs.tolist(),strict=True):
            neg,mag=divmod(bits,32768)
            z=2*mag+neg-30720
            if z>=32768:
                z-=65536
            h.update((z+8192*sgn).to_bytes(2,byteorder='little',signed=True))
    return h.hexdigest()


def measure(words):
    all_words=np.arange(65536,dtype=np.uint16)
    folded=fold(all_words)
    assert (np.array_equal(unfold(folded),all_words) and len(np.unique(folded))==65536)
    target,indices=witness()
    first=digest(words)
    base,diff,lo,hi=moments(words)
    y=bounds(Fraction(base,64*2**266),Fraction(diff,64*2**(2*SHIFT)))
    result=dict(initial=first,actual_bytes=words.nbytes,span=[lo,hi],
                all_actions_supported=lo-2*STEP>=-32768 and hi+2*STEP<=32767,
                exact=dict(base_num=str(base),deviation_num=str(diff)),bounds=y,
                diagnostic_best_relative_error=diagnostics(words,target),
                alphabet_size=len(BANK),dictionary_bytes=BANK.nbytes,word_parity=len(folded))
    packet=encode(first,indices)
    result.update(packet_bytes=len(packet),packet_sha=hashlib.sha256(packet).hexdigest(),
                  reference=reference(words,target))
    assert np.array_equal(BANK[decode(first,packet)].reshape(K,D),target)
    for bad in (packet[:-1],packet[:64]+bytes(len(packet)-64)):
        try:
            change(words,first,bad,first)
        except ValueError:
            assert digest(words)==first
        else:
            raise RuntimeError('invalid packet accepted')
    result['active']=change(words,first,packet,first)
    result['inverse']=change(words,first,packet,result['active']['sha'],undo=True)
    check(result)
    return result


if __name__=='__main__':
    result=measure(read(Path(os.environ['MODEL'])))
    print(json.dumps(result,indent=2,sort_keys=True))
