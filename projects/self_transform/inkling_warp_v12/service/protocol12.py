"""Frozen order, prompts and controls which use no learned weight change."""
from __future__ import annotations
import collections, math, re
from source12 import RULE, TASKS, label, digest, pin, need, form

def groups(rows,epoch):
    def queue(y):
        return sorted((r for r in rows if r.y==y),
            key=lambda r:digest(('IW12/batch/%d/%s'%(epoch,pin(r.ids))).encode()))
    a,b=queue(0),queue(1)
    need(len(a)==len(b)==32 and len(rows)==64,'class coverage')
    return [sum(([x,y] for x,y in zip(a[i:i+4],b[i:i+4],strict=True)),[]) for i in range(0,32,4)]


def contexts(data,tok):
    lines=[]
    index=[]
    for task in TASKS:
        for bit in range(2):
            pick=sorted([q for q in data[task] if q.y==bit],
                        key=lambda q:(len(q.ids),q.idx))[:2]
            letters=' or '.join('ABCD'[z] for z in range(4) if label(z,task)==bit)
            for q in pick:
                index.append(q.idx)
                lines.append('Request: '+q.text+'\nPossible answers: '+letters+'\n')
    text=RULE+''.join(lines)
    need(len(set(index))==8,'demonstrations')
    n=len(tok.encode(text,add_special_tokens=False).ids)
    return dict(rule=RULE,shots=text),dict(ids=index,utf8=len(text.encode()),tokens=n)


def logistic(s):
    hi=max(s)
    return hi+math.log(math.fsum(math.exp(z-hi) for z in s))


def odds(z,task):
    return sum(sign*logistic([a for i,a in enumerate(z) if label(i,task)==k])
               for k,sign in ((0,-1),(1,1)))


def threshold(scores,ys):
    # Score > cut. Among equal fits use the gap midpoint nearest zero.
    x=sorted(set(scores))
    ts=[x[0]-1,0.,x[-1]+1]+[(a+b)/2 for a,b in zip(x,x[1:])]
    return min(ts,key=lambda t:(sum((s>t)!=y for s,y in zip(scores,ys,strict=True)),abs(t),t))


def grams(text):
    s=' '+' '.join(re.findall(r'\w+',text.lower()))+' '
    bag=collections.Counter(s[i:i+3] for i in range(len(s)-2))
    norm=math.sqrt(sum(x*x for x in bag.values()))
    return {g:n/norm for g,n in bag.items()}


def rule(text):
    s=text.casefold()
    channel=int(bool(re.search(r'\b(cash|wire|atm|bank transfer|transfer\w*|recipient|withdr\w*|beneficiary)\b',s)))
    state=int(bool(re.search(r'\b(fail\w*|reject\w*|declin\w*|unsuccessful|refus\w*|denied|deny|cancel\w*|not accept\w*|blocked|revers\w*|turned down|bounced|wrong|error|didn.t work|unable|can.t|couldn.t)\b',s)))
    return 2*channel+state


def controls(data,pred,features):
    """Two independent training calls on single-bit labels. z=2*channel+state for joint readout."""
    import torch as t
    import torch.nn.functional as F
    from time import perf_counter as clock
    outputs={}
    detail={}
    blobs={}
    dev=data['dev']
    for task in TASKS:
        rows=data[task]
        truth=[r.y for r in rows]
        y=t.tensor(truth,dtype=t.float64)
        z=lambda name:[odds(q,task) for q in pred[name]['scores']]
        start=clock()
        cut=threshold(z(task),truth)
        ends=[int(v>cut) for v in z('dev')]
        elapsed=clock()-start
        begin=clock()
        rows3=[grams(q.text) for q in rows]
        nearest=[]
        for q in dev:
            u=grams(q.text)
            d=[math.fsum(v*b.get(k,0.) for k,v in u.items()) for b in rows3]
            nearest.append(truth[d.index(max(d))])
        lex_s=clock()-begin
        train_bytes=sum(len(r.text.encode())+3 for r in rows)
        begin=clock()
        x=F.normalize(features[task].double())
        # Fit an unpenalized intercept. The labels are balanced.
        mean=x.mean(0)
        a=x-mean
        ridge=.01
        w=a.T@t.linalg.solve(a@a.T+ridge*t.eye(len(a),dtype=a.dtype),2*y-1)
        weights=t.cat([w,(-mean@w)[None]]).float().contiguous()
        raw=weights.numpy().astype('<f4').tobytes()
        blobs[task]=raw
        score=F.normalize(features['dev'])@weights[:-1]+weights[-1]
        ridge_s=clock()-begin
        detail[task]=dict(cut=cut,intercept_s=elapsed,lex_s=lex_s,lex_bytes=train_bytes,
                          ridge=ridge,ridge_s=ridge_s,ridge_sha=digest(raw),ridge_bytes=len(raw),
                          ridge_scores=score.tolist(),dev_odds=z('dev'))
        outputs[task]={'frequency':[int(sum(truth)>len(y)//2)]*len(dev),
                 'odds':ends,'trigram':nearest,'ridge':(score>0).long().tolist()}
    out={k:[2*c+s for c,s in zip(v,outputs['state'][k],strict=True)]
         for k,v in outputs['channel'].items()}
    out['words']=[rule(q.text) for q in dev]
    return dict(guesses=out,details=detail,cut_bytes=16),blobs
