"""Replay one-owner greedy drafts. The predictor has no target token or future route."""
from collections import Counter
import json
import sys
from pathlib import Path
from forecast import history,digest
from orders import orders

RULES=('local','suffix','many','vote','route')
# Relative device prices for a whole block. Equal treats 1, 2, 3 inputs identically.
# Middle charges half simple cost per extra position. Serial charges full cost.
PRICES=((4,4,4),(4,6,8),(4,8,12))


def suffixes(tokens,i,limit):
    return tuple(tokens[max(0,i+1-limit):i+1])


def propose(table,signature,text,mode):
    # Each record is (known current token, signature producing it, up to 8 prior IDs,
    # then at most two already observed outcomes). Empty outcomes aren't used.
    assert len(signature)==12 and all(len(x)==8 for x in signature)
    recent=table[-(3200 if mode=='many' else 128):]
    if mode=='local':
        recent=recent[-(len(text)-1):] if len(text)>1 else []
    same=[q for q in recent if q[0]==text[-1]]
    if not same:
        return ()
    end=tuple(text[-8:])
    for n in range(len(end),1,-1):
        group=[q for q in same if q[2][-n:]==end[-n:]]
        if group:
            same=group
            break
    if mode in ('local','suffix','many'):
        return same[-1][3]
    if mode=='vote':
        return Counter(q[3] for q in reversed(same)).most_common(1)[0][0]
    assert mode=='route'
    # Reorder candidates only within the strongest token suffix.
    def affinity(q):
        return sum(len(a&b) for a,b in zip(signature,q[1],strict=True))
    return max(reversed(same),key=affinity)[3]


def simulate(prev,signals,ids,mode):
    # A prefill supplies the first token. Each next call can add at most three.
    assert len(signals)==len(ids)>0
    src=list(prev)
    widths=[0]*3
    replay=[0]*3
    tries=hits=0
    cursor=0
    while cursor<len(ids)-1:
        proposal=propose(src,signals[cursor],ids[:cursor+1],mode)
        # Do not use remaining true length to restrict the draft.
        d=proposal[:max(0,96-cursor-2)]
        attempts=0
        for i,tok in enumerate(d,1):
            if cursor+i>=len(ids) or ids[cursor+i]!=tok:
                break
            attempts+=1
        consumed=min(len(ids)-cursor-1,1+attempts)
        widths[len(d)]+=1
        tries+=len(d)
        hits+=attempts
        if consumed<1+len(d):
            replay[consumed-1]+=1
        cursor+=consumed
        # Recompute history through this step only. A prior suffix ending one
        # token before the decision may now supply exactly one answer.
        src=list(prev)+observations(ids[:cursor+1],signals[:cursor+1])
    assert cursor==len(ids)-1
    return dict(blocks=widths,again=replay,attempts=tries,matched=hits)


def observations(ids,signals):
    return [(ids[i],signals[i],suffixes(ids,i,8),tuple(ids[i+1:i+3])) for i in range(len(ids)-1)]


def replay(folder):
    inp=json.loads((folder/'inputs.json').read_bytes())
    events=list(map(json.loads,(folder/'events.jsonl').read_bytes().splitlines()))
    assert events[-1]['event']=='complete'
    for arm in ('fresh','timed','shots'):
        xs=inp['examples' if arm=='shots' else 'cases']
        ys=json.loads((folder/(arm+'.generated')).read_bytes())
        traces=[q for q in events if q.get('kind')=='code' and q['arm']==arm]
        assert len(xs)==len(ys)==len(traces)==16
        prev=[]
        for j,(x,y,q) in enumerate(zip(xs,ys,traces,strict=True)):
            ids=y['ids']
            assert x['case']==y['case']==q['case']
            assert q['choices']==digest(ids) and q['prompt']==digest(x['ids'])
            signals=history(orders(folder,q))[len(x['ids'])-1:]
            assert 1<=len(signals)==len(ids)==q['count']<=96
            signals=[tuple(frozenset(v) for v in s) for s in signals]
            result={r:simulate(prev,signals,ids,r) for r in RULES}
            print(json.dumps(dict(arm=arm,index=j,answers=q['choices'],order=q['page']['orders'],
                                  count=len(ids),costs=result),sort_keys=True))
            prev+=observations(ids,signals)


if __name__=='__main__':
    replay(Path(sys.argv[1]))
