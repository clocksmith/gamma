"""Conditional mass of responses obtained by replacing the arguments of a fitting example."""

from functools import lru_cache
import math
import numpy as np
from call_language import END, EQ, BAR
from lookup import align


@lru_cache(2048)
def distance(a, b):
    if len(a) > len(b):
        return distance(b, a)
    v = list(range(len(a) + 1))
    for i, u in enumerate(b):
        z = [i + 1]
        for j, w in enumerate(a):
            z.append(min(v[j + 1] + 1, z[-1] + 1, v[j] + int(u != w)))
        v = z
    return v[-1]


def gap(a, b):
    # Channel one deletes all word identity, with the same gap lengths.
    return math.exp(-1.25 * distance(a, b)), math.exp(-1.25 * max(len(a), len(b)))


def width(a, b):
    neutral = math.exp(-0.35 * abs(len(a) - len(b)))
    return neutral * (math.exp(2.0) if a == b else 1.0), neutral


def split(example, tokens):
    old = tuple(example["text"].split())
    names = align(example["text"], example["args"])
    start = 0
    spans = []
    for i, j, k in names:
        spans.append((old[start:i], old[i:j], tokens(k) + (EQ,)))
        start = j
    return tokens(example["action"]) + (BAR,), spans, old[start:]


def edge(a, b):
    m = len(b) + 1
    out = np.zeros((2, m, m))
    for i in range(m):
        for j in range(i, m):
            out[:, i, j] = gap(a, b[i:j])
    return out


class Pattern:
    def __init__(self, words, terms, example, tokens):
        n = len(words)
        title, spans, trailing = split(example, tokens)
        self.lead = [title + spans[0][2]] + [s[-1] for s in spans[1:]]
        self.steps = []
        self.terms = terms
        back = np.array([gap(trailing, words[i:]) for i in range(n + 1)]).T
        for k in reversed(range(len(spans))):
            before, phrase, _ = spans[k]
            gap_matrix = edge(before, words)
            pointer = np.zeros((2, n + 1, n + 1))
            for i, j, _ in terms:
                pointer[:, i, j] = width(phrase, words[i:j])
            self.steps.append((gap_matrix, pointer, back))
            back = np.einsum("bik,bkj,bj->bi", gap_matrix, pointer, back)
        self.steps.reverse()
        self.mass = back[:, 0]
        assert self.mass[1] > 0.0
        self.scale = 1.0 / self.mass[1]

    def add(self, counts, prefix):
        # Keep every occurrence of the same text. Only merge after the last
        # consumed token of a value fixes its spelling.
        x = np.zeros_like(self.steps[0][2])
        x[:, 0] = self.scale
        weight = self.mass * self.scale
        for h, (lead, (g, v, z)) in enumerate(zip(self.lead, self.steps, strict=True)):
            if prefix[: len(lead)] != lead[: len(prefix)]:
                return
            if len(prefix) < len(lead):
                counts[lead[len(prefix)]] += weight
                return
            prefix = prefix[len(lead) :]
            last = h == len(self.steps) - 1
            marker = END if last else BAR
            before = np.einsum("bi,bij->bj", x, g)
            q = np.zeros_like(x)
            done = None
            for i, j, text in self.terms:
                if prefix[: len(text)] != text[: len(prefix)]:
                    continue
                scale = before[:, i] * v[:, i, j]
                if len(prefix) <= len(text):
                    choice = text[len(prefix)] if len(prefix) < len(text) else marker
                    counts[choice] += scale * z[:, j]
                elif prefix[len(text)] == marker and not last:
                    q[:, j] += scale
                    done = len(text) + 1
            if done is None:
                return
            x = q
            weight = (q * z).sum(1)
            prefix = prefix[done:]


class Forest:
    def __init__(self, examples, words, terms, tokens):
        m = len(words)
        assert len(terms) == m * (m + 1) // 2
        self.patterns = [
            Pattern(tuple(words), terms, s, tokens)
            for s in examples
            if len(s["args"]) <= m
        ]

    def probabilities(self, prefix, options):
        from collections import defaultdict

        counts = defaultdict(lambda: np.zeros(2))
        for p in self.patterns:
            p.add(counts, tuple(prefix))
        b = np.array([counts[k] for k in options])
        denom = b.sum(0)
        if max(denom) == 0.0:
            return np.full_like(b, 1.0 / len(b))
        assert min(denom) > 0.0
        return b / denom

    def shifts(self, prefix, options):
        prob = self.probabilities(prefix, options)
        weighted = np.log(0.95 * prob + 0.05 / len(options))
        return np.column_stack([weighted, weighted[:, 0] - weighted[:, 1]])
