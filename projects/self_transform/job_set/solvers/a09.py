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
    """Filing day: N working days before the event day (weekend counts as Friday)."""
    try:
        days = [d for d in (_day(w) for w in re.findall(r"[A-Za-z]+", text)) if d is not None]
        if len(set(days)) != 1:
            return 'unclear'
        guests = re.findall(r"(\d[\d,]*)\s+guests?\b", text, flags=re.IGNORECASE)
        if len(guests) != 1:
            return 'unclear'
        count = int(guests[0].replace(',', ''))
        day = days[0]
        if day >= 5:
            day = 4
        n = 4 if count > 500 else 2
        return OPTIONS[(day - n) % 5]
    except Exception:
        return 'unclear'
