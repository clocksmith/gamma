"""Estimate a reversible model's lookahead opportunity without guessing any answer."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from orders import orders

# Bytes transferred for one complete row, by outer visit.
SIZE=[4478976]*8+[8211456]*4
MODE=('decay','freq','recent','pair','token','previous','prelude','oracle')
QUOTA=4
WINDOW=32


def digest(row):
    return sha256(json.dumps(row,separators=(',',':')).encode()).hexdigest()


def history(choices):
    out=[]
    for i in range(0,len(choices),12):
        chunks=choices[i:i+12]
        assert len(chunks)==12 and len(set(map(len,chunks)))==1
        out.extend(tuple(c[k:k+8] for c in chunks) for k in range(0,len(chunks[0]),8))
    return out


def similarity(a,b):
    return sum(len(set(x).intersection(y)) for x,y in zip(a,b,strict=True))


def ranking(features,tokens,x,cur):
    # Only completed past activations, known input token and this token's prelude.
    assert len(features)==len(tokens)<=WINDOW and len(x)==6
    age=range(1,len(features)+1)
    ordinary=[.5**(i/4) for i in age]
    pre=[similarity(y[:6],x) for y in features]
    token=[int(cur==v) for v in tokens]
    previous=[similarity(features[0],y) for y in features[1:]]+[0]
    pair=[v*int(u==tokens[0]) for v,u in zip(token,tokens[1:])]+[0]
    nearest=[0.0]*len(features)
    for k in sorted(range(len(features)),key=lambda a:-pre[a])[:3]:
        nearest[k]=1.
    return dict(decay=ordinary,freq=[1.]*len(features),recent=[float(i<=8) for i in age],
        pair=pair,token=token,
        previous=[2**((v-max(previous))/3) for v in previous],prelude=nearest)


def predict(history,tokens,x,token):
    coeff=ranking(history,tokens,x,token)
    for j in range(6,12):
        recent=set(history[0][j])|set(history[1][j])
        # All rules guess only rows seen in the same layer within the window.
        votes={}
        for i,row in enumerate(history):
            for e in row[j]:
                if e not in recent:
                    votes.setdefault(e,[]).append(i)
        def rank(e):
            return (sum(w[i] for i in votes[e]),sum(coeff['decay'][i] for i in votes[e]),-e)
        guesses={}
        for mode,w in coeff.items():
            guesses[mode]=sorted(votes,key=rank,reverse=True)[:QUOTA]
        yield j,recent,guesses


def trial(trace,ids,n):
    assert len(trace)==len(ids)>=n>=2
    scores=Counter(dict.fromkeys((*MODE,'total','cold','sent','tail'),0))
    for t in range(n,len(trace)):
        # Nothing beyond the prelude is passed in before prediction.
        h=trace[max(0,t-WINDOW):t][::-1]
        toks=ids[max(0,t-WINDOW):t][::-1]
        guesses=list(predict(h,toks,trace[t][:6],ids[t]))
        for j in range(12):
            upcoming=set(trace[t][j])
            assert len(upcoming)==8
            missing=upcoming.difference(h[0][j],h[1][j])
            b=SIZE[j]
            scores['total']+=8*b
            scores['cold']+=len(missing)*b
            if j<6:
                continue
            k,hot,plan=guesses[j-6]
            assert k==j and missing==upcoming-hot
            scores['tail']+=len(missing)*b
            scores['oracle']+=b*min(len(missing),QUOTA)
            for method,v in plan.items():
                assert len(set(v))==len(v)<=QUOTA and not set(v)&hot
                scores[method]+=b*len(missing.intersection(v))
            sizes={len(x) for x in plan.values()}
            assert len(sizes)==1
            scores['sent']+=b*sizes.pop()
    return dict(scores)


def replay(folder):
    inp=json.loads((folder/'inputs.json').read_bytes())
    events=list(map(json.loads,(folder/'events.jsonl').read_bytes().splitlines()))
    out=[]
    for arm in ('fresh','timed','shots'):
        sources=inp['examples' if arm=='shots' else 'cases']
        items=json.loads((folder/(arm+'.generated')).read_bytes())
        logs=[r for r in events if r.get('arm')==arm and r.get('kind')=='code']
        assert len(logs)==16
        for x,y,e in zip(sources,items,logs,strict=True):
            assert x['case']==y['case']==e['case']
            assert e['prompt']==digest(x['ids']) and e['choices']==digest(y['ids'])
            u=orders(folder,e)
            h=history(u)
            ids=x['ids']+y['ids'][:-1]
            assert len(h)==len(ids)
            assert len(y['ids'])==1 or all(len(z)==8 for z in u[-12*(len(y['ids'])-1):])
            out.append(dict(arm=arm,order=e['page']['orders'],calls=len(y['ids'])-1,
                            **trial(h,ids,len(x['ids']))))
    print(json.dumps(out,sort_keys=True,indent=1))


if __name__=='__main__':
    replay(Path(sys.argv[1]))
