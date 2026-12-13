"""Two translation-invariant losses with instrumented derivatives on scalar logits only."""
import math
import torch as t
from score import fit_intercept

def index(rows):
    positive,negative={},{}
    for j,row in enumerate(rows):
        label=row['gold']
        if label not in ('YES','NO') or type(row['pair']) is not int:
            raise ValueError('pair or label')
        group=positive if label=='YES' else negative
        if row['pair'] in group:raise ValueError('duplicate')
        group[row['pair']]=j
    if not positive or positive.keys()!=negative.keys():raise ValueError('unbalanced pair')
    keys=sorted(positive)
    return tuple(t.tensor([group[k] for k in keys],dtype=t.long) for group in (positive,negative))

def evaluate(arm,ms,indices):
    yes,no=indices
    if ms.ndim!=1 or len(ms)!=2*len(yes) or not t.isfinite(ms).all():
        raise ValueError('bad margins')
    # Solve and form the scalar loss at double precision. Backward casts derivatives to
    # the input precision for propagation through the original model.
    v=ms.double()
    p=v[yes]
    n=v[no]
    sp=t.nn.functional.softplus
    if arm=='profile':
        b=fit_intercept(ms.detach().tolist())
        loss=(sp(-p-b,threshold=50)+sp(n+b,threshold=50)).mean()/2
    elif arm=='paired':
        b=0.
        loss=sp((n-p)/2,threshold=50).mean()
    else: raise ValueError('unknown objective')
    if not t.isfinite(loss) or not math.isfinite(b):raise ArithmeticError('nonfinite')
    return loss,b

def check_grad(arm,grad,indices):
    if grad is None or not t.isfinite(grad).all():raise ArithmeticError('gradient')
    pos,neg=indices
    g=grad.double()
    delta=float(g.sum().abs())
    worst=float((g[pos]+g[neg]).abs().max())
    if delta>1.e-6 or (arm=='paired' and worst>1.e-6):raise ArithmeticError('invariance violated')
    return dict(total_grad=delta,largest_pair_grad=worst)
