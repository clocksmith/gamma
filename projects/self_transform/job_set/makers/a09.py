import re

_TEXT = r"Event on (Mon|Tue|Wed|Thu|Fri|Sat|Sun) with (\d+) guests\."

_WORK = ("Mon", "Tue", "Wed", "Thu", "Fri")
_WEEK = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def solve(text):
    """Filing day: 2 working days before the event, or 4 if over 500 guests."""
    m = re.search(_TEXT, text)
    day, guests = m.group(1), int(m.group(2))
    if day in ("Sat", "Sun"):
        day = "Fri"
    n = 4 if guests > 500 else 2
    return _WORK[(_WORK.index(day) - n) % 5]


def _guests(rng, big):
    r = rng.random()
    if big:
        if r < 0.28:
            return 501
        if r < 0.4:
            return rng.randint(502, 509)
        if r < 0.8:
            return rng.randrange(510, 1000, 10)
        return rng.randrange(1000, 1550, 50)
    if r < 0.28:
        return 500
    if r < 0.4:
        return rng.randint(491, 499)
    return rng.randrange(40, 500, 10)


def make(rng):
    """One new item: event day and guest count."""
    target = rng.choice(_WORK)
    combos = []
    for day in _WEEK:
        held = "Fri" if day in ("Sat", "Sun") else day
        for n in (2, 4):
            if _WORK[(_WORK.index(held) - n) % 5] == target:
                combos.append((day, n))
    day, n = rng.choice(combos)
    return "Event on %s with %d guests." % (day, _guests(rng, n == 4))
