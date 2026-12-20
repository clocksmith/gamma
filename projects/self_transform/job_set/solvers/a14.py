import re

OPTIONS = ('Red', 'Blue', 'Green', 'Black', 'White', 'Gold')

_ENTRY = (
    r"^(?:and\s+)?(?P<name>\S.*?)\s+(?P<urg>\d+)\s+(?P<h>\d{1,2}):(?P<m>\d{2})"
    r"(?:\s+\(?(?P<hold>on\s+hold|hold|held)\)?)?$"
)


def solve(text):
    """Next rack: lowest urgency number, then earliest arrival, skipping samples on hold."""
    try:
        body = text.strip().rstrip(". \t\r\n")
        parts = [p.strip() for p in re.split(r"[,;\n]", body) if p.strip()]
        if not parts:
            return 'unclear'
        ready = []
        for part in parts:
            m = re.match(_ENTRY, part, flags=re.IGNORECASE)
            if not m or not re.search(r"[^\W\d_]", m.group('name')):
                return 'unclear'
            hour, minute = int(m.group('h')), int(m.group('m'))
            if hour > 23 or minute > 59:
                return 'unclear'
            if m.group('hold'):
                continue
            ready.append((int(m.group('urg')), hour * 60 + minute, m.group('name').strip()))
        if not ready:
            return 'unclear'
        ready.sort(key=lambda s: (s[0], s[1]))
        best = ready[0]
        rivals = {s[2].casefold() for s in ready if (s[0], s[1]) == (best[0], best[1])}
        if len(rivals) != 1:
            return 'unclear'
        for option in OPTIONS:
            if option.casefold() == best[2].casefold():
                return option
        return 'unclear'
    except Exception:
        return 'unclear'
