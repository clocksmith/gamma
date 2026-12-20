import re

_NAMES = ("Ann", "Ben", "Cal", "Dan", "Eli")

_PAT = r"^\s*Day (\d+)\. Away: (.*?)\s*\.?\s*$"


def _who(day, away):
    """The person due on that day, or the next in the cycle who is not away."""
    due = (day - 1) % 5                   # Ann is due on day 1
    for step in range(5):
        name = _NAMES[(due + step) % 5]
        if name not in away:
            return name
    return None                           # everyone away: the rule gives nobody


def solve(text):
    m = re.match(_PAT, text)
    away = set(re.findall(r"Ann|Ben|Cal|Dan|Eli", m.group(2)))
    return _who(int(m.group(1)), away)


def make(rng):
    day = rng.randint(1, 50)
    due = (day - 1) % 5
    r = rng.random()
    if r < 0.15:
        away = []
    elif r < 0.70:
        if rng.random() < 0.6:
            away = [due]                              # the person due is away
        else:
            away = [(due + rng.randint(1, 4)) % 5]    # someone else is away
    else:
        s = rng.random()
        if s < 0.4:
            away = [due, (due + 1) % 5]               # skip two in a row
        elif s < 0.7:
            away = [due, (due + rng.randint(2, 4)) % 5]
        elif s < 0.85:
            away = [(due + 1) % 5, (due + rng.randint(2, 4)) % 5]
        else:
            away = rng.sample([(due + 2) % 5, (due + 3) % 5, (due + 4) % 5], 2)
        rng.shuffle(away)
    listed = ", ".join(_NAMES[i] for i in away) if away else "nobody"
    return "Day %d. Away: %s." % (day, listed)
