"""What can G1-SCREEN.md's screen see? Planted differences, marked by its own rule. Made-up scores, no model and no real answers.

One arm answers 32 messages. An answer is wrong with chance `rate`. Seven rivals: two have the AUC `old`, five have .05 less, and the strongest on
the drawn answers counts. The new score has the AUC `new`. All scores share `SAME` of their noise, because the new one contains the rivals' own
columns. Draws with fewer than 6 wrong or 6 right answers end at step 0 and are counted apart.
usage: python3 g1_power.py
"""
from bisect import bisect_left, bisect_right
import random
from statistics import NormalDist

SAME, DRAWS, MESSAGES, LEADS, FEWEST = .7, 2000, 32, (0, .03, .05), 6
ppf = NormalDist().inv_cdf


def auc(score, wrong):
    good = sorted(s for s, w in zip(score, wrong) if not w)
    bad = [s for s, w in zip(score, wrong) if w]
    return sum(bisect_left(good, s) + bisect_right(good, s) for s in bad)/2/len(bad)/len(good)


def draw(rng, rate, old, new):
    noise = lambda: [rng.gauss(0, 1) for _ in range(MESSAGES)]
    wrong, common = [rng.random() < rate for _ in range(MESSAGES)], noise()
    if not FEWEST <= sum(wrong) <= MESSAGES - FEWEST:
        return None
    score = lambda a: auc([2**.5*ppf(a)*w + SAME**.5*c + (1 - SAME)**.5*n for w, c, n in zip(wrong, common, noise())], wrong)
    return score(new) - max(score(a) for a in (old, old, *[old - .05]*5))


if __name__ == '__main__':
    rng = random.Random(20261226)
    print('wrong  rival  new | too few | mean lead | goes on if the lead is at least', *LEADS)
    for rate in (.2, .35, .5):
        for old, new in ((.75, .75), (.75, .80), (.75, .85), (.75, .90)):
            got = [draw(rng, rate, old, new) for _ in range(DRAWS)]
            seen = [x for x in got if x is not None]
            print(f' {rate:.2f}   {old:.2f}  {new:.2f} | {1 - len(seen)/DRAWS:7.0%} | {sum(seen)/len(seen):+9.3f} |', *(f'{sum(x >= d for x in seen)/len(seen):5.0%}' for d in LEADS))
