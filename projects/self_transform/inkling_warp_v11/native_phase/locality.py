"""Additional explanation, after measurement. No gate changes."""
import gzip,hashlib,json
from pathlib import Path
from math import comb
from grade import TAGS,ROOTS,read,check
def limits(root):
    result={}
    for s in ROOTS:
        for t in TAGS:
            n=str(s)+'-'+t
            z=read(root/(n+'.json'))
            f=gzip.decompress((root/(n+'.jsonl.gz')).read_bytes())
            check(hashlib.sha256(f).hexdigest()==z['proof_sha'],'commitment')
            arr=[(q['row'],m) for q in map(json.loads,f.splitlines()) for m in q['m']]
            high=max([m for _,m in arr],default=1)
            check(z['stats']['peak_alias']==high,'max')
            k=0
            while comb(k,k//2)<high:k+=1
            result[n]=dict(peak=high,rows=[r for r,v in arr if v==high][:1],
                 least_bits=(high-1).bit_length(),with_histogram=k,
                 impossible={str(w):sum(m>2**w for r,m in arr) for w in (1,2,4,8,16)})
    return dict(capacity=result,counts={str(w):sum(v['peak']>2**w for v in result.values()) for w in (1,2,4,8,16)})
if __name__=='__main__':print(json.dumps(limits(Path('measured')),indent=2,sort_keys=True))
