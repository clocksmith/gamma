import re

NAMES = ["Anna", "Hugo", "Ivan", "Karl", "Rosa", "Vera"]
OFFSETS = [0, 0, 0, 1, 1, 1, 2, 2, 3, 4]


def _entries(text):
    out = []
    for name, size, shape, late in re.findall(
            r"([A-Z][a-z]+) (\d+)\+(\d+)( late)?", text):
        out.append((name, int(size), int(shape), bool(late)))
    return out


def _winners(entries, use_late=True):
    """Names left after the rule: top score, then top size mark among those."""
    scored = []
    for name, size, shape, late in entries:
        score = size + shape - (2 if late and use_late else 0)
        scored.append((score, size, name))
    best = max(s for s, _, _ in scored)
    top = [(size, name) for s, size, name in scored if s == best]
    big = max(size for size, _ in top)
    return [name for size, name in top if size == big], len(top)


def solve(text):
    names, _ = _winners(_entries(text))
    return names[0]


def _draw(rng):
    top = rng.randint(9, 16)
    n_late = rng.choice([1, 1, 1, 2, 2, 3])
    late_at = rng.sample(range(6), n_late)
    entries = []
    for i, name in enumerate(NAMES):
        late = i in late_at
        raw = top - rng.choice(OFFSETS) + (2 if late else 0)
        raw = max(3, min(18, raw))
        size = rng.randint(max(1, raw - 9), min(9, raw - 1))
        entries.append((name, size, raw - size, late))
    return entries


def make(rng):
    want_tie = rng.random() < 0.6
    late_mode = rng.choice(["wins", "loses", "any"])
    tries = 0
    while True:
        tries += 1
        entries = _draw(rng)
        names, tied = _winners(entries)
        if len(names) != 1:
            continue
        if tries <= 300:
            if want_tie != (tied > 1):
                continue
            winner = [e for e in entries if e[0] == names[0]][0]
            if late_mode == "wins" and not winner[3]:
                continue
            if late_mode == "loses":
                raw_names, _ = _winners(entries, use_late=False)
                if names[0] in raw_names:
                    continue
        parts = []
        for name, size, shape, late in entries:
            parts.append("%s %d+%d%s" % (name, size, shape, " late" if late else ""))
        return ", ".join(parts)
