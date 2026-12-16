"""Use a prespecified per-domain validation choice. Expose domain failures."""
from itertools import product
from desks import DESKS
from recount import read,RAW,require


def choices():
    seen={6:set(),48:set()}
    counts={(d,h):[] for d,h in product(DESKS,(6,48))}
    rows=read(RAW/'read-folds.json')
    for (i,h),r in zip(product(range(4),(6,48)),rows,strict=True):
        require((i,h)==(r['fold'],r['depth']) and len(r['marks'])==64 and len(r['sha'])==64,'training')
        for k,d,a,v,y in r['marks']:
            require(k not in seen[h] and a in DESKS[d].split() and v in (0,1) and len(y)==64,'case')
            seen[h].add(k)
        for d,s in DESKS.items():
            require(all(sum(q[2]==a for q in r['marks'])==2 for a in s.split()),'strata')
            counts[d,h].append(sum(q[3] for q in r['marks'] if q[1]==d))
    require(seen[6]==seen[48] and len(seen[6])==256,'fold coverage')
    return counts,{d:6 if sum(counts[d,6])>=sum(counts[d,48]) else 48 for d in DESKS},seen[6]


def report():
    scores,policy,fit=choices()
    q={r['id']:r['desk'] for r in read(RAW/'desk-text.json')['rows'][0]['outputs']}
    require(fit.isdisjoint(q) and len(q)==128,'evaluation')
    def hits(r):
        require(r['link']==.5 and {a[0] for a in r['rows']}==q.keys(),'grades')
        return {u for u,a,b,v,k in r['rows'] if a and b}
    source=read(RAW/'read_grade.json')[1]
    require(source['depth']==6,'six')
    win={6:hits(source),48:hits(read(RAW/'ranges.json')[1])}
    require([len(win[k]) for k in (6,48)]==[61,60],'original')
    total=0
    selected=set()
    bad=[]
    print('# Can fitting examples decide the reading depth?')
    print('\n| Desk | Six by fold | Full by fold | Early votes out of 4 | Depth | Open cases | Early right | Full right | Selected |')
    print('|---|---|---|---:|---:|---:|---:|---:|---:|')
    for d in DESKS:
        cases={k for k,g in q.items() if g==d}
        votes=sum(a>=b for a,b in zip(scores[d,6],scores[d,48],strict=True))
        a,b=[len(win[h]&cases) for h in (6,48)]
        chosen=win[policy[d]]&cases
        total+=len(cases)*policy[d]
        selected.update(chosen)
        if len(chosen)+1<b:bad.append(d)
        cells=[d,*[','.join(map(str,scores[d,k])) for k in (6,48)],votes,policy[d],len(cases),a,b,len(chosen)]
        print('|',' | '.join(map(str,cells)),'|')
    n=len(selected)
    print(f'\nSelected {n}/128, gained {len(selected-win[48])}, lost {len(win[48]-selected)} against full depth.')
    print(f'Equal request weighting gives {total:,} out of 6,144 block visits per unit of input, a {100*(1-total/6144):.2f}% reduction in that proxy.')
    print('Domains down by more than one net call: '+(', '.join(bad) or 'none')+'.')
    print('Keep this choice for a real price test.' if n>=61 and not bad and total<=.75*6144
          else 'Stop the fold-based depth choice.')


if __name__=='__main__':
    report()
