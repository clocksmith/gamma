"""Tally rank certificates and phase limits. The underlying verifiers must run as well."""
from fractions import Fraction as F
from pathlib import Path
import json,math,statistics

def constraint_values():
    root=Path('../inkling_warp_v11')
    def read(path):return json.loads((root/path).read_bytes())
    v=read('response_rank/verdict.json')
    extra=read('response_rank/confirm_extra.json')
    assert len(extra)==1 and len(v['records'])==9
    keys=['selected','control']
    both={k:[] for k in keys}
    for row in v['records']:
        for tag in keys:
            r=row[tag]
            lo,hi=r['real']
            if lo!=hi:
                x=extra[0]
                assert x['release']==row['repo'] and x['arm']==v['choice'] and tag=='selected'
                assert x['interval']==[lo,hi] and x['check']['proof']=='feasible' and x['check']['rank']==lo
                assert sum(x['check']['allocation'])==lo
            assert r['weight_only']==lo and r['required_if_rounded']<=32
            both[tag].append(lo)
    entries=[5,11,12,15,17,21,23]
    new=[i for i in range(4,24) if i not in entries]
    arms=['four8','byte4','vector_turn','phase_turn','phase_turn_live']
    stats=[]
    groups={}
    for i in range(1,10):
        data=[read(f'radius/measured/{s}/{i:02d}.json') for s in range(4,24)]
        for x,r in zip(data,range(4,24),strict=True):
            assert x['site']==r and x['index']==i and set(x['arms'])==set(arms)
            assert all(z['undo']['sha']==x['initial']!=z['apply']['sha'] for z in x['arms'].values())
        group=[x for x in data if x['site'] in new]
        assert len(group)==13
        def total(key):
            return sum(F((z['arms'][key]['exact'] if key in arms else z['bounds'][key]),
                         1<<z['bounds']['bits']) for z in group)
        stats.append({k:total(k)/total('target') for k in ('ideal','upper','q14','four','rounded_gain',*arms)})
        group_name=group[0]['repo'].split('/')[0]
        ratio=math.sqrt(sum(z['arms']['phase_turn']['apply']['sse'] for z in group)/
                        sum(z['arms']['vector_turn']['apply']['sse'] for z in group))
        groups.setdefault(group_name,[]).append(ratio)
    def count(k):return sum(z['four8']<z[k] for z in stats)
    left=100*math.sqrt(float(min(z['ideal'] for z in stats)))
    right=100*math.sqrt(float(max(z['upper'] for z in stats)))
    assert len(groups)==7
    return dict(rankSeparate=sum(v>32 for v in both['selected']),
                rankControl=sum(v>32 for v in both['control']),
                rankList=', '.join(map(str,both['selected'])),
                freeRange=f'{math.floor(left*10)/10:.1f}--{math.ceil(right*10)/10:.1f}',
                freePhase=count('ideal'),limitedPhase=count('q14'),fourPhase=count('four'),
                gainPhase=count('rounded_gain'),progChecks=len(stats)*20*len(arms),
                phaseWin=sum(statistics.geometric_mean(v)<=.99 for v in groups.values()))
