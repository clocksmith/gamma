import re
from fractions import Fraction

OPTIONS = ['Anna', 'Hugo', 'Ivan', 'Karl', 'Rosa', 'Vera']


def solve(text):
    """Winner by size + shape (minus 2 if late); a tie goes to the higher size mark."""
    try:
        body = text.strip().rstrip('.').strip()
        if not body:
            return 'unclear'
        growers = []
        for tok in re.split(r'[,;]', body):
            t = re.fullmatch(
                r'\s*([^\d+,;]+?)\s+(\d+(?:\.\d+)?)\s*\+\s*(\d+(?:\.\d+)?)\s*(\(?\s*late\s*\)?)?\s*',
                tok, re.I)
            if not t:
                return 'unclear'
            name = t.group(1).strip()
            size = Fraction(t.group(2))
            shape = Fraction(t.group(3))
            score = size + shape - (2 if t.group(4) else 0)
            growers.append((score, size, name))
        best = max((g[0], g[1]) for g in growers)
        winners = [g[2] for g in growers if (g[0], g[1]) == best]
        if len(winners) != 1:
            # Tied on score and on size mark: the rule does not break it.
            return 'unclear'
        ans = winners[0]
        for opt in OPTIONS:
            if opt.lower() == ans.lower():
                return opt
        return 'unclear'
    except Exception:
        return 'unclear'
