"""Second implementation for side bits. Reuse the independent reader; no C calls.
Start at the known source and look for aliasing neighbors, unlike the decoder.
"""
import os
import verify_matrices as v
from pathlib import Path
import hashlib,json,math,numpy as np
def check():
    root=Path(os.environ['MODEL'])
    meta=json.loads((root/'manifest.json').read_text())
    ab=np.arange(65536,dtype='<u2')
    # Construct the source alphabet by converting BF16 magnitudes via float32.
    with np.errstate(over='ignore',invalid='ignore'):
        f=(ab.astype('<u4')<<16).view('<f4').astype('<f2')
    mag=np.unique(f[np.isfinite(f)].view('<u2')&32767)
    words=np.r_[32768|mag[::-1],mag].astype('<u2')
    assert len(words)==8704
    alphabet=v.to_double(words)
    ids=np.full(65536,-1,dtype=np.int32)
    ids[words]=np.arange(len(words))
    out=[]
    data={(r['task'],r['site']):r for r in json.loads(Path('side.json').read_text())['rows']}
    for site in v.SITES:
        for task in v.TASKS:
            a,b=v.load_factors(Path(task+'.f32'),v.ROWS,v.COLS)[site]
            digest=hashlib.sha256()
            stream=[]
            counts=[]
            snap=0
            i=0
            for piece in v.tensor_tiles(root,meta,site,v.ROWS,v.COLS,16):
                x=v.source_words(np.frombuffer(piece,dtype='<u2').reshape(-1,v.COLS))
                j=i+x.shape[0]
                d=v.dense_delta(a,b[i:j])
                i=j
                u=ids[x]
                assert np.all((u>0)&(u<len(words)-1)) and np.all(d!=0)
                merged=v.to_half(alphabet[u]+d)
                digest.update(merged.tobytes())
                near=(v.to_half(alphabet[u-1]+d)==merged)|(v.to_half(alphabet[u+1]+d)==merged)
                for k,t,y in zip(u[near],d[near],merged[near],strict=True):
                    # Enumerate every possible source for the rare ambiguous entries.
                    alternatives=np.flatnonzero(v.to_half(alphabet+t)==y)
                    count=len(alternatives)
                    assert count>=2 and k in alternatives
                    idx=int(np.nonzero(alternatives==k)[0][0])
                    stream.extend((idx>>bb)&1 for bb in range((count-1).bit_length()))
                    counts.append(count)
                residual=v.to_double(merged)-d
                hi=np.searchsorted(alphabet,residual,side='left').clip(1,len(words)-1)
                lo=hi-1
                # Resolve a zero magnitude by the sign of the residual.
                near_id=np.where(residual-alphabet[lo]<=alphabet[hi]-residual,lo,hi)
                near_id=np.where(alphabet[near_id]==0,4352-np.signbit(residual).astype(np.int32),near_id)
                snap+=int((near_id!=u).sum())
            row=data[task,site]
            assert i==v.ROWS
            assert digest.hexdigest()==row['ordinary_sha']
            assert len(counts)==row['ambiguous'] and max(counts,default=1)==row['largest_run']
            assert len(stream)==row['bits']
            assert hashlib.sha256(np.packbits(stream,bitorder='little').tobytes()).hexdigest()==row['stream_sha']
            assert snap==row['snap_errors'],(snap,row['snap_errors'])
            out.append(dict(task=task,site=site,snap_errors=snap,bits=len(stream),ordinary_sha=digest.hexdigest()))
    return out
if __name__=='__main__':print(json.dumps(check(),indent=2))
