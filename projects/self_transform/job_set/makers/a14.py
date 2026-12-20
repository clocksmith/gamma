import re

_NAMES = ("Red", "Blue", "Green", "Black", "White", "Gold")
_OPEN = 6 * 60
_CLOSE = 19 * 60


def _parse(text):
    samples = []
    for part in text.split(","):
        m = re.fullmatch(
            r"\s*([A-Za-z]+) (\d+) (\d{1,2}):(\d{2})( hold)?\s*\.?", part
        )
        samples.append(
            (
                m.group(1),
                int(m.group(2)),
                int(m.group(3)) * 60 + int(m.group(4)),
                bool(m.group(5)),
            )
        )
    return samples


def solve(text):
    ready = [s for s in _parse(text) if not s[3]]
    best = min(ready, key=lambda s: (s[1], s[2]))
    return best[0]


def _gap(rng):
    if rng.random() < 0.75:
        return rng.randrange(5, 35, 5)
    return rng.randint(1, 9)


def _draw(rng):
    low = rng.choice((1, 1, 1, 2, 2, 2, 3, 3, 4))
    tied = rng.choice((1, 2, 2, 2, 3))
    holds = rng.choice((0, 0, 1, 1, 1, 1, 2))
    if tied + holds > 4:
        return None
    first = rng.randrange(6 * 60 + 30, 18 * 60 + 5, 5)
    if rng.random() < 0.2:
        first += rng.randint(1, 4)
    samples = [(low, first, False)]
    when = first
    for _ in range(tied - 1):
        when += _gap(rng)
        samples.append((low, when, False))
    for _ in range(4 - tied - holds):
        urgency = min(5, low + rng.choice((1, 1, 2)))
        if rng.random() < 0.7:
            other = rng.randint(6, first // 60) * 60 + rng.choice((0, 0, 30))
            if other >= first:
                return None
        else:
            other = first + rng.randrange(5, 120, 5)
        samples.append((urgency, other, False))
    for _ in range(holds):
        r = rng.random()
        if low > 1 and r < 0.45:
            held = (rng.randint(1, low - 1), first + rng.randrange(-60, 65, 5))
        elif r < 0.80:
            held = (low, first - _gap(rng))
        elif r < 0.90:
            held = (low, first)
        else:
            held = (min(5, low + 1), first - rng.randrange(5, 60, 5))
        samples.append((held[0], held[1], True))
    if any(t < _OPEN or t > _CLOSE for _, t, _h in samples):
        return None
    return samples


def make(rng):
    target = rng.choice(_NAMES)
    while True:
        samples = _draw(rng)
        if samples is None:
            continue
        rng.shuffle(samples)
        ready = [s for s in samples if not s[2]]
        if not ready:
            continue
        key = min((s[0], s[1]) for s in ready)
        if sum(1 for s in ready if (s[0], s[1]) == key) != 1:
            continue
        others = [n for n in _NAMES if n != target]
        rng.shuffle(others)
        parts = []
        for urgency, when, hold in samples:
            if not hold and (urgency, when) == key:
                name = target
            else:
                name = others.pop()
            part = "%s %d %02d:%02d" % (name, urgency, when // 60, when % 60)
            if hold:
                part += " hold"
            parts.append(part)
        return ", ".join(parts)
