"""Sum the weight of all suffixes before the decoder has committed to a field.

Each path is one operation and one to four disjoint source ranges, each
range marked by a role. Repeated words can have several distinct paths.
"""

import numpy as np
from call_language import BAR, END, EQ


def next_id(tokens, k, terminal):
    return tokens[k] if k < len(tokens) else terminal


class Potential:
    def __init__(self, actions, labels, terms, action_scores, edges, counts):
        self.actions = list(actions)
        self.labels = list(labels)
        self.terms = list(terms)
        self.title = None
        self.name = None
        self.level = 0
        self.part = ()
        # start/end are inclusive/exclusive. One term per word range.
        n = max(j for i, j, x in terms)
        self.n = n
        self.i = np.array([i for i, j, x in terms])
        self.j = np.array([j for i, j, x in terms])
        self.moves = np.exp(np.array(edges, dtype=np.float64))
        self.stop = np.exp(np.array([0.0, *counts], dtype=np.float64))
        self.stop[0] = 0.0
        assert len(terms) == n * (n + 1) // 2 and self.moves.shape == (
            len(actions),
            len(terms),
            len(labels),
        )
        assert np.isfinite(self.moves).all() and self.moves.min() > 0.0
        # after[a,k,p] sums all continuations that start after k fields,
        # with the next possible start at p. Exclude stopping from more.
        after = np.zeros((len(actions), 5, n + 1))
        more = np.zeros_like(after)
        after[:, 4, :] = self.stop[4]
        value = self.moves.sum(2)
        for k in range(3, -1, -1):
            inc = value * after[:, k + 1, self.j]
            for a in range(len(actions)):
                starts = np.bincount(self.i, weights=inc[a], minlength=n + 1)
                more[a, k, :] = starts[::-1].cumsum()[::-1]
            after[:, k, :] = more[:, k, :] + self.stop[k]
        self.after = after
        self.more = more
        self.act = np.exp(np.asarray(action_scores, dtype=np.float64)) * after[:, 0, 0]
        self.head = np.zeros(n + 1)
        self.head[0] = 1.0
        self.phase = 0
        assert np.isfinite(self.act).all() and self.act.min() > 0.0

    def left(self):
        return self.head.cumsum()[self.i]

    def options(self):
        size = len(self.part)
        out = {}

        def add(token, amount):
            if amount > 0.0:
                out[token] = out.get(token, 0.0) + float(amount)

        if self.phase == 0:
            for name, weight in zip(self.actions, self.act, strict=True):
                if name[:size] == self.part:
                    add(next_id(name, size, BAR), weight)
        elif self.phase == 1:
            a = self.title
            tail = self.after[a, self.level + 1, self.j]
            by_label = (self.left() * tail) @ self.moves[a]
            for name, weight in zip(self.labels, by_label, strict=True):
                if name[:size] == self.part:
                    add(next_id(name, size, EQ), weight)
        else:
            assert self.phase == 2
            a = self.title
            k = self.level + 1
            advance = self.left() * self.moves[a, :, self.name]
            for (_, j, phrase), prob in zip(self.terms, advance, strict=True):
                if prob <= 0 or phrase[:size] != self.part:
                    continue
                if len(phrase) == size:
                    add(END, prob * self.stop[k])
                    add(BAR, prob * self.more[a, k, j])
                else:
                    add(phrase[size], prob * self.after[a, k, j])
        assert out
        return out

    def consume(self, x):
        if x == BAR and self.phase == 0:
            self.title = self.actions.index(self.part)
            self.phase = 1
        elif x == EQ:
            assert self.phase == 1
            self.name = self.labels.index(self.part)
            self.phase = 2
        elif x in (BAR, END):
            assert self.phase == 2
            left = self.left() * self.moves[self.title, :, self.name]
            self.head.fill(0.0)
            for (_, j, phrase), p in zip(self.terms, left, strict=True):
                if phrase == self.part:
                    self.head[j] += p
            assert self.head.sum() > 0.0
            self.head /= self.head.sum()
            self.level += 1
            self.phase = -1 if x == END else 1
        else:
            self.part += (x,)
            return
        self.part = ()

    def shift(self, choices):
        # Lookahead is over all complete paths independent of the remaining
        # token budget. Intersect with the actual grammar when applying it.
        out = self.options()
        v = np.log(np.array([out[i] for i in choices]))
        return np.maximum(v - v.max(), -12.0)


def testpaths(n, seed):
    from collections import defaultdict

    rng = np.random.default_rng(seed)
    tokens = [(10, 11), (10,), (10, 11), (12,), (13,)][:n]
    terms = [(i, j, sum(tokens[i:j], ())) for i in range(n) for j in range(i + 1, n + 1)]
    titles = [(1,), (1, 2)]
    labels = [(3,), (3, 4), (5,)]
    act = rng.normal(size=len(titles))
    e = rng.normal(size=(2, len(terms), len(labels)))
    count = rng.normal(size=4)
    args = (titles, labels, terms, act, e, count)
    brute = defaultdict(lambda: defaultdict(float))
    number = 0

    def enumerate_paths(a, p, start, k, mass):
        nonlocal number
        for q, (i, j, toks) in enumerate(terms):
            if i < start:
                continue
            for r, name in enumerate(labels):
                v = mass + e[a, q, r]
                path = p + name + (EQ,) + toks
                total = np.exp(v + count[k])
                row = path + (END,)
                for u, y in enumerate(row):
                    brute[row[:u]][y] += total
                number += 1
                if k < 3:
                    enumerate_paths(a, path + (BAR,), j, k + 1, v)

    for a, title in enumerate(titles):
        enumerate_paths(a, title + (BAR,), 0, 0, act[a])
    worst = 0.0
    state = Potential(*args)
    for p, q in brute.items():
        state = Potential(*args)
        for x in p:
            state.consume(x)
        m = state.options()
        assert m.keys() == q.keys()
        norm = lambda d: np.array([d[k] for k in q]) / sum(d.values())
        worst = max(worst, float(abs(norm(m) - norm(q)).max()))
    assert worst < 1.0e-11
    return number, len(brute), worst


if __name__ == "__main__":
    print([testpaths(j, 811 + j) for j in range(1, 5)])
