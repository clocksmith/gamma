"""Extract only the frozen final norm and six output rows from local Inkling."""
from pathlib import Path
import json,sys
from hashlib import sha256

def extract(root):
    manifest=(root/'manifest.json').read_bytes()
    assert sha256(manifest).hexdigest()=='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'
    m=json.loads(manifest)
    def read(name,row):
        t=m['tensors'][name]
        assert t['shape'][-1]==2304 and t['dtype']=='BF16'
        spans=t['spans'] if 'spans' in t else [dict(shardIndex=t['shard'],offset=t['offset'],size=t['size'])]
        begin=row*4608
        result=b''
        for section in spans:
            size=section['size']
            if begin>=size:
                begin-=size
                continue
            entry=m['shards'][section['shardIndex']]
            file=root/entry['filename']
            assert file.parent==root and file.stat().st_size==entry['size']
            n=min(4608-len(result),size-begin)
            with file.open('rb')as f:
                f.seek(section['offset']+begin)
                x=f.read(n)
                assert len(x)==n
            result+=x
            if len(result)==4608:return result
            begin=0
        raise ValueError('truncated output')
    # No, Yes, None, A, B, Both in the native choice grammar.
    rows=[150166,155156,150830,149897,149939,158688]
    data=read('model.norm.weight',0)+b''.join(read('lm_head.weight',row) for row in rows)
    assert sha256(data[:3*4608]).hexdigest()=='38afa231a4b28ac07e0942c6c9b51da12ad6178cad83a9226ec7b7f720cdf593'
    return data

if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    sys.stdout.buffer.write(extract(Path(sys.argv[1])))
