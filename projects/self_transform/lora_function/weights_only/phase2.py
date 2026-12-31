"""Two repairs after 1B's review. (3b) the phase code by exact descent on the squared error, from several starts. (4) left vectors made from the stored weights with one u for all blocks: a_l = W_l u.
Also a stronger plain rival: q, k, v and r of a block read the same input, so their cuts can share input vectors.  usage: phase2.py MODEL OUT.json NAME=ADAPTER..."""
import json, math, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import torch as t
from bound import adapter, stored, strongest, plain, missed

GRID = t.arange(16, dtype=t.float64)*math.pi/8


def side(p, q, b, g):
    """Best grid phase for every row, given the other side's phases: least |R - g sin(a+b)|^2 exactly."""
    c2, s2 = (2*b).cos().sum(), (2*b).sin().sum(); s, c = GRID.sin(), GRID.cos()
    return GRID[(-2*g*(p[:, None]*s + q[:, None]*c) - .5*g*g*((2*GRID).cos()*c2 - (2*GRID).sin()*s2)).argmin(1)]


def table(a, b): return t.stack([a.sin(), a.cos()], 1), t.stack([b.cos(), b.sin()], 1)


def gain(L, R, a, b):
    x, y = table(a, b); dot = ((x.T @ L)*(y.T @ R)).sum(); return float(dot/((x.T @ x)*(y.T @ y)).sum().clamp_min(1e-30)), float(dot)


def descend(L, R, a, b, rounds):
    g, dot = gain(L, R, a, b); last = -1.
    for _ in range(rounds):
        a = side(L @ (R.T @ b.cos()), L @ (R.T @ b.sin()), b, g); g, dot = gain(L, R, a, b)
        b = side(R @ (L.T @ a.cos()), R @ (L.T @ a.sin()), a, g); g, dot = gain(L, R, a, b)
        if g*dot <= last*(1+1e-7): break
        last = g*dot
    return g*dot, a, b, g


def starts(L, R, seed):
    p, z, q = strongest(R.T, L); u, v = p[:, 0], q[0]; k = min(1, len(z)-1); snap = lambda x: (x/(math.pi/8)).round()*math.pi/8
    yield snap(t.atan2(p[:, 0]*z[0].sqrt(), p[:, k]*z[k].sqrt())), snap(t.atan2(q[k]*z[k].sqrt(), q[0]*z[0].sqrt()))
    for part in (.3, .5, .8):  # one plain direction: sizes on one side, signs on the other
        yield snap((u/(part*u.abs().max())).clamp(-1, 1).asin()), t.where(v >= 0, 0., math.pi).double()
        yield t.where(u >= 0, 0., math.pi).double(), snap((v/(part*v.abs().max())).clamp(-1, 1).asin())
    for i in range(2):
        gen = t.Generator().manual_seed(seed+i); yield tuple(GRID[t.randint(16, (n,), generator=gen)] for n in (len(L), len(R)))


def phase(u, s, v, count, seed=0):
    terms, total = [], float((s*s).sum()); rest = lambda skip: (t.cat([u*s]+[-g*table(a, b)[0] for i, (a, b, g) in enumerate(terms) if i != skip], 1), t.cat([v.T]+[table(a, b)[1] for i, (a, b, g) in enumerate(terms) if i != skip], 1))
    for _ in range(count): terms.append(max((descend(*rest(None), a, b, 60) for a, b in starts(*rest(None), seed)), key=lambda x: x[0])[1:])
    for _ in range(4):
        for i in range(count): a, b, g = terms[i]; terms[i] = descend(*rest(i), a, b, 20)[1:]
    return missed(total, [table(a, b) for a, b, _ in terms], u, s, v)[0]


def one(job):
    (block, site), a, b = job; t.set_num_threads(1); u, s, v = strongest(a, b); total = float((s*s).sum()); return dict(block=block, site=site, total=total, phase=phase(u, s, v, 2, 11*block), plain=plain(u, s, v, total, 2, 4))


