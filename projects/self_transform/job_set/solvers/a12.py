import re

OPTIONS = ['0', '3', '6', '9', '11', '14', '17']


def solve(text):
    """Minutes waited at the stop; buses at :00, :20, :40; walk 12 min, 15 in rain."""
    try:
        low = text.lower()
        m = re.search(r'leaves?\s+(?:home\s+)?at\s+(\d{1,2}):(\d{2})', low)
        if not m:
            return 'unclear'
        h, mi = int(m.group(1)), int(m.group(2))
        if h > 23 or mi > 59:
            return 'unclear'
        neg = re.search(r"\b(?:not|no|isn't|without)\s+rain", low)
        dry = bool(re.search(r'\bdry\b', low)) or bool(neg)
        rain = bool(re.search(r'\brain', low)) and not neg
        if dry == rain:
            return 'unclear'
        walk = 15 if rain else 12
        arrive = h * 60 + mi + walk
        wait = (-arrive) % 20
        ans = str(wait)
        return ans if ans in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
