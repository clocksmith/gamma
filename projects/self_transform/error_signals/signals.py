"""The two sides of G1 as numbers. Both see only what exists when an answer is finished, before anyone checks it, and the marks of earlier answers.

The rivals use what any checker can read: the scores of the written tokens, the model's own Yes or No about its query, plain counts, the words of
the question and the query, and `past`, the share of wrong answers so far on the same database. The new score has all of that and the inside:
earlier passes, the choice of experts, and a probe on the state after pass 3. So the inside is the only thing that can make it lead.
`past` never counts the scored answer or any answer to the same key query. Otherwise a lead could mean only that some databases are hard.
A query that fails or returns nothing is wrong for certain, because every key returns rows. Every score puts those first, and the fits are made
on the others, so no side has to learn it.
"""
from dataclasses import dataclass, fields
import re

import numpy as np
from sklearn.decomposition import PCA
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler

from compare import STRENGTHS, fit, loss

DIRECTIONS = 64  # of the states that the probe may use
SITE, WHERE = 2, (3, 1)  # after pass 3: averaged over the tokens that name something, and at the last step
OLD = 5  # `past` starts from the share over all databases, which weighs as much as this many answers
SHAPE = (r'\bjoin\b', r'\bselect\b', r'\bgroup by\b', r'\border by\b', r'\bwhere\b', r'\bdistinct\b', r'\b(?:union|intersect|except)\b', r'\bin\s*\(', r'\blike\b', r'[<>=]')
SIMPLE = {'mean log-probability': (0, -1), 'sum of log-probabilities': (1, -1), 'lowest log-probability': (2, -1), 'lowest margin': (4, -1), 'lowest log-probability of a name': (8, -1), 'asked itself': (15, -1), 'length': (17, 1)}
# Which columns each fit gets. All but `new` are rivals.
FITS = {'new': ('ordinary', 'past', 'words', 'inner', 'states'), 'words': ('ordinary', 'past', 'words'), 'fitted': ('ordinary', 'past'), 'log-probability and the past': ('scores', 'past')}


@dataclass
class Rows:
    """Answers: their ordinary and inner columns, states, words, whether they are wrong, their database and their key query's number. `dead` marks the queries that
    fail or return nothing."""
    ordinary: np.ndarray
    inner: np.ndarray
    states: np.ndarray
    words: np.ndarray
    dead: np.ndarray
    wrong: np.ndarray
    database: np.ndarray
    query: np.ndarray

    def at(self, i):
        return Rows(*(getattr(self, f.name)[i] for f in fields(self)))

    def __add__(self, other):
        return Rows(*(np.concatenate([getattr(self, f.name), getattr(other, f.name)]) for f in fields(self)))

    def __len__(self):
        return len(self.wrong)


def named(r):
    s = {k: np.array(v, float) for k, v in r['seen'].items()}
    some = s['names'] > 0
    return s, lambda k: s[k][some] if some.any() else s[k]


def ordinary(r):
    s, part = named(r)
    out = [f(s[k]) for k, f in (('logp', np.mean), ('logp', np.sum), ('logp', np.min), ('margin', np.mean), ('margin', np.min), ('entropy', np.mean), ('entropy', np.max))]
    out += [f(part(k)) for k, f in (('logp', np.mean), ('logp', np.min), ('margin', np.min), ('entropy', np.max))]
    out += [part('logp')[0], part('margin')[0], s['logp'][-1], float((s['logp'] < np.log(.5)).sum())]
    sql = r['answer'].lower()
    return [*map(float, out), r['sure'] or 0., float(bool(r['ended'])), np.log1p(r['answer_tokens']), np.log1p(r['prompt_tokens']), *(float(len(re.findall(p, sql))) for p in SHAPE)]


def inner(r):
    s, part = named(r)
    return [*(float(f(part(k))) for k in ('pass1', 'pass2') for f in (np.mean, np.min)), *(float(s[k].mean()) for k in ('same1', 'same2')),
            *(float(np.mean(s[f'lead{n}'])) for n in range(5)), *(float(np.min(s[f'lead{n}'])) for n in range(5))]


