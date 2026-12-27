"""How often PLAN.md's replay and its fresh draws pass on made-up numbers. usage: power.py [TRIALS]  (needs numpy, a few minutes)

240 answers of 40 makers, 62 wrong. Whether one is wrong depends on its maker and on itself. `CLUSTER` is set so that wrong answers bunch by maker as the
host counted: 26 makers have one, and the ten worst hold 38. Eight ordinary numbers see part of that with noise. The internal score is one number.
In the worlds with a gain it sees something of the question that the ordinary numbers don't. In `maker alone` it knows how hard the maker is and nothing
else. In `maker and shared` it also sees part of what the ordinary numbers see of the question.
Fits, folds, budget and rule are those of rule.py. A real run differs: its numbers aren't normal, and the ordinary ones may be weaker or stronger.
"""
import sys

import numpy as np

import rule

ROWS, MAKERS, WRONG, CLUSTER = 240, 40, 62, 1.15


def draw(rng, ordinary, gain, maker, shared=.5, rows=ROWS, level=None):
    """One made-up run, and how hard its makers are. A second run of the same makers takes that `level`."""
    makers, level = np.arange(rows) % MAKERS, rng.standard_normal(MAKERS) if level is None else level
    own, more, hard = rng.standard_normal(rows), rng.standard_normal(rows), level[makers]
    truth = ordinary*own + gain*more + CLUSTER*hard + rng.standard_normal(rows)
    wrong = truth > np.sort(truth)[-round(WRONG*rows/ROWS) - 1]
    seen = own + .3*hard
    x = np.column_stack([seen[:, None] + np.array([.7, 1, 1, 1.5, 2])*rng.standard_normal((rows, 5)), rng.standard_normal((rows, 3))])
    score = shared*own + (more if gain else 0) + maker*hard + .7*rng.standard_normal(rows)
    return x, score, wrong, makers, level


WORLDS = {'no gain': (0, 0), 'maker alone': (0, 1, 0), 'maker alone, strongly': (0, 2, 0), 'maker and shared': (0, 1), 'maker and shared, strongly': (0, 2), 'some gain': (.8, 0), 'more gain': (1.2, 0), 'much gain': (2., 0)}
BARS = range(1, 9)


def replay(trials):
    print('the replay: 240 stored answers, 60 reviews. Every bar for the lead, with the other two conditions')
    print('world | AUC of the fitted ordinary numbers | with the internal score | makers with a wrong answer | held by the ten worst | caught by the best ordinary ranking | lead in the middle | '
          'leads by 8 without them | ' + ' | '.join(f'passes at {n}' for n in BARS))
    for ordinary in (.6, 1.2, 2.):
        for name, world in WORLDS.items():
            rng, rows = np.random.default_rng(1), []
            for _ in range(trials):
                x, score, wrong, makers, _ = draw(rng, ordinary, *world)
                r = rule.compare(x, score, wrong, makers)
                n = np.sort(np.bincount(makers, wrong))[::-1]
                rows.append((rule.auc(r['old'], wrong), rule.auc(r['new'], wrong), (n > 0).sum(), n[:10].sum(), r['best'], r['lead'], r['least_without_a_maker'] > 1e-9 and r['gain_inside_makers'] > rule.INSIDE))
            r = np.array(rows, float)
            print(f'ordinary {ordinary}, {name} | ' + ' | '.join(f'{r[:, k].mean():.{d}f}' for k, d in ((0, 3), (1, 3), (2, 1), (3, 1), (4, 1))) + f' | {np.median(r[:, 5]):.1f} | {(r[:, 5] >= 8).mean():.1%} | '
                  + ' | '.join(f'{((r[:, 5] >= n - 1e-9) & (r[:, 6] > 0)).mean():.1%}' for n in BARS), flush=True)


FRESH, REVIEWS, AHEAD = 400, 100, 6  # PLAN.md's step 3


def fresh(trials):
    """Both fits are frozen on the 240 and judged on new questions of the same makers, each by the fit that never saw its maker."""
    print('\nfresh draws: 400 questions, 100 reviews, both rankings frozen on the 240')
    print('world | lead in the middle | leads by 6 | passes')
    for ordinary in (.6, 1.2, 2.):
        for name, world in WORLDS.items():
            rng, rows = np.random.default_rng(2), []
            for _ in range(trials):
                x, score, wrong, makers, level = draw(rng, ordinary, *world)
                x2, score2, wrong2, makers2, _ = draw(rng, ordinary, *world, rows=FRESH, level=level)
                old, new = rule.held_out(x, wrong, makers, x2, makers2), rule.held_out(np.column_stack([x, score]), wrong, makers, np.column_stack([x2, score2]), makers2)
                single = max(range(x.shape[1]), key=lambda k: rule.caught(x[:, k], wrong, rule.BUDGET))  # picked on the 240 too
                r = rule.judge(new, [old, x2[:, single]], old, wrong2, makers2, REVIEWS, AHEAD)
                rows.append((r['lead'], r['passes']))
            r = np.array(rows, float)
            print(f'ordinary {ordinary}, {name} | {np.median(r[:, 0]):.1f} | {(r[:, 0] >= AHEAD).mean():.1%} | {r[:, 1].mean():.1%}', flush=True)


if __name__ == '__main__':
    trials = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    replay(trials)
    fresh(trials)
