import json
from recount import records

cases=json.load(open('cases.json'))
pred={(x['t'],x['arm'],x['id']):x['answer'] for x in records('d1.jsonl') if x['type']=='eval'}
report={}
for t in ['schema','policy','time','missing']:
    dev=[r for r in cases if r['part']=='dev' and r['t']==t]
    def hits(a):return {r['id'] for r in dev if pred[t,a,r['id']]==r['gold']}
    menu=['q','translation','rotation','sine','sineOnly']
    covered=set.union(*(hits(a) for a in menu))
    pair=[{r['id'] for r in dev if r['pair']==i} for i in range(4,8)]
    assert all(len(p)==2 for p in pair)
    report[t]=dict(base=len(hits('q')),perfect_per_task=max(len(hits(a)) for a in menu),
                   perfect_per_item=len(covered),possible_corrections=sorted(covered-hits('q')),
                   missed_by_all=sorted({r['id'] for r in dev}-covered),
                   complete_pairs_one_action=sum(any(p<=hits(a) for a in menu) for p in pair),
                   complete_pairs_any_action=sum(p<=covered for p in pair),
                   disagreement=sum(len({pred[t,a,r['id']] for a in menu})>1 for r in dev),
                   adapter_only=sorted(hits('lora')-covered))
print(json.dumps(report,indent=2))
