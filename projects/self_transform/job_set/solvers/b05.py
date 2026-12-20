import re

OPTIONS = ('1', '2', '3', '4', '5', '6')

PER_TRAY = 12
MAX_TRAYS = 6


def solve(text):
    """Trays baked: rolls rounded up to whole trays, one extra for a buffet, at most 6."""
    try:
        low = text.lower()
        adults = re.findall(r"(\d+)\s+adults?\b", low)
        children = re.findall(r"(\d+)\s+(?:child(?:ren)?|kids?)\b", low)
        if len(adults) > 1 or len(children) > 1 or not (adults or children):
            return 'unclear'
        if len(re.findall(r"\d+", low)) != len(adults) + len(children):
            return 'unclear'
        n_adults = int(adults[0]) if adults else 0
        n_children = int(children[0]) if children else 0
        buffet = bool(re.search(r"\bbuffet\b", low))
        if re.search(r"\b(?:not|no|non)\b[\s-]*(?:a\s+)?buffet\b", low):
            buffet = False
        rolls = 2 * n_adults + n_children
        trays = -(-rolls // PER_TRAY)
        if buffet:
            trays += 1
        trays = min(trays, MAX_TRAYS)
        answer = str(trays)
        return answer if answer in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
