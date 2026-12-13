"""Measure transport on existing FIT prompts. No model call or learned core."""
from cp01_codec import *
from pathlib import Path
import json,sys
def measure(records):
    out={}
    for name,(seqs,labels) in records.items():
        # Real prompt IDs, placeholder binding and signed payload. No specialist fitting.
        args=seqs,labels,(146946,145914),list(range(32)),list(range(8)),bytes(32)
        chunks,mid=share(seqs)
        for i in range(0,8,2):
            ends,rest=share(mid[i:i+2])
            chunks.extend(ends+rest)
        tokens=sum(chunks,[])
        sizes={'tokens':len(tokens)}
        for mode in [False,True]:
            size=163+len(stream(tokens,mode))
            sizes['backref' if mode else 'raw']=size
            if size<=512:
                blob=encode(*args,mode)
                assert len(blob)==size and decode(blob,args[-1])[:-1]==args
            else:
                try:encode(*args,mode)
                except ValueError:pass
                else:raise AssertionError
        out[name]=sizes
    return out
if __name__=='__main__':
    print(json.dumps(measure(json.loads(Path('ids.json').read_text())),indent=2))
