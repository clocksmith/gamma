import re

OPTIONS = ('Bears', 'Foxes', 'Kites', 'Moles', 'Rams', 'Toads')

_ENTRY = r"^(?:and\s+)?(?P<name>\S.*?)\s+(?P<pts>-?\d+)\s*/\s*(?P<con>\d+)$"


def _parts(text):
    body = re.sub(r"^[^\d:]*:\s*", "", text.strip())
    body = body.rstrip(". \t\r\n")
    return [p.strip() for p in re.split(r"[,;\n]", body) if p.strip()]


def solve(text):
    """Leader: most points, then fewer goals conceded, then alphabetical name."""
    try:
        parts = _parts(text)
        if not parts:
            return 'unclear'
        teams = []
        for part in parts:
            m = re.match(_ENTRY, part)
            if not m or not re.search(r"[^\W\d_]", m.group('name')):
                return 'unclear'
            teams.append((m.group('name').strip(), int(m.group('pts')), int(m.group('con'))))
        leader = min(teams, key=lambda t: (-t[1], t[2], t[0].casefold()))[0]
        for option in OPTIONS:
            if option.casefold() == leader.casefold():
                return option
        return 'unclear'
    except Exception:
        return 'unclear'
