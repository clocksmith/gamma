import re

OPTIONS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']

_DAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']
_NAMES = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
_FULL = {'mon': 'monday', 'tue': 'tuesday', 'wed': 'wednesday', 'thu': 'thursday',
         'fri': 'friday', 'sat': 'saturday', 'sun': 'sunday'}


def _day(word):
    w = word.strip().lower().rstrip('.')
    key = w[:3]
    if key in _FULL and _FULL[key].startswith(w):
        return _DAYS.index(key)
    return None


def solve(text):
    """Due day: N working days (Mon-Sat) after the sample day, also skipping the
    next occurrence of a stated closed day."""
    try:
        s = re.search(r'sample\s+taken\s+(?:on\s+)?([A-Za-z]+)', text, re.I)
        n = re.search(r'\bN\s+is\s+(\d+)', text, re.I)
        if not s or not n:
            return 'unclear'
        d = _day(s.group(1))
        if d is None:
            return 'unclear'
        closed = set()
        if not re.search(r'\bno\s+closed\s+days?\b', text, re.I):
            c = re.search(r'closed\s+days?\s*:?\s*(.*)', text, re.I | re.S)
            if not c:
                return 'unclear'
            for w in re.findall(r'[A-Za-z]+', c.group(1)):
                if w.lower() in ('and', 'or', 'is', 'are', 'on'):
                    continue
                k = _day(w)
                if k is None:
                    return 'unclear'
                closed.add(k)
            if not closed:
                return 'unclear'
        count = int(n.group(1))
        if count > 60:
            # Past the first week every 6 working days is exactly one week.
            count = 60 + (count - 60) % 6
        pending = set(closed)
        while count > 0:
            d = (d + 1) % 7
            if d == 6:
                continue  # never Sunday
            if d in pending:
                pending.discard(d)  # only its next occurrence is skipped
                continue
            count -= 1
        ans = _NAMES[d]
        return ans if ans in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
