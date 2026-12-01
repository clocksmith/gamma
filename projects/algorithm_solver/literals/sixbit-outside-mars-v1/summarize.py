#!/usr/bin/env python3
import argparse, collections, json, statistics
from pathlib import Path
def verdict(r,k,checked):
    if r.get('checked_upper') is not None and r['checked_upper']<=k:return 'YES'
    if r.get('checked_lower') is not None and r['checked_lower']>k:return 'NO'
    if not checked and (r.get('status')=='solver_infeasible' or (r.get('solver_reported_lower') is not None and r['solver_reported_lower']>k)):return 'NO'
    return 'OPEN'

def summarize(directory):
    rows=[json.loads(p.read_text()) for p in sorted(Path(directory).glob('[A-Z]*.json'))]
    grid={}
    for mode in ('checked','reported'):
      summary={}
      for kind in ('all','hard','ordinary'):
        sub=[r for r in rows if kind=='all' or (kind=='hard' and r['id'].startswith('H')) or (kind=='ordinary' and r['id'].startswith('O'))]
        q=[]; cg=collections.Counter()
        for r in sub:
          group=[]
          for k in r['budgets']:
            a,b=(verdict(r[s],k,mode=='checked') for s in ('sixbit','canzar'))
            if a!='OPEN' and b!='OPEN' and a!=b: category='CONTRADICTION'
            elif a==b:category='both_settled' if a!='OPEN' else 'both_open'
            else:category='sixbit_only' if a!='OPEN' else 'canzar_only'
            q.append([r['id'],k,a,b,category]);group.append(category)
          for cat in set(group):
            cg[cat]+=1
        summary[kind]={'groups':len(sub),'questions':len(q),'outcomes':dict(collections.Counter(x[-1] for x in q)),
                     'groups_with_an_outcome':dict(cg),'questions_by_id':q}
      grid[mode]=summary
    return {'completed_pairs':len(rows),'arms':{a:dict(collections.Counter(r[a]['status'] for r in rows)) for a in ('sixbit','canzar')},
      'comparisons':grid}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('directory');p.add_argument('--out')
    a=p.parse_args();s=summarize(a.directory)
    if a.out:Path(a.out).write_text(json.dumps(s,indent=2)+'\n')
    for m,group in s['comparisons'].items():
        print(m,{k:{n:x[n] for n in ('groups','questions','outcomes','groups_with_an_outcome')} for k,x in group.items()})
    print(s['arms'])
