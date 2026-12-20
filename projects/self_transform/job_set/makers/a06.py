import re

_TOTALS = (0, 5, 9, 12, 17, 20)


def _total(wins, draws, forfeits):
    total = 3 * wins + draws - 2 * forfeits
    if wins >= 5:
        total += 2
    return max(total, 0)


def solve(text):
    m = re.search(
        r"(\d+) wins?, (\d+) draws?, (\d+) loss(?:es)?, (\d+) forfeits?", text
    )
    wins, draws, _losses, forfeits = (int(g) for g in m.groups())
    return str(_total(wins, draws, forfeits))


def _patterns(target):
    found = []
    for wins in range(0, 9):
        for draws in range(0, 9 - wins):
            for forfeits in range(0, 3):
                if _total(wins, draws, forfeits) != target:
                    continue
                lo = max(0, 5 - wins - draws)
                hi = 8 - wins - draws
                if lo <= hi:
                    found.append((wins, draws, forfeits, lo, hi))
    return found


def _count(n, one, many):
    return "%d %s" % (n, one if n == 1 else many)


def make(rng):
    target = rng.choice(_TOTALS)
    wins, draws, forfeits, lo, hi = rng.choice(_patterns(target))
    losses = rng.randint(lo, hi)
    return "%s, %s, %s, %s." % (
        _count(wins, "win", "wins"),
        _count(draws, "draw", "draws"),
        _count(losses, "loss", "losses"),
        _count(forfeits, "forfeit", "forfeits"),
    )
