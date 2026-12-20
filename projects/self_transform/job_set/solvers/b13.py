import re

OPTIONS = ('Lions', 'Bears', 'Wolves', 'Eagles', 'Stars')

_ENTRY = r"^(?:and\s+)?(?P<name>\S.*?)\s+(?P<pts>-?\d+)\s*/\s*(?P<pen>\d+)$"


def _parts(text):
    body = re.sub(r"^[^\d:]*:\s*", "", text.strip())
    body = body.rstrip(". \t\r\n")
    return [p.strip() for p in re.split(r"[,;\n]", body) if p.strip()]


def solve(text):
    """Winner among teams with under 3 penalties: most points, fewer penalties, listed first."""
    try:
        parts = _parts(text)
        if not parts:
            return 'unclear'
        teams = []
        for pos, part in enumerate(parts):
            m = re.match(_ENTRY, part)
            if not m or not re.search(r"[^\W\d_]", m.group('name')):
                return 'unclear'
            teams.append((pos, m.group('name').strip(), int(m.group('pts')), int(m.group('pen'))))
        alive = [t for t in teams if t[3] < 3]
        if not alive:
            return 'unclear'
        winner = min(alive, key=lambda t: (-t[2], t[3], t[0]))[1]
        for option in OPTIONS:
            if option.casefold() == winner.casefold():
                return option
        return 'unclear'
    except Exception:
        return 'unclear'
