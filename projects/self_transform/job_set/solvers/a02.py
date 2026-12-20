import re
from fractions import Fraction

OPTIONS = ('0', '1', '2', '3', '4')

_TOKEN = r"^(?P<zone>[A-Za-z])(?P<kg>\d+(?:\.\d+)?)(?:kg)?(?P<hold>[hH])?$"


def solve(text):
    """Count the zone N or E parcels over 20 kg that are not on hold."""
    try:
        body = re.sub(r"^[^:]*:\s*", "", text.strip())
        body = body.rstrip(". \t\r\n")
        tokens = [t for t in re.split(r"[\s,;]+", body) if t]
        if not tokens:
            return 'unclear'
        count = 0
        for token in tokens:
            m = re.match(_TOKEN, token)
            if not m:
                return 'unclear'
            zone = m.group('zone').upper()
            if zone in ('N', 'E') and Fraction(m.group('kg')) > 20 and not m.group('hold'):
                count += 1
        answer = str(count)
        return answer if answer in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
