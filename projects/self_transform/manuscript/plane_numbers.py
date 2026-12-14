"""Recompute the complete release comparisons for a change of plane."""
from fractions import Fraction as F
from pathlib import Path
import json,math,statistics
def plane_values():
    folder=Path('../inkling_warp_v11')
    def read(s):return json.loads((folder/s).read_bytes())
    g=read('phase_plane/verdict.json')
    layers=read('radius/verdict.json')['primary']['sites']
    assert len(layers)==13 and not g['primary'] and g['norm_preserved'] and not g['failures']
    rows=[]
    releases=['Cyber','Hermes','pi','Codex','OpenCode','AntiLoop','Blender','URL','Kernel']
    costs=[]
    ratios=[]
    matched=0
    arms=['four8','direct','wide','plane','full']
    for i,(name,record) in enumerate(zip(releases,g['releases'],strict=True),1):
        assert record['index']==i
        e={k:F(0) for k in arms}
        target=lo=hi=bound=F(0)
        for s in layers:
            f=f'measured/{s}/{i:02d}.json'
            obs=read('phase_plane/'+f)
            old=read('radius/'+f)
            assert obs['initial']==old['initial'] and obs['target']==old['target_sha']
            unit=F(1,1<<obs['bits'])
            target+=unit*obs['energy']
            e['four8']+=unit*old['arms']['four8']['exact']
            bound+=unit*(read('phase_exact/'+f)['arms']['wide']['score']
                         if record['finite'] else old['bounds']['q14'])
            for k in arms[1:]:
                a=obs['arms'][k]
                assert a['install']['sha']==a['reference']['sha'] and a['undo']['sha']==obs['initial']
                e[k]+=unit*a['reference']['error']
            assert obs['arms']['direct']['reference']['error']==old['arms']['phase_turn']['exact']
            lo+=unit*obs['arms']['direct']['reference']['length_lo']
            hi+=unit*obs['arms']['plane']['reference']['length_hi']
            costs.append(obs['arms']['plane']['undo']['seconds']*1000)
        assert e['plane']<min(bound,e['four8']) and min(e['wide'],e['direct'])>0
        assert e['wide']<e['direct']<e['plane'] and 4*hi<lo
        matched+=100*e['plane']<121*e['direct']
        for k in arms:assert math.isclose(math.sqrt(e[k]/target),record['error'][k])
        ratios.append(math.sqrt(lo/hi))
        rows.append(' & '.join([name]+[f'{100*math.sqrt(e[k]/target):.2f}' for k in arms]+
                               [f'{ratios[-1]:.1f}'])+r' \\')
    assert matched==g['counts']['within10']==6 and g['stacks']['passed']==26
    return dict(planeRows='\n'.join(rows),planeClose=matched,planeUndos=g['applications'],
                planeOrder=g['stacks']['different_order'],planeUndoMs=f'{statistics.median(costs):.2f}')
