"""THOUGHT-SCREEN.md's table: what 9 wrong answers of 62 can show. Made-up scores marked by the plan's own rule. No model, and no answer of the test.

Known from ground_count.py and used here: 9 wrong and 53 right, 15 reviews, 8 databases of which one holds 4 of the wrong ones, the AUC of the thought's length (.609),
and rows that differ from fast's on 2 wrong and 5 right ones. For all 120 eligible answers: 20 and 100, 30 reviews, 19 databases of which one holds 6, .7797, and 7 and 6. Guessed: how the rest is spread over the databases, and what every other score can do.
usage: python3 thought_power.py
"""
from collections import Counter
import random
from statistics import NormalDist

from thought_count import LEAD, leads, weights

DRAWS = 2000
# wrong and right answers on each database, reviews, the length's AUC, and how many wrong and right ones have rows that differ from fast's
FIRST = (4, 1, 1, 1, 1, 1, 0, 0), (7, 7, 7, 7, 7, 6, 6, 6), 15, .609, 2, 5
ALL = (6, 3, 2, 2, 1, 1, 1, 1, 1, 1, 1, *[0]*8), (*[6]*5, *[5]*14), 30, .7797, 7, 6
OTHERS = 10  # single rivals beside the thought's length and the rows that differ
shift = lambda auc: 2**.5*NormalDist().inv_cdf(auc)


def ranks(values):
    """Twice the rank of each value. Equal values share the middle of their ranks, so these are whole numbers."""
    order, below, out = Counter(values), 0, {}
    for v in sorted(order):
        out[v] = 2*below + order[v] + 1
        below += order[v]
    return [out[v] for v in values]


def add(*columns):
    return [sum(x) for x in zip(*columns)]


def draw(rng, which, old, inner, common, weight):
    """All scores share the part `common` of their noise. `weight` is how much the inside of the thought weighs beside the control."""
    bad, good, reviews, long, some, others = which
    wrong, base = [True]*sum(bad) + [False]*sum(good), [d for part in (bad, good) for d, k in enumerate(part) for _ in range(k)]
    n, noise = len(wrong), lambda: rng.gauss(0, 1)
    shared = [noise() for _ in range(n)]
    score = lambda auc: [shift(auc)*w + common**.5*s + (1 - common)**.5*noise() for w, s in zip(wrong, shared)]
    a, b = set(rng.sample(range(sum(bad)), some)), set(rng.sample(range(sum(bad), n), others))
    differ, length = [i in a or i in b for i in range(n)], score(long)
    rivals = [length, differ, *(score(old) for _ in range(OTHERS))]
    answer = ranks(add(ranks(score(old)), ranks(score(old))))  # the inside while the answer was written
    control = add(*map(ranks, rivals), answer)
    thought = ranks(add(ranks(score(inner)), ranks(score(inner))))
    new = add(ranks(control), [weight*x for x in thought])
    mine = weights(new, reviews)
    told = [leads(mine, weights(r, reviews), wrong, base) for r in (*rivals, list(zip(differ, length)), control)]
    ahead = [x >= LEAD for x, _ in told]
    return float(sum(w for w, x in zip(mine, wrong) if x)), all(ahead), all(ahead) and all(y > 0 for _, y in told), ahead[-1]


if __name__ == '__main__':
    rng = random.Random(20261227)
    print('answers, weight, AUC of the other scores, of each signal inside the thought, shared noise | New catches | 2 ahead of all | the whole rule | 2 ahead of its own control alone')
    for which, weight in ((FIRST, 2), (FIRST, 1), (ALL, 2)):
        for old in (.55, .65):
            for common in (.2, .5):
                for inner in (.50, .60, .70, .80, .90):
                    got = [draw(rng, which, old, inner, common, weight) for _ in range(DRAWS)]
                    size = sum(which[0]) + sum(which[1])
                    print(f' {size:3} {weight} {old:.2f} {inner:.2f} {common:.1f} | {sum(x[0] for x in got)/DRAWS:4.1f} of {sum(which[0])} |', ' | '.join(f'{sum(x[k] for x in got)/DRAWS:4.0%}' for k in (1, 2, 3)), flush=True)
