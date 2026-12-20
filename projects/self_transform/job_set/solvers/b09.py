import re

OPTIONS = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri')
_FULL = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')


def _day(word):
    w = word.lower()
    if len(w) < 3:
        return None
    for i, full in enumerate(_FULL):
        if full.startswith(w):
            return i
    return None


def solve(text):
    """Test day: pressing day plus calendar days; weekend moves to Mon, or back to Fri if soft."""
    try:
        low = text.lower()
        days = [d for d in (_day(w) for w in re.findall(r"[a-z]+", low)) if d is not None]
        if len(set(days)) != 1:
            return 'unclear'
        offsets = re.findall(r"(\d+)\s+(?:calendar\s+)?days?\b", low)
        if len(offsets) != 1:
            return 'unclear'
        day = (days[0] + int(offsets[0])) % 7
        if day >= 5:
            soft = bool(re.search(r"\bsoft\b", low))
            if re.search(r"\b(?:not|non)[\s-]+soft\b", low):
                soft = False
            day = 4 if soft else 0
        return OPTIONS[day]
    except Exception:
        return 'unclear'
