import re
import math
from fractions import Fraction

OPTIONS = ['5', '8', '10', '11', '13', '16', '20']


def solve(text):
    """Parcel fee: 2 per kg (weight rounded up), +3 if fragile, cap 20, member pays half rounded down."""
    try:
        low = text.lower()
        w = re.search(r'(\d+(?:\.\d+)?)\s*kg\b', low)
        if not w:
            return 'unclear'
        kilos = math.ceil(Fraction(w.group(1)))
        if re.search(r'\b(?:not|non)[\s-]*fragile\b', low):
            fragile = False
        elif re.search(r'\bfragile\b', low):
            fragile = True
        else:
            return 'unclear'
        if re.search(r'\b(?:not\s+a\s+member|not\s+member|non[\s-]*member|no\s+member)\b', low):
            member = False
        elif re.search(r'\bmember\b', low):
            member = True
        else:
            return 'unclear'
        fee = 2 * kilos
        if fragile:
            fee += 3
        fee = min(fee, 20)
        if member:
            fee //= 2
        ans = str(fee)
        return ans if ans in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
