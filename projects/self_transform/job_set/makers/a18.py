import itertools
import re

_SHARES = (
    ("gold", 0.155),
    ("silver", 0.245),
    ("bronze", 0.22),
    ("basic", 0.155),
    ("retry", 0.225),
)


def _badge(scores):
    if any(s == 0 for s in scores):
        return "retry"
    kept = sorted(scores)[1:]
    double = sum(kept)  # twice the average of the two kept scores
    if double >= 18:
        return "gold"
    if double >= 14:
        return "silver"
    if double >= 10:
        return "bronze"
    return "basic"


def solve(text):
    body = text.split(":", 1)[1] if ":" in text else text
    return _badge([int(n) for n in re.findall(r"\d+", body)])


def make(rng):
    r = rng.random()
    badge = _SHARES[-1][0]
    for name, share in _SHARES:
        if r < share:
            badge = name
            break
        r -= share
    triples = [
        t for t in itertools.product(range(11), repeat=3) if _badge(t) == badge
    ]
    return "Dive scores: %d, %d, %d." % rng.choice(triples)
