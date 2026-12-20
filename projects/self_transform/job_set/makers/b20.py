import re

_PAT = r"^\s*Tank starts at (\d+) litres?; changes in order: (.*?)\s*\.?\s*$"

_OPTIONS = ("0", "15", "20", "35", "40", "45", "50")

_SIZES = (5, 5, 10, 10, 10, 15, 15, 15, 20, 20, 20, 25, 25, 30, 30, 35, 40, 45, 50, 60)

_ODD_STARTS = (3, 8, 12, 17, 22, 28, 33, 38, 42, 47, 48)


def _run(level, changes):
    """Apply the changes in order; return the final level and how often a limit bit."""
    limited = 0
    for change in changes:
        raw = level + change
        level = max(0, min(50, raw))      # overflow is lost; never below 0
        if level != raw:
            limited += 1
    return level, limited


def solve(text):
    m = re.match(_PAT, text)
    changes = [int(c) for c in re.findall(r"[+-]\s*\d+", m.group(2).replace(" ", ""))]
    return str(_run(int(m.group(1)), changes)[0])


def make(rng):
    target = int(rng.choice(_OPTIONS))
    want_limit = rng.random() < 0.85      # most items overflow or run dry on the way
    while True:
        if rng.random() < 0.1:
            start = rng.choice(_ODD_STARTS)
        else:
            start = 5 * rng.randint(0, 10)
        changes = []
        for _ in range(3):
            size = rng.choice(_SIZES)
            changes.append(size if rng.random() < 0.58 else -size)
        final, limited = _run(start, changes)
        if final == target and (limited > 0) == want_limit:
            break
    return "Tank starts at %d litres; changes in order: %s" % (
        start, ", ".join("%+d" % c for c in changes)
    )
