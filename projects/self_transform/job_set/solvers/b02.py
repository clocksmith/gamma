import re
from fractions import Fraction

OPTIONS = ('0', '1', '2', '3', '4')

_SAMPLE = (
    r"(?<![\w.])(?P<temp>[-\u2212]?\d+(?:\.\d+)?)\s*\u00b0?\s*C\b[\s,]*(?P<vol>\d+(?:\.\d+)?)\s*ml\b"
)


def solve(text):
    """Count the samples at 2 to 8 C inclusive with at least 5 ml."""
    try:
        samples = list(re.finditer(_SAMPLE, text, flags=re.IGNORECASE))
        if not samples:
            return 'unclear'
        if re.search(r"\d", re.sub(_SAMPLE, " ", text, flags=re.IGNORECASE)):
            return 'unclear'
        count = 0
        for m in samples:
            temp = Fraction(m.group('temp').replace('\u2212', '-'))
            vol = Fraction(m.group('vol'))
            if 2 <= temp <= 8 and vol >= 5:
                count += 1
        answer = str(count)
        return answer if answer in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
