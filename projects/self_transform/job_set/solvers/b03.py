import re

OPTIONS = ['0', '1', '2', '3', '4']


def solve(text):
    """Count teams with at least 10 points (3 per win, 1 per draw) and fewer than 3 losses."""
    try:
        body = text.strip().rstrip('.').strip()
        if not body:
            return 'unclear'
        count = 0
        for tok in re.split(r'[;,]', body):
            t = re.fullmatch(r'\s*(\d+)\s*[-\u2013\u2212]\s*(\d+)\s*[-\u2013\u2212]\s*(\d+)\s*', tok)
            if not t:
                return 'unclear'
            wins, draws, losses = int(t.group(1)), int(t.group(2)), int(t.group(3))
            points = 3 * wins + draws
            if points >= 10 and losses < 3:
                count += 1
        ans = str(count)
        return ans if ans in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
