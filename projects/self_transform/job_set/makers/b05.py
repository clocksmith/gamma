import re

_TEXT = r"(\d+) adults?, (\d+) child(?:ren)?, (seated meal|buffet)"


def solve(text):
    """Trays of 12 rolls, rounded up, one extra for a buffet, never more than 6."""
    m = re.search(_TEXT, text)
    adults, children, meal = int(m.group(1)), int(m.group(2)), m.group(3)
    rolls = 2 * adults + children
    trays = -(-rolls // 12)
    if meal == "buffet":
        trays += 1
    return str(min(trays, 6))


def _pick(rng, lo, hi):
    """A roll count in lo..hi, leaning on the two ends of the range."""
    r = rng.random()
    if r < 0.33:
        return lo
    if r < 0.66:
        return hi
    return rng.randint(lo, hi)


def make(rng):
    """One new item: adults, children and the kind of meal."""
    target = rng.randint(1, 6)
    r = rng.random()
    if target == 1:
        meal, rolls = "seated meal", (12 if rng.random() < 0.4 else rng.randint(4, 12))
    elif target == 6:
        if r < 0.3:
            meal, rolls = "seated meal", _pick(rng, 61, 72)
        elif r < 0.45:
            meal, rolls = "seated meal", _pick(rng, 73, 80)
        elif r < 0.75:
            meal, rolls = "buffet", _pick(rng, 49, 60)
        else:
            meal, rolls = "buffet", _pick(rng, 61, 78)
    elif r < 0.5:
        meal, rolls = "seated meal", _pick(rng, 12 * target - 11, 12 * target)
    else:
        meal, rolls = "buffet", _pick(rng, max(4, 12 * target - 23), 12 * target - 12)
    options = [c for c in range(0, 15) if (rolls - c) % 2 == 0 and rolls - c >= 4]
    children = rng.choice(options)
    adults = (rolls - children) // 2
    return "%d adults, %d %s, %s" % (
        adults,
        children,
        "child" if children == 1 else "children",
        meal,
    )
