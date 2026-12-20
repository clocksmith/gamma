import re

_TEXT = r"Age (\d+), pain (\d+), (short of breath|breathing normal)\."

_LEVELS = ("none", "low", "mid", "high")


def solve(text):
    """Triage level from pain, raised one step at 70 or over; short of breath is top."""
    m = re.search(_TEXT, text)
    age, pain, breath = int(m.group(1)), int(m.group(2)), m.group(3)
    if breath == "short of breath":
        return "top"
    if pain == 0:
        step = 0
    elif pain <= 3:
        step = 1
    elif pain <= 6:
        step = 2
    else:
        step = 3
    if age >= 70:
        step = min(step + 1, 3)
    return _LEVELS[step]


def _under(rng):
    r = rng.random()
    if r < 0.3:
        return 69
    if r < 0.42:
        return rng.randint(64, 68)
    return rng.randint(18, 63)


def _over(rng):
    r = rng.random()
    if r < 0.3:
        return 70
    if r < 0.42:
        return rng.randint(71, 75)
    return rng.randint(76, 95)


def make(rng):
    """One new item: age, pain score and breathing."""
    target = rng.choice(("none", "low", "mid", "high", "top"))
    breath = "breathing normal"
    r = rng.random()
    if target == "none":
        age, pain = _under(rng), 0
    elif target == "low":
        if r < 0.5:
            age, pain = _under(rng), rng.randint(1, 3)
        else:
            age, pain = _over(rng), 0
    elif target == "mid":
        if r < 0.5:
            age, pain = _under(rng), rng.randint(4, 6)
        else:
            age, pain = _over(rng), rng.randint(1, 3)
    elif target == "high":
        if r < 0.4:
            age, pain = _under(rng), rng.randint(7, 10)
        elif r < 0.75:
            age, pain = _over(rng), rng.randint(4, 6)
        else:
            age, pain = _over(rng), rng.randint(7, 10)
    else:
        breath = "short of breath"
        age = _under(rng) if r < 0.5 else _over(rng)
        pain = rng.randint(0, 10)
    return "Age %d, pain %d, %s." % (age, pain, breath)
