import re
from fractions import Fraction

OPTIONS = ('none', 'low', 'mid', 'high', 'top')
_LEVELS = ('none', 'low', 'mid', 'high')

_SHORT = r"(?:short(?:ness)?\s+of\s+breath|breathless)"


def _short_of_breath(low):
    if not re.search(_SHORT, low):
        return False
    if re.search(r"\b(?:not|no|never|isn't|without|denies)\b[^,.;]*" + _SHORT, low):
        return False
    return True


def solve(text):
    """Pain band, raised one step (never above high) at 70 or over; top if short of breath."""
    try:
        low = text.lower()
        if _short_of_breath(low):
            return 'top'
        age = re.findall(r"\baged?\s*(?:of|is|:)?\s*(\d+(?:\.\d+)?)", low)
        pain = re.findall(r"\bpain\s*(?:score|level)?\s*(?:of|is|:)?\s*(\d+(?:\.\d+)?)", low)
        if len(age) != 1 or len(pain) != 1:
            return 'unclear'
        score = Fraction(pain[0])
        if score.denominator != 1:
            return 'unclear'
        score = int(score)
        if score == 0:
            level = 0
        elif 1 <= score <= 3:
            level = 1
        elif 4 <= score <= 6:
            level = 2
        elif 7 <= score <= 10:
            level = 3
        else:
            return 'unclear'
        if Fraction(age[0]) >= 70:
            level = min(level + 1, 3)
        return _LEVELS[level]
    except Exception:
        return 'unclear'
