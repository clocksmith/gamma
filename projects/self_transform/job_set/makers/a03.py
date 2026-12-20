import re

PLAIN_LIMIT = 21
RENEWED_LIMIT = 35


def solve(text):
    body = text.split(":", 1)[1]
    count = 0
    for days, mark in re.findall(r"(\d+)(R?)", body):
        limit = RENEWED_LIMIT if mark else PLAIN_LIMIT
        if int(days) > limit:
            count += 1
    return str(count)


def _days(rng, renewed, overdue):
    r = rng.random()
    if renewed:
        if overdue:
            if r < 0.45:
                return 36
            if r < 0.85:
                return rng.randint(37, 45)
            return rng.randint(46, 60)
        if r < 0.35:
            return 35
        if r < 0.75:
            return rng.randint(22, 34)
        if r < 0.85:
            return 21
        return rng.randint(3, 20)
    if overdue:
        if r < 0.40:
            return 22
        if r < 0.70:
            return rng.randint(23, 34)
        if r < 0.85:
            return rng.randint(35, 40)
        return rng.randint(41, 90)
    if r < 0.45:
        return 21
    if r < 0.60:
        return rng.randint(18, 20)
    return rng.randint(2, 17)


def make(rng):
    target = rng.randint(0, 6)
    n_renewed = rng.choice([2, 3, 3, 3, 3, 4])
    marks = [True] * n_renewed + [False] * (6 - n_renewed)
    rng.shuffle(marks)
    overdue = [True] * target + [False] * (6 - target)
    rng.shuffle(overdue)
    parts = []
    for renewed, late in zip(marks, overdue):
        parts.append(str(_days(rng, renewed, late)) + ("R" if renewed else ""))
    return "Days out: " + ", ".join(parts)
