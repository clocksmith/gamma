import re

OPTIONS = ('0', '1', '2', '3', '4', '5')

_ENTRY = r"^(?:and\s+)?(?P<name>\S.*?)\s+(?P<days>\d+)(?:\s*days?)?(?:\s+\(?(?P<res>[Rr])\)?)?$"


def _parts(text):
    body = re.sub(r"^[^\d:]*:\s*", "", text.strip())
    body = body.rstrip(". \t\r\n")
    return [p.strip() for p in re.split(r"[,;\n]", body) if p.strip()]


def solve(text):
    """Count the books more than 7 days overdue that are not on reserve."""
    try:
        parts = _parts(text)
        if not parts:
            return 'unclear'
        count = 0
        for part in parts:
            m = re.match(_ENTRY, part)
            if not m or not re.search(r"[^\W\d_]", m.group('name')):
                return 'unclear'
            if int(m.group('days')) > 7 and not m.group('res'):
                count += 1
        answer = str(count)
        return answer if answer in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
