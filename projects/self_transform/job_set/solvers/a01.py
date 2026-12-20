import re
from fractions import Fraction

OPTIONS = ('0', '1', '2', '3', '4', '5')

_NUM = r"\d+(?:\.\d+)?"
_ENTRY = (
    r"^(?:and\s+)?(?P<name>\S.*?)\s+(?P<age>" + _NUM + r")\s*/\s*(?P<wait>" + _NUM + r")$"
)


def _parts(text):
    body = re.sub(r"^[^\d:]*:\s*", "", text.strip())
    body = body.rstrip(". \t\r\n")
    return [p.strip() for p in re.split(r"[,;\n]", body) if p.strip()]


def solve(text):
    """Count the entries aged 65 or more that have waited more than 30 minutes."""
    try:
        parts = _parts(text)
        if not parts:
            return 'unclear'
        count = 0
        for part in parts:
            m = re.match(_ENTRY, part)
            if not m or not re.search(r"[^\W\d_]", m.group('name')):
                return 'unclear'
            age = Fraction(m.group('age'))
            wait = Fraction(m.group('wait'))
            if age >= 65 and wait > 30:
                count += 1
        answer = str(count)
        return answer if answer in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
