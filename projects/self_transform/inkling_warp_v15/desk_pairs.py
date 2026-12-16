"""Recombine complete action and field lists. No new generations, labels or predictions."""
from itertools import product
import sys
from desk_report import verified
from desk_index import NAMES
from desks import DESKS, METHODS
from recount import RAW, read, require


def sources(grades=None):
    table={}
    methods={}
    def put(name,cases):
        rows=list(cases)
        require(name not in methods and len(rows)==128,'method')
        ids=set()
        a,b=set(),set()
        for i,d,action,fields,exact in rows:
            require(d in DESKS and i not in ids and table.setdefault(i,d)==d,'domain')
            require(all(x in (0,1) for x in (action,fields,exact)) and
                    exact==action*fields,'complete')
            ids.add(i)
            if action:a.add(i)
            if fields:b.add(i)
        require(table.keys()==ids,'universe')
        methods[name]=a,b
    for r in read(RAW/'desk-text.json')['rows']:
        for k in NAMES:
            put(f"bio-{r['fit']}-{k}",((q['id'],q['desk'],q['action'],q[k+'_fields'],q[k])
                                        for q in r['outputs']))
    for r in read(RAW/'field.json')['results']:
        for arm in r['arms']:
            for j in range(4):
                put(f"kernel-{r['fit']}-{arm['method']}-{j}",
                    ((q['case'],q['desk'],q['action'],*q['results'][j][:2]) for q in arm['records']))
    if grades is not None:
        for m in METHODS:
            put(m,((q['case'],d,q['action'],q['fields'],q['exact'])
                   for d in DESKS for q in grades[d+'_'+m]))
    require(len(methods)==(38 if grades is None else 41),'policies')
    return table,methods


def outcomes(table,methods,d='all'):
    domain={i for i,v in table.items() if d==v or d=='all'}
    require(len(domain)==(128 if d=='all' else 4*len(DESKS[d].split())),'count')
    act={k:a&domain for k,(a,b) in methods.items()}
    arg={k:b&domain for k,(a,b) in methods.items()}
    single={k:act[k]&arg[k] for k in methods}
    pairs={(u,v):act[u]&arg[v] for u,v in product(methods,repeat=2)}
    win=max(pairs,key=lambda k:len(pairs[k]))
    best=max(single,key=lambda k:len(single[k]))
    action=set.union(*act.values())
    fields=set.union(*arg.values())
    require(set.union(*pairs.values())==action&fields and
            single[best]==pairs[best,best] and len(pairs[win])>=len(single[best]),'join')
    return dict(n=len(domain),one=len(single[best]),pair=len(pairs[win]),action=win[0],fields=win[1],
                win=len(pairs[win]-single[best]),loss=len(single[best]-pairs[win]),
                any_one=len(set.union(*single.values())),any_pair=len(action&fields),
                missing_action=len(domain-action),missing_fields=len(domain-fields),
                missing_both=len(domain-action-fields))


def report(label):
    _,g=verified(label,[d+'_'+m for d in DESKS for m in METHODS])
    print('# Fixed combinations and hindsight limits\n')
    for grades in (None,g):
        t,m=sources(grades)
        print(f"## {len(m)} methods, {len(m)**2:,} ordered pairs\n")
        print('| Desk | n | Single | Pair | Action source | Field source | Gained | Lost | Any one | Any pair | No action | No fields | Neither |')
        print('|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|')
        for d in (*DESKS,'all'):
            r=outcomes(t,m,d)
            require(r['n']-r['any_pair']==r['missing_action']+r['missing_fields']-r['missing_both']
                    and r['win']-r['loss']==r['pair']-r['one'],'summation')
            print('|',d,'|',' | '.join(map(str,r.values())),'|')
        print('\nBest methods chosen with answers visible. Any columns additionally change the choice per request.\n')
    print('The last row of each section uses one global policy for each of Single and Pair.')


if __name__=='__main__':
    report(sys.argv[1])
