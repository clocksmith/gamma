"""Weights only. Fit a whole stack to a real LoRA's change: a rank-2 shift, a turn of each pair, and two sine steps, each depending on the weights that the step before left. All numbers are fitted together, from the best rank-2 shift, and the start stays an allowed answer.
Rivals: plain cuts of rank 2, 3 and 4. On key and value matrices rank 4 has 1% more numbers than the stack. Control: the same fit with the weights shuffled. No rounding anywhere.
usage: stack.py MODEL BLOCK STARTS STEPS NAME=ADAPTER ...    STARTS is digits, for example 13"""
import sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import torch as t
sys.path[:0] = [str(Path(__file__).resolve().parent.parent)]
from bound import adapter, stored, strongest


def move(x, y, p, unit):
    """The change that the stack makes, worked out without subtracting large numbers. Angles stay within 0.125."""
    out = lambda a, b: t.outer(a, b)
    h = .125*t.tanh(out(p['tr'], p['tc'])); s, c1 = t.sin(h), -2*t.sin(h/2)**2; dx, dy = c1*x-s*y, s*x+c1*y
    dx = dx+unit*out(p['ar'], p['ac'])*t.sin(p['f'][0]*(y+dy)/x.std()+p['f'][1]); dy = dy+unit*out(p['br'], p['bc'])*t.sin(p['f'][2]*(x+dx)/x.std()+p['f'][3])
    S = unit*(p['u'] @ p['v']); return dx+S[:, ::2], dy+S[:, 1::2]


def fit(job):
    model, b, s, name, path, shuffled, seed, turns = job; t.set_num_threads(4); begin = time.time(); w = stored(model, b, s).double(); lora = adapter(path)[b, s]; U, Z, V = strongest(*lora); G = t.Generator().manual_seed(seed)
    if shuffled: w = w.flatten()[t.randperm(w.numel(), generator=G)].view_as(w)
    D = (U*Z) @ V; total = float(D.square().sum()); unit = (total/D.numel())**.5; x, y, X, Y = w[:, ::2], w[:, 1::2], D[:, ::2], D[:, 1::2]; m, n = D.shape; r = lambda k, z: z*t.randn(k, generator=G, dtype=t.float64)
    p = dict(u=U[:, :2]*(Z[:2]/unit).sqrt(), v=(Z[:2]/unit).sqrt()[:, None]*V[:2], tr=r(m, .03), tc=r(n//2, .03), ar=r(m, .3), ac=r(n//2, .3), br=r(m, .3), bc=r(n//2, .3), f=t.tensor([[1., 0, 1, 0], [3., 1, 2, 2], [.3, 0, 6, 1], [.3, 1.57, .3, 1.57]][seed], dtype=t.float64))
    p = {k: q.clone().requires_grad_() for k, q in p.items()}; opt = t.optim.LBFGS(list(p.values()), max_iter=turns, max_eval=2*turns, history_size=20, line_search_fn='strong_wolfe', tolerance_change=1e-9); best = [float(Z[2:].square().sum())/total, 0, 0]

    def close():
        opt.zero_grad(); dx, dy = move(x, y, p, unit); loss = ((dx-X).square().sum()+(dy-Y).square().sum())/total; loss.backward(); now = float(loss.detach()); best[2] += 1; best[1] = best[2] if now < best[0]-1e-4 else best[1]; best[0] = min(best[0], now); return loss
    opt.step(close); left = lambda k: 100*float(Z[k:].square().sum())/total
    return f"{name} {s} block {b} {'shuffled' if shuffled else 'real    '} start {seed}: stack leaves {100*best[0]:.2f}% ({sum(q.numel() for q in p.values())} numbers); plain rank 2 {left(2):.2f}%, rank 3 {left(3):.2f}%, rank 4 {left(4):.2f}% ({4*(m+n)} numbers); last hundredth gained at step {best[1]} of {best[2]}; {time.time()-begin:.0f} s"


if __name__ == '__main__':
    model, b, starts, turns, *pairs = sys.argv[1:]; jobs = [(model, int(b), s, *x.split('='), shuffled, int(seed), int(turns)) for x in pairs for s in 'kv' for seed in starts for shuffled in (False, True)]
    with ProcessPoolExecutor(6) as pool:
        for line in pool.map(fit, jobs): print(line, flush=True)
