import re

OPTIONS = ('1', '2', '3', '4', '5', '6')

SERVES = 6
FLOUR_PER_BATCH = 250
BAG = 1000
SPARE_ABOVE = 60


def solve(text):
    """Whole flour bags for enough whole batches, plus a spare above 60 portions."""
    try:
        needs = re.findall(r"\bneeds?\s+(\d+)\b", text, flags=re.IGNORECASE)
        every = re.findall(r"\d+(?:[.,]\d+)*", text)
        if not needs or needs != every:
            return 'unclear'
        total = sum(int(n) for n in needs)
        batches = -(-total // SERVES)
        flour = batches * FLOUR_PER_BATCH
        bags = -(-flour // BAG)
        if total > SPARE_ABOVE:
            bags += 1
        answer = str(bags)
        return answer if answer in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
