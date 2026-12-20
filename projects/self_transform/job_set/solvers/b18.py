import re
from fractions import Fraction

OPTIONS = ('Main', 'Kids', 'Fast', 'Desk', 'Late')


def solve(text):
    """Queue after applying the steps in order, each later step overriding."""
    try:
        low = text.lower()

        is_child = bool(re.search(r"\bchild\b", low))
        is_adult = bool(re.search(r"\badult\b", low))
        if is_child == is_adult:
            return 'unclear'

        pain = re.findall(r"\bpain\s*(?:score|level)?\s*(?:of|is|:)?\s*(\d+(?:\.\d+)?)", low)
        if len(pain) != 1:
            return 'unclear'

        if re.search(r"\b(?:no|not|without|lacks|hasn't)\b[^,;.]*\breferral\b", low):
            referral = False
        elif re.search(r"\breferral\b", low):
            referral = True
        else:
            return 'unclear'

        times = re.findall(r"(?<![\d:])(\d{1,2}):(\d{2})(?![\d:])", low)
        if len(times) != 1:
            return 'unclear'
        hour, minute = int(times[0][0]), int(times[0][1])
        if hour > 23 or minute > 59:
            return 'unclear'
        after_six = hour * 60 + minute > 18 * 60

        queue = 'Main'
        if is_child:
            queue = 'Kids'
        if Fraction(pain[0]) > 6:
            queue = 'Fast'
        if referral and not is_child:
            queue = 'Desk'
        if after_six and not referral:
            queue = 'Late'
        return queue
    except Exception:
        return 'unclear'
