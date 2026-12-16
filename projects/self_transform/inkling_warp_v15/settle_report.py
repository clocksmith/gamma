"""Can a signal before the tail rank which positions can afford a narrower mixture?"""
from hashlib import sha256
import json
from math import isfinite
from random import Random
import sys
from recount import RAW,base,digest,logits
from width_plan import BASE


def samples(rows):
    out=[]
    for row in rows:
        n=row['positions']
        assert len(row['ok'])==len(row['regret'])==3
        assert all(len(q)==n for q in row['ok']+row['regret'])
        for j in range(n):
            risk={w:(1-row['ok'][k][j],row['regret'][k][j]) for k,w in enumerate((2,4,6))}
            risk[8]=(0,0.)
            assert all(f in (0,1) and isfinite(d) and d>=0 and (f or d==0) for f,d in risk.values())
            features={k:row[k][j] for k in ('overlap','gain','earlier','gap','cosine','previous')}
            assert all(map(isfinite,features.values()))
            assert features['gain']==features['overlap']-features['earlier']
            assert 0<=features['overlap']<=96 and 0<=features['earlier']<=96
            assert abs(features['cosine'])<=1.00001 and min(features['previous'],features['gap'])>=0
            if 'language' in row:
                features['language']=row['language'][j]
            features['early']=-j
            features['tie']=sha256(f"151970/{row['index']}/{j}".encode()).hexdigest()
            features['oracle']=(-risk[2][0],-risk[2][1])
            out.append((features,risk))
    return out


def score(data,policy):
    assert len(data)==len(policy)
    v=[r[w] for w,(_,r) in zip(policy,data,strict=True)]
    return sum(a for a,_ in v),sum(b for _,b in v)


def evaluate(rows):
    pool=samples(rows)
    n=len(pool)
    k=(2*n+2)//3
    yield from ((f'fixed {i}',i,score(pool,[i]*n)) for i in (8,6,4,2))
    def choose(ix):
        narrow=set(ix[:k])
        return score(pool,[2 if i in narrow else 8 for i in range(n)])
    mean=(8*n-6*k)/n
    for name in ('overlap','earlier','gain','cosine','gap','language','previous','early','oracle'):
        if name not in pool[0][0]:continue
        ids=sorted(range(n),key=lambda i:(pool[i][0][name],pool[i][0]['tie']),reverse=True)
        yield name,mean,choose(ids)
    rng=Random(151970)
    results=[choose(rng.sample(range(n),n)) for _ in range(100)]
    yield 'random',mean,tuple(sum(x)/len(x) for x in zip(*results))


def report(run):
    rows=list(map(json.loads,(RAW/(run+'.jsonl')).read_text().splitlines()))
    loaded=rows.pop(1)
    assert loaded['event']=='loaded' and loaded['threads']==6 and loaded['rss_kib']<52*2**20
    assert [r['event'] for r in rows]==['runtime','open','control']+16*['trial']+['repeat','restored','complete']
    assert rows[0]['threads']==6 and (rows[1]['model'],rows[1]['logits'])==(base,logits)
    assert rows[2]['sha']=='71ccfc67ce4e87711ad1f4cb8b6523a814f977579a336b7e157769af22aa9f44'
    assert rows[2]['source']==BASE==digest(RAW/'breadth01_attention1.bin')
    assert (rows[-2]['model'],rows[-2]['sha'])==(base,logits)
    assert all(x.get('peak_kib',0)<52*2**20 for x in rows) and rows[-1]['seconds']<1440
    assert all(rows[3][k]==rows[-3][k] for k in rows[3] if k not in ('index','peak_kib','event','seconds'))
    xs=rows[3:19]
    raw=map(json.loads,(RAW/'device01/events.jsonl').read_bytes().splitlines())
    events=[r for r in raw if r.get('kind')=='code' and r['arm']=='fresh']
    for i,(e,x) in enumerate(zip(events,xs,strict=True)):
        assert (i,e['choices'],e['count']-1)==(x['index'],x['answers'],x['positions'])
        assert x['neutral']<=.05 and ('language' in x)==(i>=8)
        assert x['nodes']==e['length']+x['positions']*5
    print('# Does a settled core predict a cheap final decision?')
    for title,group in [('Reference',xs[:8]),('Comparison',xs[8:])]:
        n=sum(x['positions'] for x in group)
        print(f'\n## {title}, {n} decisions\n')
        print('| Allocation | Mean width | Changed tokens | Mean margin lost |')
        print('|---|---:|---:|---:|')
        table={}
        for name,width,(count,loss) in evaluate(group):
            table[name]=count,loss/n
            print(f'| {name} | {width:.3f} | {count:g} | {loss/n:.6f} |')
    tests=['fixed 4','language','previous','early','gap','random']
    rival=[min(table[k][j] for k in tests) for j in range(2)]
    target=table['overlap']
    headroom=rival[0]-table['oracle'][0]
    lead=rival[0]-target[0]
    qualified=headroom>=.02*n and lead>=.01*n and target[1]<=.8*rival[1] and target[1]<rival[1]
    print(f'\nOracle reduction {headroom:g} changed decisions. Overlap reduction {lead:g}.')
    print('Advance the overlap trigger to causal threshold testing.' if qualified else 'Close the overlap trigger.')
    print(f"\nCPU reference differs at {sum(x['device_changes'] for x in xs)} of {sum(e['count'] for e in events)} "
          f"positions from the GPU continuation. Largest neutral logit difference {max(x['neutral'] for x in xs):.8f}. "
          f"Wall {rows[-1]['seconds']:.2f} s.")


if __name__=='__main__':
    report(sys.argv[1])
