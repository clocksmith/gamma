"""Fixed text controls. No validation pairs or labels enter training."""
import json,re,math
from pathlib import Path
from collections import Counter
import numpy as np

def features(x):
    text=' '.join(x.lower().split())
    words=re.findall(r"[a-z']+",text)
    chars={('c',text[i:i+j]) for j in (3,4,5) for i in range(len(text)-j+1)}
    tokens={('w',*words[i:i+j]) for j in (1,2) for i in range(len(words)-j+1)}
    return chars|tokens

def vectors(train,query):
    freq=Counter(w for x in train for w in features(x))
    voc=sorted(freq)
    weight={w:1+math.log((len(train)+1)/(1+freq[w])) for w in voc}
    def transform(sentences):
        rows=[]
        for s in sentences:
            terms=features(s)
            r=np.array([weight[w] if w in terms else 0. for w in voc])
            rows.append(r/max(1e-12,np.linalg.norm(r)))
        return np.stack(rows)
    return transform(train),transform(query)

def ridge(x,y):
    return x.T@np.linalg.solve(x@x.T+np.eye(len(x)),y)

def predict(fit,texts):
    x,z=vectors([r['text'] for r in fit],texts)
    y=np.array([1. if r['gold']=='YES' else -1. for r in fit])
    pos={r['pair']:i for i,r in enumerate(fit) if y[i]>0}
    neg={r['pair']:i for i,r in enumerate(fit) if y[i]<0}
    diff=np.stack([x[pos[i]]-x[neg[i]] for i in sorted(pos)])
    return dict(ridge=z@ridge(x,y),contrast=(z-x.mean(0))@ridge(diff,np.ones(len(diff))))

def main():
    cases=json.loads(Path('data.json').read_text())
    for task in sorted(set(r['task'] for r in cases)):
        fit=[r for r in cases if r['task']==task and r['split']=='fit']
        val=[r for r in cases if r['task']==task and r['split']=='val']
        arms=predict(fit,[r['text'] for r in val])
        for name,ms in arms.items():
            for r,m in zip(val,ms):
                print(json.dumps(dict(id=r['id'],arm=name,margin=round(float(m),10)),allow_nan=False))
if __name__=='__main__':main()
