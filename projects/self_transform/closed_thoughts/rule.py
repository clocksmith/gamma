"""The fits, the count and the verdict of PLAN.md. usage: rule.py SCORES.json REQUESTS.jsonl KEY.json   (needs numpy)

SCORES is read_cut.py's. Prints totals only: no id, no maker and no mark of one question.
"""
import json
from pathlib import Path
import sys

import numpy as np

ORDINARY = 'request', 'length', 'cut', 'changed80', 'changes', 'margin', 'entropy', 'closing', 'thought_logp', 'asked'  # read_cut.py's
INNER = 'pass2_thought', 'experts', 'pass2_choice'
FOLDS, RIDGE = 10, 3.  # the 40 makers in ten groups of four, and the weight that holds a fit back
BUDGET, LEAD, INSIDE = 60, 1, .05  # reviews, the lead asked for, and the gain in AUC asked for among questions of the same maker
WRONG, CUT = 62, 211  # what the host counted before the replay


def ranks(x):
    """Places from the least doubtful up. Equal numbers share the middle of theirs."""
    x = np.asarray(x, float)
    return (x[:, None] > x).sum(1) + ((x[:, None] == x).sum(1) - 1)/2


def fit(x, y):
    """Logistic regression with a ridge on everything but the constant, by Newton steps."""
    x, w = np.column_stack([np.ones(len(x)), x]), np.zeros(x.shape[1] + 1)
    hold = RIDGE*np.eye(len(w))
    hold[0, 0] = 1e-6
    for _ in range(12):
        p = 1/(1 + np.exp(-np.clip(x @ w, -30, 30)))
        w = w - np.linalg.solve((x*(p*(1 - p))[:, None]).T @ x + hold, x.T @ (p - y) + hold @ w)
    return w


def held_out(x, wrong, makers, fresh=None, whose=None):
    """A doubt for every row, or for every fresh one, from a fit on `x` that saw no question of its maker."""
    fresh, whose = (x, makers) if fresh is None else (fresh, whose)
    names = sorted(set(makers))
    old, new = (np.array([names.index(m) % FOLDS for m in who]) for who in (makers, whose))
    out = np.empty(len(fresh))
    for f in range(FOLDS):
        a, b = old != f, new == f
        mean, scale = x[a].mean(0), x[a].std(0) + 1e-9
        w = fit((x[a] - mean)/scale, wrong[a].astype(float))
        out[b] = w[0] + ((fresh[b] - mean)/scale) @ w[1:]
    return out


def caught(doubt, wrong, budget):
    """Wrong answers among the `budget` most doubtful. Ties at the edge share its places evenly."""
    edge = np.sort(doubt)[::-1][budget - 1]
    above, level = doubt > edge, doubt == edge
    return wrong[above].sum() + (budget - above.sum())*wrong[level].mean()


def pairs(doubt, wrong):
    a, b = doubt[wrong][:, None], doubt[~wrong][None, :]
    return ((a > b) + (a == b)/2).sum(), a.size*b.size


def auc(doubt, wrong, makers=None):
    """How often a wrong answer is more doubtful than a right one. With makers, only pairs of the same maker count."""
    groups = [np.ones(len(wrong), bool)] if makers is None else [makers == m for m in sorted(set(makers))]
    won, of = np.sum([pairs(doubt[g], wrong[g]) for g in groups], 0)
    return won/of


def judge(new, ordinary, fitted, wrong, makers, budget=BUDGET, least=LEAD, inside=INSIDE):
    """The new ranking against every ordinary one. The best of them is picked with the marks in hand, which favours the ordinary side."""
    best = max(caught(o, wrong, budget) for o in ordinary)
    lead = caught(new, wrong, budget) - best
    without = []
    for m in sorted(set(makers)):  # the same rankings without one maker's questions, and the same share reviewed
        rest = makers != m
        n = round(budget*rest.sum()/len(rest))
        without.append(caught(new[rest], wrong[rest], n) - max(caught(o[rest], wrong[rest], n) for o in ordinary))
    gain = auc(new, wrong, makers) - auc(fitted, wrong, makers)
    return dict(best=best, lead=lead, least_without_a_maker=min(without), gain_inside_makers=gain, passes=bool(lead >= least - 1e-9 and min(without) > 1e-9 and gain > inside))


def compare(x, score, wrong, makers):
    """`x` holds the ordinary numbers, each larger where an answer is more doubtful, and `score` the one score from the internal signals."""
    wrong, makers = np.asarray(wrong, bool), np.asarray(makers)
    old, new = held_out(x, wrong, makers), held_out(np.column_stack([x, score]), wrong, makers)
    return judge(new, [*x.T, old], old, wrong, makers) | dict(old=old, new=new)


def decide(scores, requests, key):
    found, key = json.loads(Path(scores).read_text()), json.loads(Path(key).read_text())
    options = {r['id']: r['options'] for r in map(json.loads, Path(requests).read_text().splitlines())}
    rows = found['rows']
    if not found['valid'] or found['limit'] != 100 or not {r['id'] for r in rows} == set(key) == set(options) or len(rows) != len(key):
        raise SystemExit('void, or other questions')
    wrong = np.array([options[r['id']][r['choice']] != key[r['id']] for r in rows])
    makers, cut = np.array([r['id'].split('-')[0] for r in rows]), np.array([r['cut'] for r in rows], bool)
    if (wrong.sum(), cut.sum()) != (WRONG, CUT):
        raise SystemExit(f'{wrong.sum()} wrong and {cut.sum()} cut, where the host counted {WRONG} and {CUT}')
    column = lambda k: np.array([r[k] for r in rows], float)
    x, parts = np.column_stack([column(k) for k in ORDINARY]), [ranks(column(k)) for k in INNER]
    score = sum(parts)
    r = compare(x, score, wrong, makers)
    old, new = r.pop('old'), r.pop('new')
    print(json.dumps({k: v if isinstance(v, bool) else round(float(v), 3) for k, v in r.items()}))
    print('ranking | caught in 60 of 240 | AUC | AUC inside makers | caught in 53 of the 211 cut | AUC there')
    for name, d in (*zip(ORDINARY, x.T), ('all ordinary, fitted', old), ('internal signals alone', score), ('ordinary and internal signals, fitted', new), ('only the two of the thought', parts[0] + parts[1]),
                    ('only the one of the choice', parts[2])):
        print(f'{name} | {caught(d, wrong, BUDGET):.1f} | {auc(d, wrong):.3f} | {auc(d, wrong, makers):.3f} | {caught(d[cut], wrong[cut], 53):.1f} | {auc(d[cut], wrong[cut]):.3f}')
    print('pass: a plan for fresh draws' if r['passes'] else 'stop: no fresh draws')


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    decide(*sys.argv[1:])
