import re
from fractions import Fraction

OPTIONS = ('gold', 'silver', 'bronze', 'basic', 'retry')


def solve(text):
    """Band for the average of the best two of three scores; any 0 means retry."""
    try:
        body = re.sub(r"^[^\d:]*:\s*", "", text.strip())
        found = re.findall(r"(?<![\w.])-?\d+(?:\.\d+)?", body)
        if len(found) != 3 or len(re.findall(r"\d+(?:\.\d+)?", body)) != 3:
            return 'unclear'
        scores = [Fraction(s) for s in found]
        if any(s < 0 for s in scores):
            return 'unclear'
        if any(s == 0 for s in scores):
            return 'retry'
        kept = sorted(scores)[1:]
        average = sum(kept) / 2
        if average >= 9:
            return 'gold'
        if average >= 7:
            return 'silver'
        if average >= 5:
            return 'bronze'
        return 'basic'
    except Exception:
        return 'unclear'
