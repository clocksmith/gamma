import re

OPTIONS = ['Ada', 'Bo', 'Cal', 'Dot', 'Ed', 'Flo']

_LOWER = [n.lower() for n in OPTIONS]
_NOBODY = {'nobody', 'none', 'noone', 'no-one', 'no one', ''}
_ALL = {'everyone', 'everybody', 'all'}


def solve(text):
    """Who has duty N nights after the last one, skipping people who are away."""
    try:
        last = re.search(r'last\s+on\s+duty\s*:\s*([A-Za-z]+)', text, re.I)
        away = re.search(r'away\s*:\s*(.*?)\s*[.;,]?\s*nights\s+ahead', text, re.I | re.S)
        nights = re.search(r'nights\s+ahead\s*:\s*(\d+)', text, re.I)
        if not last or not away or not nights:
            return 'unclear'
        who = last.group(1).lower()
        if who not in _LOWER:
            return 'unclear'
        n = int(nights.group(1))
        gone = set()
        for tok in re.split(r',|;|\band\b|&', away.group(1), flags=re.I):
            w = tok.strip().strip('.').strip().lower()
            if w in _NOBODY:
                continue
            if w in _ALL:
                return 'unclear'
            if w in _LOWER:
                gone.add(w)
            elif re.fullmatch(r'[a-z]+', w):
                continue  # someone not on the list: no effect on the rota
            else:
                return 'unclear'
        if n == 0:
            return OPTIONS[_LOWER.index(who)]
        start = _LOWER.index(who)
        order = [(start + j) % len(OPTIONS) for j in range(1, len(OPTIONS) + 1)]
        avail = [i for i in order if _LOWER[i] not in gone]
        if not avail:
            return 'unclear'
        return OPTIONS[avail[(n - 1) % len(avail)]]
    except Exception:
        return 'unclear'
