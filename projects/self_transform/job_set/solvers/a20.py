import re

OPTIONS = ['Ann', 'Ben', 'Cal', 'Dan', 'Eli']

_LOWER = [n.lower() for n in OPTIONS]
_NOBODY = {'nobody', 'none', 'noone', 'no-one', 'no one', ''}
_ALL = {'everyone', 'everybody', 'all'}


def solve(text):
    """Who does the dishes: fixed 5-day cycle from Ann on day 1, skipping those away."""
    try:
        m = re.search(r'\bday\s+(\d+)', text, re.I)
        a = re.search(r'\baway\s*:\s*(.*)', text, re.I | re.S)
        if not m or not a:
            return 'unclear'
        day = int(m.group(1))
        if day < 1:
            return 'unclear'
        gone = set()
        for tok in re.split(r',|;|\band\b|&', a.group(1), flags=re.I):
            w = tok.strip().strip('.').strip().lower()
            if w in _NOBODY:
                continue
            if w in _ALL:
                return 'unclear'
            if w in _LOWER:
                gone.add(w)
            elif re.fullmatch(r'[a-z]+', w):
                continue  # someone outside the cycle: no effect
            else:
                return 'unclear'
        due = (day - 1) % len(OPTIONS)
        for j in range(len(OPTIONS)):
            i = (due + j) % len(OPTIONS)
            if _LOWER[i] not in gone:
                return OPTIONS[i]
        return 'unclear'
    except Exception:
        return 'unclear'
