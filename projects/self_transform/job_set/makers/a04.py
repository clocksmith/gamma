import re

_PAT = (
    r"^\s*Stayed\s+(?:(\d+)\s*h)?\s*(?:(\d+)\s*min)?\s*,\s*(no permit|permit holder)\s*\.?\s*$"
)

_OPTIONS = ("0", "4", "6", "8", "10", "12", "20")


def _fee(minutes, permit):
    """Fee for a stay of the given length in minutes."""
    if minutes <= 15:
        return 0
    hours = (minutes + 59) // 60          # a part hour counts as a full hour
    fee = min(4 * hours, 20)              # 4 per hour, capped at 20
    if permit:
        fee //= 2                         # capped fee is a multiple of 4
    return fee


def solve(text):
    m = re.match(_PAT, text)
    hours = int(m.group(1) or 0)
    minutes = int(m.group(2) or 0)
    permit = m.group(3) == "permit holder"
    return str(_fee(hours * 60 + minutes, permit))


def _part_minutes(rng):
    """Minutes past a whole hour, 1 to 59, leaning on round values and edges."""
    r = rng.random()
    if r < 0.6:
        return 5 * rng.randint(1, 11)
    if r < 0.8:
        return rng.choice((1, 2, 3, 57, 58, 59))
    return rng.randint(1, 59)


def _long_hours(rng):
    """Whole hours of a stay that reaches or passes the cap."""
    r = rng.random()
    if r < 0.3:
        return 4
    if r < 0.55:
        return 5
    return rng.randint(6, 10)


def make(rng):
    target = rng.choice(_OPTIONS)
    hours = 0
    if target == "0":
        permit = rng.random() < 0.5
        r = rng.random()
        if r < 0.4:
            minutes = 15
        elif r < 0.55:
            minutes = 14
        elif r < 0.8:
            minutes = rng.choice((5, 10))
        else:
            minutes = rng.randint(2, 13)
    elif target == "4":
        if rng.random() < 0.55:
            permit = False
            r = rng.random()
            if r < 0.4:
                minutes = 16
            elif r < 0.55:
                minutes = rng.choice((17, 18, 20))
            elif r < 0.85:
                minutes = 5 * rng.randint(5, 11)
            else:
                minutes = rng.randint(21, 59)
        else:
            permit = True
            hours = 1
            minutes = _part_minutes(rng)
    elif target == "6":
        permit = True
        hours = 2
        minutes = _part_minutes(rng)
    elif target == "8":
        permit = rng.random() < 0.5
        hours = 3 if permit else 1
        minutes = _part_minutes(rng)
    elif target == "10":
        permit = True
        hours = _long_hours(rng)
        minutes = _part_minutes(rng)
    elif target == "12":
        permit = False
        hours = 2
        minutes = _part_minutes(rng)
    else:
        permit = False
        hours = _long_hours(rng)
        minutes = _part_minutes(rng)
    who = "permit holder" if permit else "no permit"
    if hours:
        return "Stayed %d h %d min, %s." % (hours, minutes, who)
    return "Stayed %d min, %s." % (minutes, who)