def states(raw, count):
    """The rows of states.f16 that the probe reads."""
    x = np.frombuffer(raw, np.float16).reshape(count, 4, 4, -1)
    return np.hstack([x[:, pool, SITE] for pool in WHERE]).astype(np.float64)


def odds(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p/(1 - p))


def parts(rows, by, folds):
    """Folds that keep every answer to one key query together, or with by='database' every answer on one database."""
    groups = getattr(rows, by)
    return list(GroupKFold(min(folds, len(set(groups)))).split(groups, groups=groups))


def past(old, databases):
    """The share of wrong answers among `old` on each of `databases`, as log-odds. A database without old answers gets the share over all."""
    names, at = np.unique(old.database, return_inverse=True)
    bad, all_ = dict(zip(names, np.bincount(at, old.wrong))), dict(zip(names, np.bincount(at)))
    start = old.wrong.mean()
    return odds(np.array([(bad.get(d, 0) + OLD*start)/(all_.get(d, 0) + OLD) for d in databases]))


class Inside:
    """States as at most 64 directions."""

    def __init__(self, rows):
        self.turn, self.scale = PCA(min(DIRECTIONS, len(rows) - 1), svd_solver='randomized', random_state=0).fit(rows.states), StandardScaler()
        self.scale.fit(self.turn.transform(rows.states))

    def __call__(self, rows):
        return self.scale.transform(self.turn.transform(rows.states))

    strengths = STRENGTHS


class Words:
    """Words and pairs of words of the question and the query."""

    def __init__(self, rows):
        self.count = TfidfVectorizer(token_pattern=r'\w+|[^\w\s]', ngram_range=(1, 2), min_df=2, sublinear_tf=True).fit(rows.words)

    def __call__(self, rows):
        return self.count.transform(rows.words)

    strengths = tuple(100*c for c in STRENGTHS)  # these columns are small, so the same grid stands for weaker fits


def probe(see, old, new, by):
    """What `see` finds, as one number: for the rows `old` from probes that saw neither the answer nor its key query, for `new` from one on all of `old`."""
    held = {c: np.empty(len(old)) for c in see.strengths}
    for a, b in parts(old, by, 5):
        look, y = see(old.at(a)), old.wrong[a]
        x, out = look(old.at(a)), look(old.at(b))
        for c, p in held.items():
            p[b] = LogisticRegression(C=c, max_iter=5000).fit(x, y).predict_proba(out)[:, 1]
    c = min(held, key=lambda c: loss(held[c], old.wrong))
    look = see(old)
    return odds(held[c]), odds(LogisticRegression(C=c, max_iter=5000).fit(look(old), old.wrong).predict_proba(look(new))[:, 1])


def score(old, new, by='query'):
    """Every score for the answers `new`, from the marked answers `old`. With by='database' the fits are for databases without earlier answers, so
    nothing has a past."""
    known, history = by == 'query', np.zeros(len(old))
    for a, b in parts(old, by, 10) if known else ():
        history[b] = past(old.at(a), old.database[b])
    later = past(old, new.database) if known else np.zeros(len(new))
    live = np.flatnonzero(~old.dead)
    old, history = old.at(live), history[live]
    columns = dict(ordinary=(old.ordinary, new.ordinary), scores=(old.ordinary[:, :2], new.ordinary[:, :2]), past=(history, later), inner=(old.inner, new.inner),
                   words=probe(Words, old, new, by), states=probe(Inside, old, new, by))
    out = {name: fit(np.column_stack([columns[k][0] for k in use]), old.wrong, getattr(old, by)).predict_proba(np.column_stack([columns[k][1] for k in use]))[:, 1] for name, use in FITS.items()}
    out |= {'wrong so far on its database': later} if known else {}
    out |= {k: sign*new.ordinary[:, at] for k, (at, sign) in SIMPLE.items()}
    return {k: v + 1e6*new.dead for k, v in out.items()}


def cross(rows, by='query', folds=10):
    """The same scores for every answer in `rows`, each from fits that saw no answer to its key query, or none on its database."""
    out = {}
    for a, b in parts(rows, by, folds):
        for k, v in score(rows.at(a), rows.at(b), by).items():
            out.setdefault(k, np.empty(len(rows)))[b] = v
    return out
