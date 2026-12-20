import re

OPTIONS = ('Amy', 'Dan', 'Kim', 'Ned', 'Ray', 'Sue')

_LAYOUT = r"^\s*Queue\s*:\s*(?P<queue>.*?)(?:\s*Events?\s*:\s*(?P<events>.*?))?\s*$"
_EMPTY = ('', 'empty', 'none', 'nobody', 'no one', '-')


def _items(chunk):
    chunk = (chunk or '').strip().rstrip(". \t\r\n")
    if chunk.lower() in _EMPTY:
        return []
    return [p.strip() for p in re.split(r"[,;\n]", chunk) if p.strip()]


def _run(queue, events, move):
    line = list(queue)
    for kind, name in events:
        if kind == 'cut':
            if line:
                line.pop(0)
            continue
        if move and name in line:
            line.remove(name)
        if kind == 'in':
            line.append(name)
        else:
            line.insert(0, name)
    return line[0] if line else None


def solve(text):
    """Who is at the front after applying the in / vip / cut events in order."""
    try:
        m = re.match(_LAYOUT, text, flags=re.IGNORECASE | re.DOTALL)
        if not m:
            return 'unclear'
        queue = [name.casefold() for name in _items(m.group('queue'))]
        events = []
        for raw in _items(m.group('events')):
            ev = re.match(r"^(in|vip)\s+(\S.*)$", raw, flags=re.IGNORECASE)
            if ev:
                events.append((ev.group(1).lower(), ev.group(2).strip().casefold()))
            elif raw.lower() == 'cut':
                events.append(('cut', None))
            else:
                return 'unclear'
        # A repeated name is read both ways (a second person, or the same person
        # moving); the item is settled only if both readings agree.
        front = _run(queue, events, move=False)
        other = _run(queue, events, move=True)
        if front is None or front != other:
            return 'unclear'
        for option in OPTIONS:
            if option.casefold() == front:
                return option
        return 'unclear'
    except Exception:
        return 'unclear'
