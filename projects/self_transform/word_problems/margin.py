"""How often is the verdict of the frozen fits wrong, and how often does it decide? Made-up scores only, nothing is fitted.

The truth is known: the lead of a score in 8 million made-up rows. Panels are drawn from the same source, with invalid answers and pairs of like questions.
"""
import json, os, sys
os.environ["VECLIB_MAXIMUM_THREADS"] = "1"
import multiprocessing as mp, numpy as np, score as S
N, INVALID, PAIRED = 3790, 0.03, 0.02

def draw(rng, n, wrong, pull, gain, own):
    """z: what both scores see. x: what only the states see. e: noise of the second score. Pairs share everything but the outcome."""
    z, x, e = rng.normal(size=(3, n)); k = int(n * PAIRED / 2)
    for v in (z, x, e): v[:k] = v[k:2 * k]
    y = (pull * z + 1.0 * x + np.log(wrong / (1 - wrong)) * 1.25 + rng.logistic(size=n) > 0).astype(float); valid = (rng.random(n) >= INVALID).astype(int); y[valid == 0] = 1
    return y, valid, z, (z + gain * x + own * e) / np.sqrt(1 + gain ** 2 + own ** 2), np.r_[np.arange(k), np.arange(n - k)]

def true(wrong, pull, gain, own, n=8_000_000):
    y, valid, a, b, _ = draw(np.random.default_rng(11), n, wrong, pull, gain, own); k = n // 4
    def hit(s): s = np.where(valid == 0, np.inf, s); return y[np.argpartition(-s, k)[:k]].sum()
    return (hit(b) - hit(a)) / k

def setup(a):
    wrong, pull, own, goal = a
    if goal == 0 and own == 0: return *a, 0.0, 0.0
    lo, hi = 0.0, 2.0
    for _ in range(13):
        mid = (lo + hi) / 2; lo, hi = (mid, hi) if true(wrong, pull, mid, own, 2_000_000) < goal else (lo, mid)
    return *a, (lo + hi) / 2, true(wrong, pull, (lo + hi) / 2, own)

def panel(a):
    seed, wrong, pull, own, gain = a; rng = np.random.default_rng(seed); y, valid, z, h, group = draw(rng, N, wrong, pull, gain, own)
    p = {"O+T": z, "O+T+H": h}; tie = rng.permutation(N); lo, hi = S.bounds(p, y, valid, tie, group.tolist(), "O+T+H", "O+T", 1000, seed)
    return S.lead(p, y, valid, tie, "O+T+H", "O+T", np.arange(N)), lo, hi

if __name__ == "__main__":
    runs = int(sys.argv[1]); cases = [(w, p, o, g) for w, p in ((.3, 1.2), (.5, 1.2), (.5, .6)) for o in (.1, .4) for g in (0.0, .02, .04, .06)]
    with mp.Pool(8) as pool:
        for c, (w, pull, own, goal, gain, lead) in enumerate(pool.imap(setup, cases)):
            r = np.array(pool.map(panel, [(10_000 * c + i, w, pull, own, gain) for i in range(runs)], chunksize=20))
            x = dict(panels=runs, answers=N, wrong=w, pull=pull, own_noise=own, true_lead=lead, mean_lead=r[:, 0].mean(), sd=r[:, 0].std(), lower_bound_above_margin=np.mean(r[:, 1] > .02), upper_bound_below_margin=np.mean(r[:, 2] < .02),
                     lower_bound_misses_truth=np.mean(r[:, 1] > lead), upper_bound_misses_truth=np.mean(r[:, 2] < lead))
            print(json.dumps({k: round(float(v), 4) if isinstance(v, float) else v for k, v in x.items()}), flush=True)
