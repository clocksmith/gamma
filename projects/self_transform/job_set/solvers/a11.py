import re
from fractions import Fraction

OPTIONS = ['4', '6', '7', '8', '11', '12']

_FULL = {'mon': 'monday', 'tue': 'tuesday', 'wed': 'wednesday', 'thu': 'thursday',
         'fri': 'friday', 'sat': 'saturday', 'sun': 'sunday'}


def _day(word):
    w = word.strip().lower().rstrip('.')
    key = w[:3]
    if key in _FULL and _FULL[key].startswith(w):
        return key
    return None


def _fmt(fr):
    if fr.denominator == 1:
        return str(fr.numerator)
    return str(float(fr))


def solve(text):
    """Paid hours: length, minus 1 if longer than 6 h, then doubled for a Sunday start."""
    try:
        m = re.search(
            r'starts\s+(?:on\s+)?([A-Za-z]+)\.?,?\s+(?:at\s+)?(\d{1,2}):(\d{2})'
            r'.*?ends\s+(?:at\s+)?(\d{1,2}):(\d{2})',
            text, re.I | re.S)
        if not m:
            return 'unclear'
        day = _day(m.group(1))
        sh, sm, eh, em = (int(m.group(i)) for i in (2, 3, 4, 5))
        if day is None or sh > 23 or eh > 23 or sm > 59 or em > 59:
            return 'unclear'
        start = sh * 60 + sm
        end = eh * 60 + em
        minutes = (end - start) % 1440
        if minutes == 0:
            # Same start and end clock time: 0 hours or 24 hours, not settled.
            return 'unclear'
        hours = Fraction(minutes, 60)
        if hours > 6:
            hours -= 1
        if day == 'sun':
            hours *= 2
        ans = _fmt(hours)
        return ans if ans in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
