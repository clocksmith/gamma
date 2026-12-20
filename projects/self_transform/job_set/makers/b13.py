import re

_ENTRY = r"([A-Za-z]+) (\d+)/(\d+)"

_TEAMS = ("Lions", "Bears", "Wolves", "Eagles", "Stars")


def solve(text):
    """Winner among teams with under 3 penalties: most points, fewer penalties, listed first."""
    best = None
    for pos, (name, points, pens) in enumerate(re.findall(_ENTRY, text)):
        if int(pens) >= 3:
            continue
        key = (-int(points), int(pens), pos)
        if best is None or key < best[0]:
            best = (key, name)
    if best is None:
        raise ValueError("every team is out; the rule names no winner")
    return best[1]


def make(rng):
    """One new item: the five teams in some order as name points/penalties."""
    while True:
        order = list(_TEAMS)
        rng.shuffle(order)
        target = rng.choice(_TEAMS)
        pos = order.index(target)
        others = [t for t in order if t != target]
        n_out = rng.choices((0, 1, 2), weights=(10, 55, 35))[0]
        out = rng.sample(others, n_out)
        live = [t for t in others if t not in out]
        after = [t for t in live if order.index(t) > pos]
        mode = rng.choices(("clear", "pens", "listed"), weights=(30, 35, 35))[0]
        if mode == "listed" and not after:
            mode = "pens"
        top = rng.randint(5, 19)
        pens = rng.randint(0, 1) if mode == "pens" else rng.randint(0, 2)
        stats = {target: (top, pens)}
        if mode == "pens":
            for t in rng.sample(live, rng.choice((1, 1, 2))):
                stats[t] = (top, rng.randint(pens + 1, 2))
        elif mode == "listed":
            for t in rng.sample(after, min(len(after), rng.choice((1, 1, 1, 2)))):
                stats[t] = (top, pens)
            spare = [t for t in live if t not in stats]
            if spare and pens < 2 and rng.random() < 0.4:
                stats[rng.choice(spare)] = (top, rng.randint(pens + 1, 2))
        for t in live:
            if t not in stats:
                drop = min(rng.choice((1, 1, 1, 2, 2, 3, 4, 6, 8)), top - 3)
                fewer = rng.randint(0, pens) if rng.random() < 0.6 else rng.randint(0, 2)
                stats[t] = (top - drop, fewer)
        for t in out:
            r = rng.random()
            if r < 0.4:
                points = top + rng.randint(1, 4)
            elif r < 0.7:
                points = top
            else:
                points = top - min(rng.randint(1, 5), top - 3)
            stats[t] = (points, rng.choice((3, 3, 3, 4, 5)))
        text = ", ".join("%s %d/%d" % (t, stats[t][0], stats[t][1]) for t in order)
        if solve(text) == target:
            return text
