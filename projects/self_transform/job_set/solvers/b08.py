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


def _count(start, n, holidays, once):
    """Step n working days on from start. Sundays are skipped. A named holiday is
    skipped once (its first occurrence after filing) or every time it comes up."""
    weekly = 6 - len(holidays - {6})
    if once:
        if n > 60:
            n = 60 + (n - 60) % 6
    else:
        if weekly <= 0:
            return None
        if n > 60:
            n = 60 + (n - 60) % weekly
    d = start
    pending = set(holidays)
    while n > 0:
        d = (d + 1) % 7
        if d == 6:
            continue
        if d in pending:
            if once:
                pending.discard(d)
            continue
        n -= 1
    return d


def solve(text):
    """Ready day: stated working days (Mon-Sat) after filing, skipping Sundays and named holidays."""
    try:
        f = re.search(r'filed\s+(?:on\s+)?([A-Za-z]+)', text, re.I)
        n = re.search(r'needs\s+(\d+)\s+working\s+days?', text, re.I)
        if not f or not n:
            return 'unclear'
        start = _day(f.group(1))
        if start is None:
            return 'unclear'
        holidays = set()
        if not re.search(r'\bno\s+holidays?\b', text, re.I):
            h = re.search(r'\bholidays?\s*:?\s*(.*)', text, re.I | re.S)
            if not h:
                return 'unclear'
            for w in re.findall(r'[A-Za-z]+', h.group(1)):
                if w.lower() in ('and', 'or', 'on', 'is', 'are'):
                    continue
                k = _day(w)
                if k is None:
                    return 'unclear'
                holidays.add(k)
            if not holidays:
                return 'unclear'
        count = int(n.group(1))
        one = _count(start, count, holidays, True)
        every = _count(start, count, holidays, False)
        if one is None or every is None or one != every:
            # The count runs past a second occurrence of a named holiday's weekday;
            # the rule does not say whether the holiday repeats.
            return 'unclear'
        ans = _NAMES[one]
        return ans if ans in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
