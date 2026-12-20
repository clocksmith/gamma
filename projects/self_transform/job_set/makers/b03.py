import re

WINS = [0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 3, 3, 3,
        4, 4, 4, 4, 4, 4, 5, 5, 5, 6]
DRAWS = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2,
         3, 3, 3, 3, 3, 4, 4, 4, 4, 4, 5, 5, 6, 7, 8, 9, 10]
LOSSES = [0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 2, 2,
          3, 3, 3, 3, 3, 3, 3, 4, 4, 5]


def _through(w, d, l):
    return 3 * w + d >= 10 and l < 3


def solve(text):
    count = 0
    for w, d, l in re.findall(r"(\d+)-(\d+)-(\d+)", text):
        if _through(int(w), int(d), int(l)):
            count += 1
    return str(count)


def _kind(w, d, l):
    points = 3 * w + d
    if _through(w, d, l):
        return "edge" if points == 10 or l == 2 else "clear"
    if points == 9 and l < 3:
        return "short"
    if points >= 10 and l == 3:
        return "losses"
    return "far"


def _team(rng, through):
    r = rng.random()
    if through:
        kind = "edge" if r < 0.7 else "clear"
    elif r < 0.36:
        kind = "short"
    elif r < 0.72:
        kind = "losses"
    else:
        kind = "far"
    while True:
        w = rng.choice(WINS)
        d = rng.choice(DRAWS)
        l = rng.choice(LOSSES)
        if not 3 <= w + d + l <= 11:
            continue
        if _kind(w, d, l) == kind:
            return (w, d, l)


def make(rng):
    target = rng.randint(0, 4)
    flags = [True] * target + [False] * (4 - target)
    rng.shuffle(flags)
    teams = []
    for flag in flags:
        while True:
            team = _team(rng, flag)
            if team not in teams:
                teams.append(team)
                break
    return "; ".join("%d-%d-%d" % t for t in teams)
