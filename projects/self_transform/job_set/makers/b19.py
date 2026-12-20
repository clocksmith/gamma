import re

ORDER = ["Ada", "Bo", "Cal", "Dot", "Ed", "Flo"]
# How many are away, weighted: 0 x1, 1 x3, 2 x7, 3 x9.
AWAY_COUNTS = [0, 1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 3, 3, 3]


def _duty(last, away, nights):
    i = ORDER.index(last)
    for _ in range(nights):
        i = (i + 1) % len(ORDER)
        while ORDER[i] in away:
            i = (i + 1) % len(ORDER)
    return ORDER[i]


def solve(text):
    m = re.match(r"Last on duty: (\w+)\. Away: (.*)\. Nights ahead: (\d+)", text)
    away = [name for name in re.findall(r"[A-Z][a-z]+", m.group(2)) if name in ORDER]
    return _duty(m.group(1), away, int(m.group(3)))


def make(rng):
    last = rng.choice(ORDER)
    others = [name for name in ORDER if name != last]
    away = rng.sample(others, rng.choice(AWAY_COUNTS))
    nights = rng.randint(1, 9)
    if not away:
        listed = "nobody"
    elif len(away) == 1:
        listed = away[0]
    else:
        listed = ", ".join(away[:-1]) + " and " + away[-1]
    return "Last on duty: %s. Away: %s. Nights ahead: %d" % (last, listed, nights)
