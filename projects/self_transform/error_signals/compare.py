"""The one measure of G1: wrong answers found when a fixed share of the answers is reviewed. No model, no network."""
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

STRENGTHS = (1e-4, 1e-3, 1e-2, 1e-1, 1.)  # the same grid for every method


def model(c):
    return make_pipeline(StandardScaler(), LogisticRegression(C=c, max_iter=5000))


def loss(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(np.where(y, np.log(p), np.log(1 - p))))


def fit(x, y, groups, folds=5):
    """A logistic fit whose strength is chosen by log loss on groups left out of the fitting rows."""
    parts = list(GroupKFold(min(folds, len(set(groups)))).split(x, y, groups))
    def held(c):
        p = np.empty(len(y))
        for a, b in parts:
            p[b] = model(c).fit(x[a], y[a]).predict_proba(x[b])[:, 1]
        return loss(p, y)
    return model(min(STRENGTHS, key=held)).fit(x, y)


def cross(x, y, groups, folds=10):
    """The chance of an error for every row, from fits that never saw a row of its group."""
    p = np.empty(len(y))
    for a, b in GroupKFold(min(folds, len(set(groups)))).split(x, y, groups):
        p[b] = fit(x[a], y[a], groups[a]).predict_proba(x[b])[:, 1]
    return p


def reviewed(score, share):
    """The rows a reviewer would see: the highest scores, ties by order."""
    n = round(share*len(score))
    out = np.zeros(len(score), bool)
    out[np.argsort(-np.asarray(score, float), kind='stable')[:n]] = True
    return out


def found(score, wrong, share):
    r = reviewed(score, share)
    return dict(found=int((r & wrong).sum()), missed=int((~r & wrong).sum()), false_alarms=int((r & ~wrong).sum()))


def auc(score, wrong):
    a, b = np.asarray(score)[wrong], np.asarray(score)[~wrong]
    return float((a[:, None] > b).mean() + (a[:, None] == b).mean()/2)


def spread(one, two, wrong, groups, share, draws=2000, seed=1):
    """The lead of one over two in errors found, with whole groups drawn again. The budget is set again in every draw."""
    rng, names = np.random.default_rng(seed), np.unique(groups)
    at = {g: np.flatnonzero(groups == g) for g in names}
    leads = []
    for _ in range(draws):
        i = np.concatenate([at[g] for g in rng.choice(names, len(names))])
        leads.append(found(one[i], wrong[i], share)['found'] - found(two[i], wrong[i], share)['found'])
    return [float(v) for v in np.percentile(leads, [2.5, 50, 97.5])]


def report(title, wrong, groups, methods, rival, shares=(.1, .25, .5)):
    print(f'\n{title}: {len(wrong)} answers, {int(wrong.sum())} wrong, {len(set(groups))} groups')
    print('by chance', {s: round(float(s*wrong.sum()), 1) for s in shares}, 'at most', {s: int(min(round(s*len(wrong)), wrong.sum())) for s in shares})
    for name, score in methods.items():
        cells = [found(score, wrong, s) for s in shares]
        if name == rival:
            lead = ''
        else:
            ahead = cells[shares.index(.25)]['found'] - found(methods[rival], wrong, .25)['found']
            low, _, high = spread(score, methods[rival], wrong, groups, .25)
            lead = f'  lead at 25%: {ahead:+d} ({low:+.0f} to {high:+.0f})'
        print(f'  {name:42s} AUC {auc(score, wrong):.3f}  found', '/'.join(str(c['found']) for c in cells), lead)
