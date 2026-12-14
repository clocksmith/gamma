"""Check the captured input manifest without loading a network or a tensor library."""
from pathlib import Path
from identity import read
import json,sys,hashlib

def check(ok,msg):
    if not ok:raise ValueError(msg)
def audit(root,identity,cache=None):
    end=read(root/'complete.json')
    check(end['final']==identity['base'] and end['elapsed_s']>0,'state')
    groups=[5,11,12,15,17,11,12,15,17,11,12,15,17,21,23]
    hashes=[]
    n=0
    for i in range(10):
        r=read(root/f'{i:02d}.json')
        check(r['index']==i and set(r['panels'])=={'common','shift'},'cases')
        for p,rec in r['panels'].items():
            pair=rec['tap']
            check(pair['calls']==groups and pair['shape']==[15,16,3072] and pair['size']==15*16*3072*4,'arrays')
            check(rec['uses']==352 and rec['overlaid']==[0,44,192,192,192,192,240,352,240,240][i],'coverage')
            if str(i) in identity[p]:
                check(rec['logits']==identity[p][str(i)],'prior digest')
                n+=1
            if cache:
                f=cache/f'{i:02d}.{p}.f32'
                check(hashlib.sha256(f.read_bytes()).hexdigest()==pair['sha'],'capture integrity')
            hashes.append(pair['sha'])
    check(n==12 and len(set(hashes))==20,'checks')
    return dict(digest_replays=n,batches=len(hashes),total_bytes=len(hashes)*15*16*3072*4,
                distinct_tensors=len(set(hashes)),weight_root=end['final'])
if __name__=='__main__':
    print(json.dumps(audit(Path('checks'),read('identity.json'),Path('cache') if '--local' in sys.argv else None),indent=2))
