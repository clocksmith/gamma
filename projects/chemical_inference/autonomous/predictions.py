"""Sparse first-round draft supports for saved greedy Qwen traces."""

from collections import Counter, defaultdict
from math import log, sqrt


def _check_sizes(k, size):
    if k < 0 or size < 0:
        raise ValueError("k and size must be nonnegative")


def lookup(case, k):
    """Extend the observed anchor by longest-suffix lookup in the prompt."""
    _check_sizes(k, 0)
    prompt = tuple(case["input"])
    history = (*prompt, case["anchor"])
    following = defaultdict(Counter)
    for end in range(1, len(prompt)):
        for length in range(1, min(end, 16) + 1):
            following[prompt[end - length : end]][prompt[end]] += 1

    draft = []
    for _ in range(k):
        for length in range(min(16, len(history)), 0, -1):
            votes = following.get(history[-length:])
            if votes:
                token = votes.most_common(1)[0][0]
                draft.append(token)
                history = (*history[-15:], token)
                break
        else:
            break
    return draft


def _cosine_overlap(left, right):
    scale = sqrt(len(left) * len(right))
    return len(left & right) / scale if scale else 0


def _neighbors(train, case):
    prompt = tuple(case["input"])
    prompt_ids = set(prompt)
    prefill_ids = set(case["top"][:32])
    anchor = case["anchor"]
    for row in train:
        if tuple(row["input"]) == prompt:
            continue
        prompt_similarity = _cosine_overlap(prompt_ids, set(row["input"]))
        prefill_similarity = _cosine_overlap(prefill_ids, set(row["top"][:32]))
        affinity = 0.1 + prompt_similarity + prefill_similarity + (anchor == row["anchor"])
        yield row, affinity**2


def _background(neighbors, case, prompt_copy):
    background = Counter()
    weight_sum = sum(weight for _, weight in neighbors)
    for row, weight in neighbors:
        output = row["output"]
        if output:
            for token, count in Counter(output).items():
                background[token] += weight * count / (weight_sum * len(output))
    for rank, token in enumerate(case["top"]):
        background[token] += 0.12 / (rank + 4)
    if prompt_copy:
        for rank, token in enumerate(dict.fromkeys(reversed(case["input"]))):
            background[token] += 0.1 / (rank + 4)
    return background


def _scores(neighbors, case, k, prompt_copy):
    background = _background(neighbors, case, prompt_copy)
    copied = lookup(case, k) if prompt_copy else []
    weight_sum = sum(weight for _, weight in neighbors)
    for index in range(k):
        votes = background.copy()
        for row, weight in neighbors:
            output = row["output"]
            for delta, strength in ((0, 1.0), (-1, 0.25), (1, 0.25)):
                offset = index + delta
                if 0 <= offset < len(output):
                    votes[output[offset]] += strength * weight / weight_sum
        if index < len(copied):
            votes[copied[index]] += 0.35
        yield votes


def _rank(votes, size):
    return sorted(votes, key=lambda token: (-votes[token], token))[:size]


def predict(train, case, k, size=64):
    """Rank each post-anchor position from other traces and visible case IDs."""
    _check_sizes(k, size)
    neighbors = list(_neighbors(train, case))
    return [_rank(votes, size) for votes in _scores(neighbors, case, k, prompt_copy=True)]


def predict_shared(train, case, k, size=64):
    """Use one neighbor-weighted symbol set with the same per-position cap."""
    _check_sizes(k, size)
    neighbors = list(_neighbors(train, case))
    votes = _background(neighbors, case, prompt_copy=True)
    for token, count in Counter(lookup(case, k)).items():
        votes[token] += 0.35 * count / k
    support = _rank(votes, size)
    return [support.copy() for _ in range(k)]


def predict_without_copy(train, case, k, size=64):
    """Ablate direct prompt candidates and lookup, retaining conditioning."""
    _check_sizes(k, size)
    neighbors = list(_neighbors(train, case))
    return [_rank(votes, size) for votes in _scores(neighbors, case, k, prompt_copy=False)]


_RANK = 16


def _bucket(token):
    return ((token * 2654435761) & 0xFFFFFFFF) >> 28


def _transition_factors(neighbors):
    counts = [Counter() for _ in range(_RANK)]
    totals = Counter()
    for row, weight in neighbors:
        for prev, token in zip((row["anchor"], *row["output"]), row["output"]):
            counts[_bucket(prev)][token] += weight
            totals[token] += weight
    return counts, totals


def draft_conditional(train, case, k, size=64, *, coupling=0.25):
    """Decode the fixed support lattice with rank-16 hashed transition lift.

    The predecessor's factor is one-hot, so paths ending in the same bucket
    have identical outgoing scores. Zero coupling is the unary top-1 control.
    """
    _check_sizes(k, size)
    neighbors = list(_neighbors(train, case))
    lattice = ((votes, _rank(votes, size)) for votes in _scores(neighbors, case, k, True))
    if not coupling:
        return [support[0] for _, support in lattice if support]
    counts, totals = _transition_factors(neighbors)
    total = totals.total()
    bucket_totals = [row.total() for row in counts]
    states = {_bucket(case["anchor"]): (0.0, ())}
    for votes, support in lattice:
        if not support:
            break
        next_states = {}
        for token in support:
            unary = log(votes[token])
            prior = totals[token] / total if totals[token] else 0.0
            bucket = _bucket(token)
            for prev, (score, path) in states.items():
                # Five unigram pseudo-observations regularize the bucket lift.
                lift = 0.0
                if prior:
                    posterior = (counts[prev][token] + 5 * prior) / (bucket_totals[prev] + 5)
                    lift = log(posterior / prior)
                candidate = (score + unary + coupling * lift, (*path, token))
                incumbent = next_states.get(bucket)
                if incumbent is None or candidate[0] > incumbent[0]:
                    next_states[bucket] = candidate
        states = next_states
    return list(max(states.values(), key=lambda state: state[0])[1])
