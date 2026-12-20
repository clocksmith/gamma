import re

_DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")

_PAT = (
    r"^\s*Filed on (Mon|Tue|Wed|Thu|Fri|Sat|Sun); needs (\d+) working days?; "
    r"(?:no holiday|holiday on (Mon|Tue|Wed|Thu|Fri|Sat|Sun))\s*\.?\s*$"
)


def _ready(start, n, holiday):
    """Count n working days after the filing day; skip Sundays and the holiday."""
    day = start
    pending = holiday
    while n > 0:
        day = (day + 1) % 7
        if day == 6:
            continue
        if pending is not None and day == pending:
            pending = None                # the named holiday is one day
            continue
        n -= 1
    return day


def solve(text):
    m = re.match(_PAT, text)
    start = _DAYS.index(m.group(1))
    n = int(m.group(2))
    holiday = _DAYS.index(m.group(3)) if m.group(3) else None
    return _DAYS[_ready(start, n, holiday)]


def _pool(kind, target):
    """All certain items of one kind that are ready on the target day."""
    pool = []
    for start in range(6):
        for n in range(1, 6):
            plain = _ready(start, n, None)
            if kind == "none":
                if plain == target:
                    pool.append((start, n, None))
                continue
            for holiday in range(6):
                if holiday == start:
                    continue              # holiday on the filing day: not clear
                ready = _ready(start, n, holiday)
                if ready != target:
                    continue
                if (ready != plain) == (kind == "hit"):
                    pool.append((start, n, holiday))
    return pool


def make(rng):
    while True:
        target = rng.randrange(6)
        r = rng.random()
        if r < 0.3:
            kind = "none"                 # no holiday named
        elif r < 0.82:
            kind = "hit"                  # the holiday falls inside the count
        else:
            kind = "miss"                 # the holiday comes after the ready day
        pool = _pool(kind, target)
        if pool:
            break
    start, n, holiday = rng.choice(pool)
    if holiday is None:
        tail = "no holiday"
    else:
        tail = "holiday on %s" % _DAYS[holiday]
    return "Filed on %s; needs %d working day%s; %s" % (
        _DAYS[start], n, "" if n == 1 else "s", tail
    )
