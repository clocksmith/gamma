import re

_DAY = 24 * 60


def solve(text):
    m = re.search(
        r"[Cc]lock-in (\d{1,2}):(\d{2}), clock-out (\d{1,2}):(\d{2})", text
    )
    start = int(m.group(1)) * 60 + int(m.group(2))
    end = int(m.group(3)) * 60 + int(m.group(4))
    minutes = (end - start) % _DAY
    if minutes > 6 * 60:
        minutes -= 30
    return str(min(minutes // 60, 10))


def _span(rng, lo, hi):
    r = rng.random()
    if r < 0.25:
        return lo
    if r < 0.5:
        return hi
    return rng.randrange(lo, hi + 5, 5)


def _length(rng, hours):
    if hours == 4:
        return _span(rng, 240, 295)
    if hours == 5:
        if rng.random() < 0.5:
            return _span(rng, 300, 355)
        return _span(rng, 365, 385)
    if hours == 6:
        if rng.random() < 0.35:
            return 360
        return _span(rng, 390, 445)
    if hours in (7, 8, 9):
        lo = 450 + (hours - 7) * 60
        return _span(rng, lo, lo + 55)
    if rng.random() < 0.5:
        return _span(rng, 630, 685)
    return _span(rng, 690, 780)


def _minute(rng):
    if rng.random() < 0.6:
        return rng.choice((0, 0, 15, 30, 30, 45))
    return rng.randrange(0, 60, 5)


def make(rng):
    hours = rng.randint(4, 10)
    length = _length(rng, hours)
    overnight = rng.random() < 0.25
    while True:
        if overnight:
            start = rng.randint(16, 23) * 60 + _minute(rng)
            if start + length < _DAY:
                continue
        else:
            start = rng.randint(5, 14) * 60 + _minute(rng)
            if start + length >= _DAY:
                continue
        end = (start + length) % _DAY
        return "Clock-in %02d:%02d, clock-out %02d:%02d" % (
            start // 60,
            start % 60,
            end // 60,
            end % 60,
        )
