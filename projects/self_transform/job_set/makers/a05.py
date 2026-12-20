import re

_TEXT = r"Lunch needs (\d+) portions and dinner needs (\d+)\."

# Total-portion ranges that give each answer, kept inside the six options.
_RANGES = {
    1: (10, 24),
    2: (25, 48),
    3: (49, 60),
    4: (61, 72),
    5: (73, 96),
    6: (97, 120),
}


def solve(text):
    """Whole 1000 g bags for enough whole batches, plus a spare above 60 portions."""
    m = re.search(_TEXT, text)
    total = int(m.group(1)) + int(m.group(2))
    batches = -(-total // 6)
    grams = batches * 250
    bags = -(-grams // 1000)
    if total > 60:
        bags += 1
    return str(bags)


def make(rng):
    """One new item: lunch and dinner portion counts."""
    target = rng.randint(1, 6)
    lo, hi = _RANGES[target]
    r = rng.random()
    if r < 0.2 and target > 1:
        total = lo
    elif r < 0.4:
        total = hi
    else:
        total = rng.randint(lo, hi)
    lunch = rng.randint(max(3, total - 75), min(total - 3, 90))
    dinner = total - lunch
    return "Lunch needs %d portions and dinner needs %d." % (lunch, dinner)
