import re

OPTIONS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri']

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
    """Ready day: stated working days (Mon-Fri) after the effective drop-off day."""
    try:
        m = re.search(r'dropped\s+off\s+(?:on\s+)?([A-Za-z]+)\.?,?\s+at\s+(\d{1,2}):(\d{2})', text, re.I)
        n = re.search(r'needs\s+(\d+)\s+working\s+days?', text, re.I)
        if not m or not n:
            return 'unclear'
        d = _day(m.group(1))
        h, mi = int(m.group(2)), int(m.group(3))
        if d is None or h > 23 or mi > 59:
            return 'unclear'
        days = int(n.group(1))
        # After 15:00 or at a weekend: counts as made on the next working day.
        if d >= 5 or h * 60 + mi > 15 * 60:
            d = (d + 1) % 7
            while d >= 5:
                d = (d + 1) % 7
        # d is Mon..Fri (0..4); the drop-off day is not counted, so step N working days on.
        d = (d + days) % 5
        ans = _NAMES[d]
        return ans if ans in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
