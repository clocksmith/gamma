"""Compare real and finite oracles. Recompute the strength of compact coding controls."""
import json,math,statistics
from pathlib import Path
from fractions import Fraction as F

def finite_values():
    root=Path('../inkling_warp_v11')
    def read(sub):return json.loads((root/sub).read_bytes())
    x=read('phase_exact/verdict.json')
    r=read('radius/verdict.json')['primary']
    blocks=['pi','Codex','OpenCode','URL']
    rows=[]
    sites=r['sites']
    assert len(sites)==13 and x['previous']==r['beat_q14']==5
    local={k:0 for k in ('four8','phase_turn')}
    assert [y['index'] for y in x['records']]==[3,4,5,8]
    for k,y in zip(blocks,x['records'],strict=True):
        totals={a:0 for a in ('direct','wide','four8','phase_turn','energy')}
        for s in sites:
            suffix=f"measured/{s}/{y['index']:02d}.json"
            obs=read('phase_exact/'+suffix)
            old=read('radius/'+suffix)
            assert obs['target']==old['target_sha'] and obs['initial']==old['initial']
            den=1<<obs['bits']
            totals['energy']+=F(obs['energy'],den)
            for m in ('direct','wide'):
                v=obs['arms'][m]
                assert v['undo']['after']==obs['initial']
                totals[m]+=F(v['score'],den)
            for m in local:
                a=old['arms'][m]['exact']
                local[m]+=int(a>obs['arms']['wide']['score'])
                totals[m]+=F(a,den)
        norm=totals.pop('energy')
        assert totals['four8']<totals['wide']<=totals['direct']
        rows.append(' & '.join([k]+[f'{100*math.sqrt(a/norm):.2f}' for a in totals.values()])+r' \\')
    train=read('phase_path/synthetic.json')
    val=read('phase_path/verdict.json')
    assert train['chosen']==val['winner']=='twist' and train['passed'] and not val['qualifies']
    group={}
    for u in val['releases']:
        assert u['error'][u['rival']]==min(v for a,v in u['error'].items() if a not in ('twist','free','lift','phase'))
        group.setdefault(u['release'].split('/')[0],[]).append(u['ratio'])
    ratios=[statistics.geometric_mean(a) for a in group.values()]
    assert math.isclose(statistics.geometric_mean(ratios),val['ratio'])
    return dict(finiteRows='\n'.join(rows),finiteCases=f"{len(sites)*len(blocks)*2304*1536:,}",
        angleLoss=local['four8'],angleLossPhase=local['phase_turn'],finiteMoves=x['applications'],
        pathPercent=f"{100*(1-val['ratio']):.2f}",pathExtra=f"{100*(val['free_ratio']-1):.2f}",
        pathPass=sum(v<=.99 for v in ratios),pathLower=sum(v['ratio']<1 for v in val['releases']),
        pathInverses=val['inverses'])
