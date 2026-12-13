"""Bind actual group endpoints to the immutable control predictions and standard scorer."""
from pathlib import Path
from collections import Counter
import json,sys
import score_duel as judge
from batches import GROUPS,ARMS

def load(path):return list(judge.read_lines(Path(path)))
def merge(group,root,controls):
    folder=root/group
    raw=load(folder/'results.jsonl')
    returned={r['id']:r['margin'] for r in raw if r['arm']=='q16'}
    exact={r['id']:r['margin'] for r in controls if r['arm']=='q16' and r['group']==group}
    assert len(exact)==32 and returned==exact,'stored Q16 prediction mismatch'
    assert Counter(r['arm'] for r in raw)==Counter(dict(q16=32,svd_lora=32,plain_lora=32))
    assert all(r['group']==group for r in raw)
    return load(folder/'fits.jsonl'),[r for r in raw if r['arm'] in ARMS]
def write(root,out):
    controls=load('controls.jsonl')
    fits=[];scores=list(controls)
    for group in GROUPS:
        f,r=merge(group,root,controls)
        fits.extend(f)
        scores.extend(r)
    judge.evaluate(judge.decode(Path('manifest.json').read_text()),fits,scores)
    for name,records in [('fits',fits),('results',scores)]:
        with (out/(name+'.jsonl')).open('x') as fp:
            for r in records:print(json.dumps(r,allow_nan=False),file=fp)
if __name__=='__main__':write(Path(sys.argv[1]),Path(sys.argv[2]))
