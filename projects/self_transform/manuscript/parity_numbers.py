"""One-axis coding on a common distribution of physical starts."""
from fractions import Fraction as F
import json
from pathlib import Path

def parity_values():
    b=json.loads(Path('../inkling_warp_v11/phase_nonlinear/bounds.json').read_bytes())
    i,l,u=b['intersections'],b['lower'],b['upper']
    assert i['ball']==[1,13,73,233] and i['min_extra']==8
    assert min(sum(r[2:]) for r in i['table'] if 0<r[0]<=4)==36
    assert [r['size'] for r in l['cases']]==list(range(7,20))
    assert all(r['exclusion']>=r['required']==36*r['size']-224 for r in l['cases'])
    n=4096*256
    assert l['total']==256*(4*4096-224)-(320-36)*4096
    assert F(l['total'],n)==F(l['parity_min'])==F(726,256)
    assert F(u['common_total'],n)==F(u['common'])<F(l['parity_min'])<F(u['worst'])
    assert F(l['parity_min'])-F(u['common'])==F(u['common_gap'])
    assert F(u['two_axes'])<F(u['trits'])<F(l['parity_min'])
    return dict(parCost=u['common'],parBound=str(l['total']//4096),
                parGap=u['common_gap'],parSaving=f"{100*float(F(u['common_gap'])/F(l['parity_min'])):.3f}")
