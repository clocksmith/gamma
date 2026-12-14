"""Change only the assumed ordinary hash for 24 sites absent from the old bank.
Keep the original auditor exactly as frozen. Reuse its verified prices and gates.
"""
from pathlib import Path
import json,assess


def fixed():
    x,order,orig=assess.inventory()
    needs=assess.need
    extra=assess.read('zero.json')
    q={v['key']:v for v in extra}
    reg=assess.read('../phase_fourth/fourth.json')['projections']
    needs(len(extra)==len(q)==24 and set(q)=={v['key'] for v in reg})
    for v in reg:
        p=q[v['key']]
        needs(p['base']==v['initial'] and (p['base']==p['ordinary'])==(p['count']==0)
            and 0<=p['count']<=384*2304 and assess.valid(p['position_sha']) and assess.valid(p['ordinary']))
    for i,v in enumerate(order):
        if v['key'] in q:
            for old in orig.values():
                needs(old[i]==v['initial'])
                old[i]=q[v['key']]['ordinary']
    costs=assess.vectors()
    rows=[assess.check(m,x,order,orig,costs) for m in range(1,16)]
    ok=all(r['pass_size'] for r in rows)
    def gate(f):return ok and all(r[f]>=16000000 for r in rows)
    return dict(length=x['length'],all_fit=ok,equal_fit=all(r['equal_fails']==0 for r in rows),
              pass_group=gate('saved_group'),pass_free=gate('saved_free'),
              units='sum over sixteen conventions',rows=rows,
              inactive_negative_zero_words=sum(v['count'] for v in extra),
              inactive_negative_zero_sites=sum(v['count']>0 for v in extra))


if __name__=='__main__':print(json.dumps(fixed(),indent=2,sort_keys=True))
