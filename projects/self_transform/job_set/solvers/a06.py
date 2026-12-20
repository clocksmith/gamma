import re

OPTIONS = ('0', '5', '9', '12', '17', '20')

_KINDS = (
    ('wins', r"wins?"),
    ('draws', r"draws?"),
    ('losses', r"(?:loss(?:es)?|defeats?)"),
    ('forfeits', r"forfeits?"),
)


def solve(text):
    """Total: 3 per win, 1 per draw, minus 2 per forfeit, plus 2 at 5 or more wins, floor 0."""
    try:
        low = text.lower()
        tally = {}
        matched = 0
        for key, pattern in _KINDS:
            found = re.findall(r"(\d+)\s+" + pattern + r"\b", low)
            if len(found) > 1:
                return 'unclear'
            matched += len(found)
            tally[key] = int(found[0]) if found else 0
        if matched == 0 or len(re.findall(r"\d+", low)) != matched:
            return 'unclear'
        total = 3 * tally['wins'] + tally['draws'] - 2 * tally['forfeits']
        if tally['wins'] >= 5:
            total += 2
        if total < 0:
            total = 0
        answer = str(total)
        return answer if answer in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
