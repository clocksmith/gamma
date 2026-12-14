"""Distances to trained directions, library packing and finite movement costs."""
from pathlib import Path
import json,math,statistics
from fractions import Fraction as F

def motion_values():
    def read(k):return json.loads((Path('../inkling_warp_v11')/k).read_bytes())
    sp=read('phase_sphere/verdict.json')
    full=sp['primary']
    assert sp['qualified'] and all(v==18 for v in sp['passes'].values())
    assert len(sp['transitions'])==12 and len(full)==18
    rows=[]
    for i in (17,23):
        group=[r for r in full if r['site']==i]
        assert sorted(int(x['active']) for x in group)==list(range(1,10))
        def limits(k):
            a=[r['arms'][k]['percent'] for r in group]
            return f'{min(a):.3f}--{max(a):.3f}'
        rows.append(str(i)+' & '+' & '.join(limits(k) for k in ('add','oracle','repaired','turn'))+r' \\')
    for r in full:
        a=r['arms']
        assert not any(a['turn'][k] for k in ('wrong_code','wrong_length','failed'))
        assert a['add']['wrong_length']==2304 and not a['repaired']['wrong_length']
        assert a['add']['percent']<a['repaired']['percent']<a['turn']['percent']<a['oracle']['percent']
        assert r['pair']>70
    gap=math.ceil(100000*(max(r['multiplier'] for r in full)-1))/1000
    wrong=sum(r['arms']['repaired']['wrong_code'] for r in full)
    moved=sum(r['arms']['turn']['changed'] for r in full)
    v=read('native_library/verdict.json')
    g=read('phase_capacity/result.json')
    h=read('factor_entropy/verdict.json')
    assert v['tests']['exact'] and v['tests']['coverage'] and not v['tests']['lower_error']
    assert v['raw']==h['raw']==68616192 and v['code']==g['body']==h['old']
    assert v['compressed']==v['code']+138 and h['framed']==h['best']+138
    assert h['bound3']==g['three']<v['code'] and h['requires_test'] and h['framed']<h['bound3']
    t,b=[v['reports'][k]['moves'] for k in ('3','2')]
    savings=[1-a['metrics']['moves']/q['metrics']['moves'] for a,q in zip(t,b,strict=True) if a['new']]
    assert [r['new'] for r in t]==[1,3,7,6,4,0,6,2,5,0]
    f=read('phase_rate/audit.json')
    small=read('phase_rate/small.json')['codes']
    cost=F(f['binary'])
    assert f['strict'] and f['total']==3838380 and f['classes']==437 and f['orientations']==21870
    assert cost==F(761,256) and F(f['phase'])==F(14687,5184)
    worst=small['six']['worst_start']
    assert F(worst,256)<cost and F(small['three']['mean'])==F('13/8')-F(1,144)
    free=int((Path('../inkling_warp_v11/phase_bank/relax.txt')).read_text().splitlines()[0].split()[1])
    assert free==708<worst and F(free,256)<F(f['phase'])
    return dict(turnRows='\n'.join(rows),turnExcess=f'{gap:.3f}',turnFail=f'{wrong:,}',turnMoved=f'{moved:,}',
        turnInstall=f"{statistics.median(r['install'] for r in full):.3f}",
        turnUndo=f"{statistics.median(r['undo'] for r in full):.3f}",
        bankRaw=f"{v['raw']:,}",bankHalf=f"{v['projection_bytes']//2:,}",
        bankOld=f"{v['code']:,}",bankCap=f"{g['three']:,}",bankSmall=f"{h['framed']:,}",
        bankSave=f'{min(savings)*100:.2f}--{max(savings)*100:.2f}',bankPeel=f"{t[3]['seconds']:.2f}",
        bankWorst=str(worst),bankRatio=f"{float(F(f['relative_gain']))*100:.2f}",bankLoose=str(free))
