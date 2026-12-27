"""How many silent misses a paired test of G1 needs on real code changes, on made-up scores. usage: need.py  (needs numpy)

Every request is independent. A third of the finished replies are silent misses, as 2 of 6 were in RESULT.md, and a quarter of the finished replies is
reviewed. The old and the new score of a reply are normal, with the given AUC, and correlate by r among the right and among the wrong replies.
`catches` is G1's own measure: more wrong replies among the most doubtful quarter. Its cutoff is set on scores without a gain, so that at most 5% pass
there. A real test can't know that cutoff so well. The rows are scenarios, not minimums. The search takes power to rise with the number of misses, but
it dips wherever the cutoff goes up by one: near 80%, a few misses more can pass a little less often. `AUC` is an easier question: a paired one-sided DeLong test at 5%.
"""
from statistics import NormalDist

import numpy as np

SHARE, REVIEWED, POWER = 1/3, 1/4, .8
REQUESTS, MINUTES = 5, 10.4  # requests for one silent miss (2 in 10), and minutes for a request with a thought (104 for ten)
q = NormalDist().inv_cdf


def scores(wrong, a0, a1, r, reps, seed):
    """Two scores for `reps` made-up tests. The wrong replies stand first."""
    rng, n = np.random.default_rng(seed), round(wrong/SHARE)
    x = rng.standard_normal((reps, n))
    y = r*x + (1 - r*r)**.5*rng.standard_normal((reps, n))
    x[:, :wrong] += 2**.5*q(a0)
    y[:, :wrong] += 2**.5*q(a1)
    return x, y


def lead(wrong, *how):
    x, y = scores(wrong, *how)
    k = round(x.shape[1]*REVIEWED)
    old, new = ((np.argpartition(-s, k - 1, 1)[:, :k] < wrong).sum(1) for s in (x, y))
    return new - old


def catches(wrong, a0, a1, r, reps=3000):
    """The share of tests with a gain that pass, and the lead that the cutoff asks for."""
    null = lead(wrong, a0, a0, r, 2*reps, 1)
    cut = next(t for t in range(1, wrong + 2) if (null >= t).mean() <= .05)
    return (lead(wrong, a0, a1, r, reps, 2) >= cut).mean(), cut


def auc(wrong, a0, a1, r, reps=1500):
    passed = 0
    for x, y in zip(*scores(wrong, a0, a1, r, reps, 3)):
        parts = []
        for s in (x, y):
            w, g = s[:wrong], s[wrong:]
            parts.append((np.searchsorted(np.sort(g), w)/len(g), 1 - np.searchsorted(np.sort(w), g)/wrong))
        dw, dg = parts[1][0] - parts[0][0], parts[1][1] - parts[0][1]
        passed += dw.mean() > q(.95)*(dw.var(ddof=1)/len(dw) + dg.var(ddof=1)/len(dg))**.5
    return passed/reps, None


def need(test, *how):
    low, high = 5, 10
    while test(high, *how)[0] < POWER:
        low, high = high, high*2
    while high - low > max(1, low//25):
        middle = (low + high)//2
        low, high = (middle, high) if test(middle, *how)[0] < POWER else (low, middle)
    return high


if __name__ == '__main__':
    print('test | AUC of the old score | of the new | r | silent misses for 80% | requests | hours with a thought')
    for test in (catches, auc):
        for a0, a1 in ((.75, .80), (.75, .85), (.75, .90), (.80, .85)):
            for r in (.85, .5):
                n = need(test, a0, a1, r)
                print(f'{test.__name__} | {a0:.2f} | {a1:.2f} | {r} | {n} | {n*REQUESTS} | {n*REQUESTS*MINUTES/60:.0f}')
    print('\nrequests | silent misses | AUC .75 to | r | how often catches pass | lead asked for | without a gain')
    for requests in (44, 100, 300):
        n = round(requests/REQUESTS)
        for a1, r in ((.80, .5), (.85, .5), (.85, .85)):
            p, cut = catches(n, .75, a1, r, 40000)
            print(f'{requests} | {n} | {a1:.2f} | {r} | {p:.1%} | {cut} | {(lead(n, .75, .75, r, 80000, 1) >= cut).mean():.1%}')
    print('\nwithout a gain the AUC test passes', ', '.join(f'{auc(100, .75, .75, r)[0]:.1%} at r {r}' for r in (.85, .5)))
