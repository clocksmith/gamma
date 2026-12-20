import re
from fractions import Fraction

_HOURS = (0, 12, 13, 16, 17, 18, 23)
_GRAMS = (1000, 1500, 2000, 2500, 3000)


def solve(text):
    m = re.search(r"(\d+) g roast goes in the oven at (\d{1,2}):(\d{2})", text)
    grams, hh, mm = int(m.group(1)), int(m.group(2)), int(m.group(3))
    end = hh * 60 + mm + Fraction(grams * 20, 500) + 15
    return str(int(end // 60) % 24)


def _end_minute(rng):
    r = rng.random()
    if r < 0.15:
        return 0
    if r < 0.30:
        return 5
    if r < 0.40:
        return 10
    if r < 0.50:
        return 55
    if r < 0.60:
        return rng.choice((56, 57, 58, 59, 59, 59))
    if r < 0.90:
        return rng.randrange(15, 55, 5)
    return rng.randint(1, 54)


def make(rng):
    hour = rng.choice(_HOURS)
    while True:
        grams = rng.choice(_GRAMS)
        minute = _end_minute(rng)
        length = grams // 500 * 20 + 15
        start = (hour * 60 + minute - length) % 1440
        if hour == 0 and start < 20 * 60:
            continue
        return "A %d g roast goes in the oven at %02d:%02d." % (
            grams,
            start // 60,
            start % 60,
        )
