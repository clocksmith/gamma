import re

OPTIONS = ['0', '5', '10', '15', '20', '25', '35', '55']


def solve(text):
    """Minutes waited after 5 minutes of loading; shuttles at :10 and :40, no 12:10."""
    try:
        m = re.search(r'arrives?\s+at\s+(\d{1,2}):(\d{2})', text, re.I)
        if not m:
            return 'unclear'
        h, mi = int(m.group(1)), int(m.group(2))
        if h > 23 or mi > 59:
            return 'unclear'
        ready = h * 60 + mi + 5
        for wait in range(0, 1441):
            t = (ready + wait) % 1440
            if t % 60 in (10, 40) and t != 12 * 60 + 10:
                ans = str(wait)
                return ans if ans in OPTIONS else 'unclear'
        return 'unclear'
    except Exception:
        return 'unclear'
