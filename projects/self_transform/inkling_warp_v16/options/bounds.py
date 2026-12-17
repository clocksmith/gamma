"""Information requirements for a second opinion on a public development recording.
All ceilings use hindsight. This is neither a trained selector nor a new serving run.
"""
from hashlib import sha256
from itertools import combinations
from math import exp, fsum
from pathlib import Path
import json,sys
from zipfile import ZipFile

BASE='direct'
RULES='application'
ROOT=Path(__file__).resolve().parents[1]
LEDGER='346226f793c087124a274294e7f72c70b120316062034a9d60fab3ef67bf5195'
PATHS={BASE:'resident/direct-history.zip','plain':'receipts/queues/plain.zip',
       'retrieve':'receipts/queues/retrieve.zip','own':'notes/own-full.zip',
       'short':'notes/short-full.zip','note':'notes/note-full.zip',
       'selective':'surprise/selective-full.zip'}


def load(root,method,expected):
    path=root/PATHS[method]
    prefix='stream/' if path.parent.name=='queues' else ''
    with ZipFile(path) as z:
        rows=[r for r in map(json.loads,z.read(prefix+'events.jsonl').splitlines())
              if 'fields' in r and not r['repeat']][-160:]
    start=0 if method in ('own','short','note') else 320
    assert [r['i'] for r in rows]==list(range(start,start+160))
    for i,(r,trial,answer) in enumerate(zip(rows,expected[0],expected[1],strict=True)):
        assert r['job']==trial.split('-')[0] and len(r['fields'])==2
        for v,f in zip(answer,r['fields'],strict=True):
            assert v==f['chosen'] and f['scores'][int(v)]==max(f['scores'])
    return rows


def confidence(fields):
    out=1.
    for f in fields:
        a,b=f['scores']
        out/=1+exp(-abs(a-b))
    return out


def run(root,key):
    data=(root/'ledger/comparison.json').read_bytes()
    assert sha256(data).hexdigest()==LEDGER
    ledger=json.loads(data)
    assert sha256(key).hexdigest()==ledger['truth']
    ids=ledger['order']
    names=[k for k in PATHS if k!=BASE]
    ans={k:ledger['methods'][k]['answers'] for k in [BASE,*names,RULES,'corrected']}
    raw={k:load(root,k,(ids,ans[k])) for k in PATHS}
    # No key needed to construct either ranking. The ranks are across a completed batch.
    trust=[confidence(r['fields']) for r in raw[BASE]]
    by_confidence=sorted(range(len(ids)),key=lambda i:(trust[i],i))
    by_conflict=sorted(range(len(ids)),key=lambda i:(ans[BASE][i]==ans[RULES][i],trust[i],i))
    labels=json.loads(key)
    assert len(ids)==len(labels)==160
    y=[labels[i] for i in ids]
    original={i for i,z in enumerate(y) if z==ans[BASE][i]}
    assert len(original)==128
    def possible(i,others,split=False):
        inputs=[ans[k][i] for k in (BASE,*others)]
        return y[i] in inputs or (split and all(any(x[q]==y[i][q] for x in inputs) for q in [0,1]))
    def gain(i,others,split=False):
        return i not in original and possible(i,others,split)
    def costs(name,indices):
        return fsum(raw[name][i].get('wall',raw[name][i].get('elapsed')) for i in indices)
    def curve(rank):
        values=[]
        for k in range(161):
            idx=rank[:k]
            n=len(original)
            fields=lambda pool:n+sum(gain(i,pool,True) for i in idx)
            record=dict(requests=k,owner=n+sum(i not in original for i in idx),
                rules=n+sum(gain(i,[RULES]) for i in idx),rules_fields=fields([RULES]),
                any_other=n+sum(gain(i,names) for i in idx),any_fields=fields(names),
                either_with_rules=n+sum(gain(i,names+[RULES]) for i in idx),
                fixed={h:n+sum(gain(i,[h]) for i in idx) for h in names},
                private_reader=n+sum(gain(i,['corrected']) for i in idx),
                second_request_ms={h:costs(h,idx) for h in names})
            values.append(record)
        return values
    tables={k:curve(rank) for k,rank in [('confidence',by_confidence),('conflict_first',by_conflict)]}
    need=144
    def minimum(rows,cols):
        return next((r['requests'] for r in rows if cols(r)>=need),None)
    def bound(rows):
        limit={h:minimum(rows,lambda x:x['fixed'][h]) for h in names}
        first={h:minimum(rows,lambda x:x[h]) for h in ['owner','rules','rules_fields','any_other','any_fields','either_with_rules','private_reader']}
        return dict(minimum_calls=first,one_fixed_alternative=limit,
                    curve=[rows[k] for k in [0,8,16,24,32,40,80,160]])
    def frontier(rank):
        # Allow any fixed set of additional histories. Quantify coverage and oracle source count.
        out={}
        for n in range(1,7):
            combos=list(combinations(names,n))
            numbers=[]
            for used in combos:
                eligible=[j for j,i in enumerate(rank,1) if gain(i,used)]
                numbers.append(dict(names=used,ceiling=len(original)+len(eligible),
                           calls=eligible[need-len(original)-1] if len(eligible)>=need-len(original) else None))
            out[n]=dict(best_ceiling=max(x['ceiling'] for x in numbers),
                        earliest=min((x['calls'] for x in numbers if x['calls'] is not None),default=None),
                        groups=numbers)
        return out
    assert tables['confidence'][-1]['any_other']==155
    assert tables['confidence'][-1]['rules']==149
    assert tables['confidence'][-1]['private_reader']==133
    assert all(q['any_other']<=q['owner'] and all(v<=q['any_other'] for v in q['fixed'].values())
               for t in tables.values() for q in t)
    return dict(reference=LEDGER,target=need,reference_ms=costs(BASE,range(160)),n_correct=len(original),
           n_rule_disagreements=sum(a!=b for a,b in zip(ans[BASE],ans[RULES],strict=True)),
           ranking_sha=sha256(bytes(by_confidence)).hexdigest(),
           confidence=bound(tables['confidence']),conflict_first=bound(tables['conflict_first']),
           inventory=frontier(by_confidence),source={k:sha256((root/v).read_bytes()).hexdigest() for k,v in PATHS.items()})


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    k,out=map(Path,sys.argv[1:])
    r=run(ROOT,k.read_bytes())
    with out.open('x') as f:json.dump(r,f,sort_keys=True,separators=(',',':'),allow_nan=False)
    for section in ['confidence','conflict_first']:
        v=r[section]
        print(section,v['minimum_calls'],v['one_fixed_alternative'])
        for x in v['curve']:
            print(x['requests'],x['owner'],x['any_other'],max(x['fixed'].values()),x['rules'])
    print(r['confidence']['curve'][-1]['fixed'])
