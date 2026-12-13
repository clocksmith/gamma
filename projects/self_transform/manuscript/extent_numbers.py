"""Conservative floors from integer certificates, no checkpoint access on build."""
from pathlib import Path
import math,json,runpy

def extent_values():
    root=Path('../inkling_warp_v11/extent')
    rec=json.loads((root/'distance.json').read_text())
    second=json.loads((root/'independent.json').read_text())
    arithmetic=runpy.run_path(str(root/'check.py'))['arithmetic']
    assert arithmetic(rec)==second['checked']
    assert all(rec[key]==value for key,value in second['data'].items())
    def floor(x):
        percent=x*10000//rec['fixed']
        return f'{percent//100}.{percent%100:02d}'
    def row(title,a):
        f=a['limits']['4']
        cells=[f['exact_floor'],f['fp32_floor'],a['rounded4_floor']]
        return ' & '.join([title,f"{a['binary_rank']:,}",*map(floor,cells)])+r' \\'
    arms=rec['arms']
    a=arms['coupling']
    assert arms['translation']['binary_rank']==1
    assert a['binary_rank']==arms['placebo']['binary_rank']==a['cols']==1536
    assert a['passed'] and arms['placebo']['passed'] and not arms['translation']['passed']
    movement=100*math.sqrt(a['energy']/rec['frobenius_squared'])
    return dict(extentRows='\n'.join(row(label,arms[k]) for label,k in (
        ('Translation','translation'),('Random mask','placebo'),('Paired weights','coupling'))),
        extentActive=f"{a['rows']:,}",extentNorm=f'{movement:.4f}',
        extentBound=floor(a['limits']['4']['exact_floor']),
        extentRank=f"{a['binary_rank']:,}",extent64=floor(a['limits']['64']['exact_floor']))
