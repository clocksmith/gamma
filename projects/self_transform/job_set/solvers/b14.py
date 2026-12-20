import re
from fractions import Fraction

OPTIONS = ('Red', 'Green', 'Gold', 'Black', 'White')

_ENTRY = (
    r"^(?:and\s+)?(?P<name>\S.*?)\s+d\s*(?P<day>\d+)\s+(?P<kg>\d+(?:\.\d+)?)\s*kg"
    r"(?:\s+\(?(?P<hold>on\s+hold|hold|held)\)?)?$"
)


def solve(text):
    """Second crate loaded: earliest due day first, heavier on a tie, skipping holds."""
    try:
        body = re.sub(r"^[^\d:]*:\s*", "", text.strip())
        body = body.rstrip(". \t\r\n")
        parts = [p.strip() for p in re.split(r"[,;\n]", body) if p.strip()]
        if not parts:
            return 'unclear'
        crates = []
        for part in parts:
            m = re.match(_ENTRY, part, flags=re.IGNORECASE)
            if not m or not re.search(r"[^\W\d_]", m.group('name')):
                return 'unclear'
            if m.group('hold'):
                continue
            crates.append((int(m.group('day')), -Fraction(m.group('kg')), m.group('name').strip()))
        if len(crates) < 2:
            return 'unclear'
        crates.sort(key=lambda c: (c[0], c[1]))
        keys = [(c[0], c[1]) for c in crates]
        if keys[1] == keys[0]:
            return 'unclear'
        if len(keys) > 2 and keys[2] == keys[1]:
            return 'unclear'
        second = crates[1][2]
        for option in OPTIONS:
            if option.casefold() == second.casefold():
                return option
        return 'unclear'
    except Exception:
        return 'unclear'
