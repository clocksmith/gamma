"""Read the three-table continuation and verify the independent attribution."""
from pathlib import Path
import math
import json

def extended_values():
    base=Path('../inkling_warp_v11')
    def read(folder, file):
        return json.loads((base/folder/(file+'.json')).read_text())
    record=read('revisit','verdict')
    perf=read('revisit','cost')
    parts=read('attribution','values')
    independent=read('attribution','independent')
    assert record['blind_locked'] and not record['v11_qualified'] and parts['independent']
    tasks=('intake','appeal','release')
    arms=('continued','schedule','svd','both')
    def average(arm,step,field):
        rows=parts['states'][arm][str(step)]
        ref=independent[arm][str(step)]
        for task in tasks:
            for key,x in ref[task].items():
                assert math.isclose(x,rows[task][key],abs_tol=1e-10)
        return math.fsum(rows[task][field] for task in tasks)/len(tasks)
    def loss(arm,step):
        return average(arm,step,'loss')
    ref=record['archived']['rank4']['overall']
    count=sum(record['arms'][a]['fit']['25'][t]['qualified'] for a in arms for t in tasks)
    assert count==1
    rows=[]
    for arm,title in zip(arms,('Continued','New schedule','SVD start','Both'),strict=True):
        d=record['arms'][arm]
        assert not d['training_criterion'] and not d['generalization_criterion']
        z=d['validation']['overall']
        rows.append(f"{title} & {loss(arm,0):.3f} & {loss(arm,25):.3f} & {z['correct']} & "
                    f"{z['ordered']} & {z['complete_pairs']} & {z['vs_rank4']['corrected']} & "
                    f"{z['vs_rank4']['lost']}"+r" \\")
        for t in tasks:
            assert math.isclose(d['fit']['25'][t]['bce'],independent[arm]['25'][t]['loss'],abs_tol=1e-10)
    original=record['arms']['continued']
    stats=original['validation']['overall']
    assert stats['correct']==ref['correct'] and stats['ordered']==ref['ordered']
    assert original['validation']['intake+appeal']['complete_pairs']==0
    assert all(original['fit']['25'][t]['ordered']==4 for t in tasks)
    assert original['fit']['25']['appeal']['complete_pairs']==0
    for step,change in ((3,parts['changes']['three']),(25,parts['changes']['continued']['own'])):
        gap=loss('continued',0)-loss('continued',step)
        assert gap>0 and change['majority']
        delta=average('continued',0,'shared')-average('continued',step,'shared')
        assert math.isclose(delta/gap,change['share'],abs_tol=1e-10)
    return dict(extendedRows='\n'.join(rows),
                earlyLoss=f"{loss('continued',3):.3f}",
                earlyCommon=f"{100*parts['changes']['three']['share']:.1f}",
                startCal=f"{parts['changes']['three']['initial_offset_only']:.3f}",
                laterCommon=f"{100*parts['changes']['continued']['own']['share']:.1f}",
                extendedFit=count,extendedFlip=stats['vs_rank4']['corrected']+stats['vs_rank4']['lost'],
                extendedClock=f"{perf['wall_s']/60:.1f}",
                withinStart=f"{average('continued',0,'gap'):.3f}",
                withinEnd=f"{average('continued',25,'gap'):.3f}")
