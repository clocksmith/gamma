import re
from fractions import Fraction

OPTIONS = ['0', '4', '6', '8', '10', '12', '20']


def _fmt(fr):
    if fr.denominator == 1:
        return str(fr.numerator)
    return str(float(fr))


def solve(text):
    """Parking fee: 4 per started hour, capped at 20, free up to 15 min, permit pays half."""
    try:
        low = text.lower()
        m = re.search(
            r'stayed\s+(?:for\s+)?(?:(\d+)\s*h(?:ours?|rs?)?\b\.?)?\s*(?:and\s+)?'
            r'(?:(\d+)\s*min(?:utes?|s)?\b)?',
            low)
        if not m or (m.group(1) is None and m.group(2) is None):
            return 'unclear'
        total = int(m.group(1) or 0) * 60 + int(m.group(2) or 0)
        if re.search(r'\bno\s+permit\b|\bwithout\s+(?:a\s+)?permit\b|\bnot\s+a\s+permit\b|\bnon-?permit\b', low):
            permit = False
        elif re.search(r'\bpermit\b', low):
            permit = True
        else:
            return 'unclear'
        if total <= 15:
            fee = Fraction(0)
        else:
            hours = -(-total // 60)  # a part hour counts as a full hour
            fee = Fraction(min(20, 4 * hours))
        if permit:
            fee = fee / 2
        ans = _fmt(fee)
        return ans if ans in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
