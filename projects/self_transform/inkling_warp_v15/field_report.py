"""Outside comparison, no original strings."""
from desks import DESKS
from recount import read,RAW,require


def report():
    g=read(RAW/'field.json')
    b=read(RAW/'desk-text.json')
    require(g['stored_bytes']==30265344,'feature bytes')
    print('# What the examples cover\n')
    print('| Desk | Cases | Domain vocabulary | Fields seen with action | Ordered fields seen in domain | Global vocabulary |')
    print('|---|---:|---:|---:|---:|---:|')
    totals=[]
    on=set()
    cases={r['id']:r['desk'] for r in b['rows'][0]['outputs']}
    for d,r in zip(DESKS,g['support'],strict=True):
        q=[r[k] for k in ('n','desk_fields','action_fields','desk_order','global_fields')]
        require(d==r['desk'] and q[0]==4*len(DESKS[d].split()) and len(set(r['visible']))==q[1]
                and all(cases[k]==d for k in r['visible']),'desk')
        require(q[0]>=q[4]>=q[1]>=max(q[2:4]),'inclusion')
        totals.append(q)
        on.update(r['visible'])
        print('|',d,'|',' | '.join(map(str,q)),'|')
    print('| all |',' | '.join(str(sum(x)) for x in zip(*totals)),'|')
    print('\n## Outside predictors\n')
    print('| Fit | Method | Action | Plain | Transition | Both | Action prior | Dual coefficient bytes |')
    print('|---:|---|---:|---:|---:|---:|---:|---:|')
    arms=[]
    for n,r in zip((192,256),g['results'],strict=True):
        require(n==r['fit'],'fit size')
        for a,m in zip(r['arms'],('text','boundary','neighbors','joint'),strict=True):
            rec=a['records']
            require(a['method']==m and len(rec)==128 and {x['case']:x['desk'] for x in rec}==cases,'methods')
            require(all(len(x['results'])==4 and all(z[1]==z[0]*x['action'] for z in x['results'])
                        for x in rec),'calls')
            counts=[sum(x['results'][i][1] for x in rec) for i in range(4)]
            print('|',n,'|',m,'|',sum(x['action'] for x in rec),'|',' | '.join(map(str,counts)),'|',f"{a['dual']:,}",'|')
            arms.extend((c,n,m,i,rec) for i,c in enumerate(counts))
    top,n,m,i,rec=max(arms,key=lambda w:w[0])
    print(f"\nBest complete result {top}/128 from {m} with {n} examples and rule {i} (zero based).")
    print('\n| Desk | Action | Fields | Complete | Complete with all field names visible in catalog |')
    print('|---|---:|---:|---:|---:|')
    for d in (*DESKS,'all'):
        rows=[x for x in rec if x['desk']==d or d=='all']
        seen=[x for x in rows if x['case'] in on]
        print('|',d,'|',sum(x['action'] for x in rows),'|',sum(x['results'][i][0] for x in rows),'|',
              sum(x['results'][i][1] for x in rows),'|',str(sum(x['results'][i][1] for x in seen))+'/'+str(len(seen)),'|')
    print('\nThe predictors can use names from other domains. The feature store and text index are additional '
          'state beyond the dual coefficients. This is an optimistic comparison across 32 settings.')


if __name__=='__main__':
    report()
