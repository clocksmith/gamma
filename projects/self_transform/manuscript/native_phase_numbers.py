"""Count preimages, inverse checks and changes of word for the native test."""
import json,gzip,math,statistics,hashlib
from pathlib import Path
def native_phase_values():
    root=Path('../inkling_warp_v11/native_phase')
    def get(f):return json.loads((root/f).read_bytes())
    verdict=get('verdict.json')
    assert verdict['checks']==dict(deploy=True,sharp=True,reduced=False)
    sites={name:get('measured/'+name+'.json') for name in verdict['sites']}
    assert len(sites)==26 and len({(q['site'],q['tag']) for q in sites.values()})==26
    rows=[]
    sharper=total=0
    relative=[]
    for group,label in [('public','Published'),('trained','Local')]:
        subset={k:q for k,q in sites.items() if q['cohort']==group}
        assert len(subset)==(18 if group=='public' else 8)
        a=verdict['results'][group]
        count=[0]*3
        moves=['straight','pairs','phase']
        for name,q in subset.items():
            b=gzip.decompress((root/('measured/'+name+'.jsonl.gz')).read_bytes())
            assert hashlib.sha256(b).hexdigest()==q['proof_sha']
            for r in map(json.loads,b.splitlines()):
                assert math.prod(r['m'])==r['K']>1
                gap=r['restricted']-r['unrestricted']
                assert gap in (0,1)
                total+=1
                sharper+=int(gap==0)
            for k,v in q['arms'].items():
                assert v['undo']['sha']==q['initial'] and v['install']['sha']==v['sha']
                if k in moves:
                    assert not v['upper'] and not v['histogram'] and not v['install']['side_bytes']
                    count[moves.index(k)]+=v['changed']
            relative.append(math.sqrt(q['arms']['phase']['error']/q['arms']['external']['error']))
        assert count==[a['methods'][k]['moved'] for k in moves]
        packed=sum(q['stats']['joint_bytes'] for q in subset.values())
        assert packed==a['totals']['joint_bytes']
        rows.append(' & '.join([label,str(len(subset)),f'{packed:,}']+
                               [f'{n:,}' for n in count])+r' \\')
    def timing(k):
        return round(1000*statistics.median(q['arms'][k]['undo']['elapsed_s']
                           for q in sites.values() if q['cohort']=='public'))
    misses=sum(q['stats']['failed_subtraction'] for q in sites.values())
    assert max(relative)<1.01
    r=Path('../inkling_warp_v11/native_energy')
    g=json.loads((r/'verdict.json').read_text())
    assert g['tests']==dict(flexibility=False,objective=True,returned=True,sharp=False)
    gain=[]
    for name,count in [('query',16),('public',18),('trained',8)]:
        q=g['groups'][name]
        assert q['sites']==count
        items=[json.loads((r/'measured'/(t+'.json')).read_text()) for t in g['sites']]
        items=[v for v in items if v['cohort']==name]
        assert len(items)==count
        def energy(k):
            assert all(v['arms'][k]['undo']['sha']==v['initial'] for v in items)
            c=sum(v['arms'][k]['cost'] for v in items)
            assert c==q['methods'][k]['square']
            return c
        e=energy('exchange')
        assert e*2<=energy('phase') and e*10<=energy('straight')*9
        gain.append(100*(1-e/energy('disjoint')))
    assert max(gain)<10
    return dict(neMin=f'{min(gain):.1f}',neMax=f'{max(gain):.1f}',npRows='\n'.join(rows),npTotal=f'{total:,}',npSharp=f'{sharper:,}',
              npMax=f'{100*(max(relative)-1):.3f}',npMiss=f'{misses:,}',
              npSwap=f"{timing('phase'):,}",npExt=f"{timing('external'):,}")
