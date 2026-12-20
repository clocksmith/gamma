import re

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
CUTOFF = 15 * 60


def _ready(day, minutes, n):
    d = DAYS.index(day)
    if d >= 5:
        d = 0
    elif minutes > CUTOFF:
        d = (d + 1) % 5
    return DAYS[(d + n) % 5]


def solve(text):
    m = re.search(
        r"Dropped off (\w{3}) at (\d\d):(\d\d); the repair needs (\d+) working days?",
        text)
    minutes = int(m.group(2)) * 60 + int(m.group(3))
    return _ready(m.group(1), minutes, int(m.group(4)))


def _minutes(rng, weekend):
    if weekend:
        # Kept at or before the cut-off so only the weekend clause applies.
        t = rng.randrange(7 * 60, CUTOFF)
        return t - t % 5 if rng.random() < 0.55 else t
    r = rng.random()
    if r < 0.06:
        return CUTOFF
    if r < 0.11:
        return CUTOFF - 1
    if r < 0.16:
        return CUTOFF + 1
    if r < 0.21:
        return rng.randrange(CUTOFF - 15, CUTOFF - 1)
    if r < 0.26:
        return rng.randrange(CUTOFF + 2, CUTOFF + 16)
    if r < 0.62:
        t = rng.randrange(7 * 60, CUTOFF - 1)
        return t - t % 5 if rng.random() < 0.55 else t
    t = rng.randrange(CUTOFF + 2, 19 * 60)
    if rng.random() < 0.55:
        t -= t % 5
        if t <= CUTOFF:
            t += 5
    return t


def make(rng):
    weekend = rng.random() < 0.18
    day = rng.choice(DAYS[5:]) if weekend else rng.choice(DAYS[:5])
    minutes = _minutes(rng, weekend)
    n = rng.randint(1, 7)
    unit = "day" if n == 1 else "days"
    return "Dropped off %s at %02d:%02d; the repair needs %d working %s" % (
        day, minutes // 60, minutes % 60, n, unit)
