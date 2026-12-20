import re

_NAMES = ("Red", "Green", "Gold", "Black", "White")
_KINDS = (
    "first2",
    "first2",
    "first3",
    "second2",
    "second2",
    "second3",
    "plain",
    "plain",
)


def _order(crates):
    """Indexes of the crates that load, in loading order."""
    ready = [i for i, c in enumerate(crates) if not c[2]]
    return sorted(ready, key=lambda i: (crates[i][0], -crates[i][1]))


def solve(text):
    names = []
    crates = []
    for part in text.split(","):
        m = re.fullmatch(r"\s*([A-Za-z]+) d(\d+) (\d+)kg( hold)?\s*\.?", part)
        names.append(m.group(1))
        crates.append((int(m.group(2)), int(m.group(3)), bool(m.group(4))))
    return names[_order(crates)[1]]


def _weight(rng):
    r = rng.random()
    if r < 0.35:
        return rng.randrange(15, 100, 5)
    if r < 0.85:
        return rng.randrange(100, 520, 10)
    return rng.randrange(500, 950, 100)


def _above(rng, weight):
    if weight < 130:
        return weight + rng.randint(2, 10)
    return weight + rng.choice((5, 10, 20, 30, 40, 50, 80, 120))


def _draw(rng):
    holds = rng.choice((0, 1, 1, 1, 1, 2, 2))
    free = 5 - holds
    kind = rng.choice(_KINDS)
    first_day = rng.randint(1, 10)
    base = _weight(rng)
    if kind == "first2":
        day = first_day
        group = [base, _above(rng, base)]
        crates = [(day, w, False) for w in group]
    elif kind == "first3":
        day = first_day
        group = [base, _above(rng, base)]
        group.append(_above(rng, group[-1]))
        crates = [(day, w, False) for w in group]
    elif kind == "second2":
        day = first_day + rng.randint(1, 2)
        group = [base, _above(rng, base)]
        crates = [(first_day, _weight(rng), False)]
        crates += [(day, w, False) for w in group]
    elif kind == "second3":
        if free < 4:
            return None
        day = first_day + rng.randint(1, 2)
        group = [base, _above(rng, base)]
        group.append(_above(rng, group[-1]))
        crates = [(first_day, _weight(rng), False)]
        crates += [(day, w, False) for w in group]
    else:
        day = first_day + rng.randint(1, 3)
        group = [base]
        crates = [(first_day, _weight(rng), False), (day, base, False)]
    while len(crates) < free:
        crates.append((day + rng.randint(1, 4), _weight(rng), False))
    for _ in range(holds):
        r = rng.random()
        if r < 0.40:
            held_day = rng.randint(max(1, first_day - 3), first_day)
        elif r < 0.75:
            held_day = day
        else:
            held_day = day + rng.randint(1, 3)
        if held_day in (first_day, day) and rng.random() < 0.7:
            held_weight = _above(rng, max(group))
        else:
            held_weight = _weight(rng)
        crates.append((held_day, held_weight, True))
    return crates


def make(rng):
    target = rng.randrange(5)
    while True:
        crates = _draw(rng)
        if crates is None or len(crates) != 5:
            continue
        if any(d < 1 or d > 14 or w < 15 or w > 900 for d, w, _h in crates):
            continue
        if len(set(w for _d, w, _h in crates)) != 5:
            continue
        rng.shuffle(crates)
        order = _order(crates)
        if len(order) < 2:
            continue
        second = order[1]
        crates[second], crates[target] = crates[target], crates[second]
        parts = []
        for name, (day, weight, hold) in zip(_NAMES, crates):
            part = "%s d%d %dkg" % (name, day, weight)
            if hold:
                part += " hold"
            parts.append(part)
        return ", ".join(parts)
