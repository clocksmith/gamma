import re

_DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")

_PAT = (
    r"^\s*Sample taken (Mon|Tue|Wed|Thu|Fri|Sat|Sun), N is (\d+), "
    r"(?:no closed day|closed day (Mon|Tue|Wed|Thu|Fri|Sat|Sun))\s*\.?\s*$"
)


def _due(start, n, closed):
    """Count n working days after start; skip Sundays and the next closed day."""
    day = start
    pending = closed
    while n > 0:
        day = (day + 1) % 7
        if day == 6:
            continue
        if pending is not None and day == pending:
            pending = None                # only its next occurrence is skipped
            continue
        n -= 1
    return day


def solve(text):
    m = re.match(_PAT, text)
    start = _DAYS.index(m.group(1))
    n = int(m.group(2))
    closed = _DAYS.index(m.group(3)) if m.group(3) else None
    return _DAYS[_due(start, n, closed)]


def _pool(kind, target):
    """All certain items of one kind that are due on the target day."""
    pool = []
    for start in range(6):
        for n in range(1, 5):
            plain = _due(start, n, None)
            if kind == "none":
                if plain == target:
                    pool.append((start, n, None))
                continue
            for closed in range(6):
                if closed == start:
                    continue              # sample day closed: left open by the rule
                due = _due(start, n, closed)
                if due != target:
                    continue
                if (due != plain) == (kind == "hit"):
                    pool.append((start, n, closed))
    return pool


def make(rng):
    while True:
        target = rng.randrange(6)
        r = rng.random()
        if r < 0.3:
            kind = "none"                 # no closed day stated
        elif r < 0.82:
            kind = "hit"                  # the closed day falls inside the count
        else:
            kind = "miss"                 # the closed day comes after the due day
        pool = _pool(kind, target)
        if pool:
            break
    start, n, closed = rng.choice(pool)
    if closed is None:
        tail = "no closed day"
    else:
        tail = "closed day %s" % _DAYS[closed]
    return "Sample taken %s, N is %d, %s." % (_DAYS[start], n, tail)
