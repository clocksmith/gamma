import re

_ENTRY = r"([A-Za-z]+) (\d+)/(\d+)"

_TEAMS = ("Bears", "Foxes", "Kites", "Moles", "Rams", "Toads")


def solve(text):
    """Most points; then fewer goals conceded; then name first in the alphabet."""
    rows = [(-int(p), int(g), name) for name, p, g in re.findall(_ENTRY, text)]
    return min(rows)[2]


def _lower(rng, top, goals):
    """A team below the leader on points, often with the better goals figure."""
    points = top - min(rng.choice((1, 1, 1, 2, 2, 3, 4, 6)), top - 4)
    if rng.random() < 0.65:
        conceded = rng.randint(0, goals)
    else:
        conceded = rng.randint(0, 16)
    return points, conceded


def make(rng):
    """One new item: four teams as name points/goals conceded."""
    while True:
        target = rng.choice(_TEAMS)
        rest = [t for t in _TEAMS if t != target]
        later = [t for t in rest if t > target]
        mode = rng.choices(("clear", "goals", "alpha"), weights=(25, 40, 35))[0]
        if mode == "alpha" and not later:
            mode = "goals"
        if mode == "alpha":
            first = rng.choice(later)
            others = [first] + rng.sample([t for t in rest if t != first], 2)
        else:
            others = rng.sample(rest, 3)
        top = rng.randint(7, 20)
        goals = rng.randint(1, 13)
        stats = {target: (top, goals)}
        if mode == "goals":
            tied = rng.sample(others, rng.choice((1, 1, 2, 3)))
            for t in tied:
                stats[t] = (top, goals + rng.choice((1, 1, 1, 2, 3, 4)))
        elif mode == "alpha":
            pool = [t for t in others if t > target]
            same = rng.sample(pool, min(len(pool), rng.choice((1, 1, 2))))
            for t in same:
                stats[t] = (top, goals)
            for t in others:
                if t not in stats and rng.random() < 0.4:
                    stats[t] = (top, goals + rng.choice((1, 1, 2, 3)))
        for t in others:
            if t not in stats:
                stats[t] = _lower(rng, top, goals)
        order = [target] + others
        rng.shuffle(order)
        text = ", ".join("%s %d/%d" % (t, stats[t][0], stats[t][1]) for t in order)
        if solve(text) == target:
            return text
