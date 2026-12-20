import re

_PAT = (
    r"^\s*Starts (\d{1,2}):(\d{2}); fires (?:(\d+) h)?\s*(?:(\d+) min)?; "
    r"(warm|cold) kiln\s*\.?\s*$"
)

# name, first clock hour, last clock hour
_PARTS = (
    ("night", 0, 3),
    ("dawn", 4, 7),
    ("day", 8, 15),
    ("dusk", 16, 19),
    ("late", 20, 23),
)


def _part(hour):
    for name, first, last in _PARTS:
        if first <= hour <= last:
            return name
    return None


def solve(text):
    m = re.match(_PAT, text)
    start = int(m.group(1)) * 60 + int(m.group(2))
    firing = int(m.group(3) or 0) * 60 + int(m.group(4) or 0)
    if m.group(5) == "cold":
        firing *= 2                       # a cold kiln takes twice as long
    return _part(((start + firing) // 60) % 24)


def make(rng):
    name, first_hour, last_hour = rng.choice(_PARTS)
    first = first_hour * 60               # first minute of the part
    after = (last_hour + 1) * 60          # first minute of the next part
    cold = rng.random() < 0.5
    r = rng.random()
    if r < 0.2:
        end = first                       # ends exactly as the part begins
    elif r < 0.32:
        end = first + rng.choice((1, 2, 5, 5, 10, 10, 15))
    elif r < 0.55:
        end = after - rng.choice((1, 1, 1, 2, 5, 5, 10, 10, 15))
    else:
        end = rng.randrange(first, after, 5)
    # Time actually spent firing, chosen so the start falls on a 5 minute mark.
    if cold:
        spans = [e for e in range(40, 541, 2) if (end - e) % 5 == 0]
    else:
        spans = [e for e in range(20, 300) if (end - e) % 5 == 0]
    tidy = [e for e in spans if (e // 2 if cold else e) % 15 == 0]
    if tidy and rng.random() < 0.5:
        span = rng.choice(tidy)
    else:
        span = rng.choice(spans)
    stated = span // 2 if cold else span
    start = (end - span) % 1440
    hours, minutes = divmod(stated, 60)
    if hours and minutes:
        firing = "%d h %d min" % (hours, minutes)
    elif hours:
        firing = "%d h" % hours
    else:
        firing = "%d min" % minutes
    return "Starts %02d:%02d; fires %s; %s kiln" % (
        start // 60, start % 60, firing, "cold" if cold else "warm"
    )