def shared_left(model, pairs, mixed):
    """How much of the strongest left vector of each matrix lies along W_l u, with one u for a site's 12 even blocks, scored on the odd ones. Squared cosine."""
    out = {}
    for site in ('q', 'k', 'v', 'r'):
        rows = [k for k in pairs if k[1] == site]
        if not rows: continue
        N, C, w = t.zeros(2304, 2304, dtype=t.float64), t.zeros(2304, 2304, dtype=t.float64), {}
        for k in rows:
            x = stored(model, *k).double(); x = x[t.randperm(len(x), generator=t.Generator().manual_seed(k[0]))] if mixed else x; w[k] = x, strongest(*pairs[k])[0][:, 0]
            if k[0] % 2 == 0: h = x.T @ w[k][1]; N += x.T @ x; C += t.outer(h, h)
        L = t.linalg.cholesky(N+.1*N.trace()/2304*t.eye(2304, dtype=t.float64)); M = t.linalg.solve_triangular(L, t.linalg.solve_triangular(L, C, upper=False).T, upper=False)
        u = t.linalg.solve_triangular(L.T, t.linalg.eigh((M+M.T)/2)[1][:, -1:], upper=True)[:, 0]
        cos = {h: [float((w[k][1] @ (w[k][0] @ u))**2/(w[k][0] @ u).square().sum()) for k in rows if k[0] % 2 == h] for h in (0, 1)}; out[site] = [100*sum(c)/len(c) for c in cos.values()]+[100/len(w[rows[0]][0])]
    return out


def shared_right(pairs):
    """Plain cut before rounding, as many numbers: two directions a matrix, or directions of q, k, v, r stacked, which share their 2304 input numbers."""
    kept, stacked, total = 0., 0., 0.
    for block in range(24):
        P = [pairs[block, s] for s in 'qkvr' if (block, s) in pairs]; z = [strongest(a, b)[1]**2 for a, b in P]; kept += sum(float(x[:2].sum()) for x in z); total += sum(float(x.sum()) for x in z)
        A, r = t.cat([a for a, _ in P]), P[0][0].shape[0]; B = t.block_diag(*[b for _, b in P]); m = B.shape[0]; n = 2*(m+2304*len(P))/(m+2304); e = strongest(A, B)[1]**2; stacked += float(e[:int(n)].sum()+(n-int(n))*e[int(n)])
    return 100*(1-kept/total), 100*(1-stacked/total)


if __name__ == '__main__':
    receipt = {}
    d = t.stack([t.tensor([math.sin(math.pi/8), math.sin(math.pi/4), math.sin(3*math.pi/8), 1.], dtype=t.float64)]*6, 1); u, s, v = t.linalg.svd(d, full_matrices=False); receipt['example 4 by 6'] = phase(u, s, v, 1)/float((s*s).sum()); print("1B's 4 by 6 example, left out: %.2e" % receipt['example 4 by 6'])
    gen = t.Generator().manual_seed(3); a, b = (GRID[t.randint(16, (n,), generator=gen)] for n in (1024, 2304)); c, e = (GRID[t.randint(16, (n,), generator=gen)] for n in (1024, 2304)); D = (a[:, None]+b).sin()+.5*(c[:, None]+e).sin(); u, s, v = t.linalg.svd(D, full_matrices=False); receipt['two planted sines'] = phase(u[:, :6], s[:6], v[:6], 2)/float((s*s).sum()); print('two planted sines, left out: %.4f' % receipt['two planted sines'])
    for item in sys.argv[3:]:
        name, folder = item.split('=', 1); pairs = adapter(folder)
        with ProcessPoolExecutor(12) as pool: R = list(pool.map(one, [(k, *x) for k, x in sorted(pairs.items())]))
        S = sum(r['total'] for r in R); t.set_num_threads(8)
        x = receipt[name] = dict(rows=R, sines=100*sum(r['phase'] for r in R)/S, plain=100*sum(r['plain'] for r in R)/S, sines_lower=sum(r['phase'] < r['plain'] for r in R), ties=sum(r['phase'] == r['plain'] for r in R),
                                 shared_u=dict(real=shared_left(sys.argv[1], pairs, False), mixed=shared_left(sys.argv[1], pairs, True)), apart_and_shared_inputs=shared_right(pairs))
        print(name, 'left out: 2 sines %.2f%%, rank 2 at 4 bits %.2f%%, sines lower in %d of %d, ties %d' % (x['sines'], x['plain'], x['sines_lower'], len(R), x['ties']))
        for m, y in x['shared_u'].items(): print('  shared u,', m, 'squared cosine in percent [even, odd, chance]:', {k: [round(z, 2) for z in v] for k, v in y.items()})
        print('  plain cut of q,k,v,r before rounding, same count of numbers, left out: apart %.2f%%, sharing input vectors %.2f%%' % x['apart_and_shared_inputs'], flush=True)
    Path(sys.argv[2]).write_text(json.dumps(receipt))
