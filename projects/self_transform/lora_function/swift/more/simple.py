"""Two one-number ways to shorten a thought, read off a thought stock already wrote.

`cap`: close the thought after C tokens. `push`: add B to the score of the token that ends the thought.
Up to the point where either one stops, the thought is stock's own, token for token. So one stock thought gives the
length under every C and every B, and only the forced answer has to be read again.
"""
from hashlib import sha256

import numpy as np
import torch


def margins(model, start, special, thought):
    """How far the end token trails the best other token at each choice after the thought opens. Stock ends where it is below 0."""
    head = model.head if hasattr(model, 'head') else None
    if head is None:
        head = model.head = model.d['lm_head.weight'].float()
    end = special[1]
    h = model.read(start + [special[0]] + thought)[len(start):]
    scores = h @ head.T
    own = scores[:, end].clone()
    scores[:, end] = -torch.inf
    return (scores.max(1).values - own).tolist()


def pushed(gaps, bias):
    """Thought tokens kept when the end token gets `bias`, from rounded margins. Kept for tune.py, which only set lengths.

    It can be wrong by one choice where a margin lies within rounding of `bias`; the run uses `kept`.
    """
    return next((n for n, gap in enumerate(gaps) if gap < bias), len(gaps))


def scored(scores, end):
    """What a live push needs at each choice: the end token's score, the best other score and its token, as stored in float32."""
    own, rest = scores[:, end].clone(), scores.clone()
    rest[:, end] = -torch.inf
    token = rest.argmax(1)  # argmax returns the first of equal maxima
    return list(zip(own.tolist(), rest.gather(1, token[:, None])[:, 0].tolist(), token.tolist()))


def stops(record, bias, end):
    """Whether a live push picks the end token at this choice: the push is added in float32, and a tie goes to the lower token."""
    own, other, token = record
    total, other = np.float32(own) + np.float32(bias), np.float32(other)
    return bool(total > other or (total == other and end < token))


def kept(records, bias, end):
    """Thought tokens kept under a push, exactly as a live run with the same scores. `records` has one more entry if stock closed it."""
    return next((n for n, r in enumerate(records) if stops(r, bias, end)), len(records))


class Watched:
    """Records how far the end token trails at every choice of a live run. Choices do not change."""

    def __init__(self, model, end):
        self.model, self.end, self.calls = model, end, []

    def __enter__(self):
        model, end, calls = self.model, self.end, self.calls
        model.head = model.d['lm_head.weight'].float()

        def top(h):
            scores = h @ model.head.T
            calls.append(scored(scores, end))
            return scores.argmax(1).tolist()
        model.top = top
        return self

    def __exit__(self, *_):
        del self.model.top

    def gaps(self, choices, steps):
        """Sorts the calls by request. think.serve reads each opening, then at every step the open thoughts, then any that finish.

        Each entry is a record for `stops`. The openings are kept apart in `self.openings`, one record a request.
        """
        calls, out = iter(self.calls), [[] for _ in choices]
        self.openings = [next(calls)[0] for _ in choices]
        for step in range(max(steps)):
            still = [j for j, n in enumerate(choices) if step < n]
            if still:
                row = next(calls)
                if len(row) != len(still):
                    raise ValueError('calls do not line up')
                for j, gap in zip(still, row):
                    out[j].append(gap)
            for n in steps:
                if step == n - 1:
                    next(calls)
        if next(calls, None) is not None:
            raise ValueError('calls left over')
        return out


def branches(kind, limit, model, rows, special, thoughts, cuts):
    """Option scores for every thought cut at each of its `cuts`. One read of the longest stretch serves all the shorter ones.

    Attention keeps every position, so a cache can go back to an earlier length. The convolutions keep only their last three
    inputs, so those are saved at each cut. Longest first: what a cut writes lies past every shorter one.
    """
    end, reply, text = special[1:]

    class Forked(kind):
        def conv(self, x, w, dynamic=None):
            if self.select is not None:
                for n in self.marks:
                    kept = x.new_zeros((3, x.shape[-1]))
                    kept[:min(3, n)] = x[max(0, n - 3):n].flip(0)
                    self.saved[self.select, n, self.c] = kept
            return super().conv(x, w, dynamic)

    cache = Forked(len(rows), limit)
    cache.saved, places = {}, []
    for j, (row, thought, lengths) in enumerate(zip(rows, thoughts, cuts, strict=True)):
        start = len(row['start']) + 1
        places.append(sorted((start + n for n in set(lengths)), reverse=True))
        cache.marks = places[j]
        cache.prefill(j, places[j][0])
        model.read((row['start'] + [special[0]] + thought)[:places[j][0]], cache)
    head, out = model.d['lm_head.weight'], [{} for _ in rows]
    for turn in range(max(map(len, places))):
        lanes = {j: p[turn] for j, p in enumerate(places) if turn < len(p)}
        for j, n in lanes.items():
            cache.length[j] = n
            for c in cache.history:
                cache.history[c][j] = cache.saved[j, n, c]
        queues = {j: [end, reply, text] + rows[j]['answer'] for j in lanes}
        while queues:
            active = sorted(queues)
            cache.step(active)
            h = model.read([queues[j].pop(0) for j in active], cache)
            for k, j in enumerate(active):
                if not queues[j]:
                    del queues[j]
                    scores = (30 * torch.tanh((head[rows[j]['first']].float() @ h[k]) / 30)).tolist()
                    out[j][lanes[j] - len(rows[j]['start']) - 1] = scores
    return out


def steps(thought, row):
    """Tokens fed one at a time: the opening mark, the thought, three closing marks and the answer stem."""
    return thought + 4 + len(row['answer'])


def digest(thought):
    return sha256(str(thought).encode()).hexdigest()


class Pushed:
    """Stock decoding with `bias` really added, to check `pushed` against a live run."""

    def __init__(self, model, end, bias):
        self.model, self.end, self.bias = model, end, bias

    def __enter__(self):
        model, end, bias = self.model, self.end, self.bias

        def top(h):
            scores = h @ model.head.T
            scores[:, end] += bias
            return scores.argmax(1).tolist()
        model.head = model.d['lm_head.weight'].float()
        model.top = top

    def __exit__(self, *_):
        del self.model.top

