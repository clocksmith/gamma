"""Exact maxima for different frozen signatures. All labels are used for bounds only."""
import json,sys
from pathlib import Path
from collections import Counter
from itertools import chain
from functools import lru_cache
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import score,judge_facts

def bound(edges):
    keys=sorted(set(chain.from_iterable(edges)))
    if len(keys)>16:raise ValueError('at most sixteen observed signatures')
    idx={k:i for i,k in enumerate(keys)}
    pairs=[(idx[x],idx[y]) for x,y in edges]
    incoming=[Counter(x for x,y in pairs if y==i) for i in range(len(keys))]
    def count_high(mask):
        return sum(1 for a,b in pairs if not ((mask>>a)&1) and ((mask>>b)&1))
    def count_ind(mask):
        return sum(1-((mask>>a)&1)+((mask>>b)&1) for a,b in pairs)
    @lru_cache(None)
    def order(mask):
        if not mask:return 0,()
        options=[]
        for i in range(len(keys)):
            if not (mask>>i)&1:continue
            rest=mask^(1<<i)
            subtotal,perm=order(rest)
            added=sum(w for j,w in incoming[i].items() if (rest>>j)&1)
            options.append((subtotal+added,perm+(i,)))
        return max(options)
    n=1<<len(keys)
    k,perm=order(n-1)
    c=max(range(n),key=count_high)
    a=max(range(n),key=count_ind)
    chosen=lambda mask:[name for j,name in enumerate(keys) if (mask>>j)&1]
    return dict(signatures=len(keys),identical=sum(x==y for x,y in pairs),
       ordered=k,order=[keys[i] for i in perm],complete=count_high(c),cut=chosen(c),
       correct=count_ind(a),positive=chosen(a),edges=edges)

def load():
    def data(path):
        rows=score.decode(Path(path).read_text())
        return {r['id']:r for r in rows},score.index_data(rows)[0]
    items,groups=data('../data.json')
    scene,other=data('../binding/data.json')
    raw=list(score.read_lines(Path('../facts/margins.jsonl')))
    facts={(r['id'],r['q']):r['margin']>0 for r in raw}
    assert len(raw)==len(facts)==416
    prior=score.decode(Path('../facts/verdict.json').read_text())['tasks']
    out={}
    for task in score.TASKS:
        n=judge_facts.NQ[task]
        def hard(uid):
            return tuple(facts[uid,i] for i in range(n))
        def val(uid):
            return ''.join('1' if x else '0' for x in hard(uid))
        def label(uid):
            return judge_facts.decision(task,hard(uid))
        pairs=list(groups[task,'val'].values())
        for pair in pairs:
            for k,uid in pair.items():
                truth=judge_facts.truth(task,items[uid]['cell'])
                assert judge_facts.decision(task,truth)==(k=='YES')
        def edges(records,feature):
            return [(feature(p['NO']),feature(p['YES'])) for p in records]
        s=bound(edges(pairs,val))
        done=sum(not label(p['NO']) and label(p['YES']) for p in pairs)
        assert done==prior[task]['hard']['complete_pairs']
        assert s['complete']>=done and s['correct']>=prior[task]['hard']['correct']
        s['written']=done
        s['gap']=[s['identical'],len(pairs)-s['identical']-s['ordered'],
                  s['ordered']-s['complete'],s['complete']-done]
        assert sum(s['gap'])==16-done and min(s['gap'])>=0
        out[task]={'facts':s}
        qs=list(other[task,'val'].values())
        features={}
        for i,p in enumerate(qs):
            neg,pos=[scene[p[label]]['text'].rsplit(' Decide for ',1) for label in ('NO','YES')]
            assert neg[0]==pos[0]
            names=[x[1][:-1] for x in (neg,pos)]
            assert names[0]!=names[1]
            roles=sorted(names,key=neg[0].index)
            for name,key in zip(names,['NO','YES'],strict=True):
                rank=str(roles.index(name))
                features[p[key]]=dict(name=name,position=rank,name_position=name+rank,
                                      report=str(i))
        assert len({scene[p['NO']]['text'].rsplit(' Decide for ',1)[0] for p in qs})==len(qs)
        for k in ('name','position','name_position','report'):
            out[task][k]=bound(edges(qs,lambda uid:features[uid][k]))
    return out
if __name__=='__main__':print(json.dumps(load(),sort_keys=True,indent=2))
