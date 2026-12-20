import re
from fractions import Fraction

OPTIONS = ('0', '7', '10', '14', '21', '42')

_SELF = r"(?:(?:the\s+)?(?:same|this|hirer|borrower|member)\b|(?:them|him|her|it|your|my)sel\w+)"


def solve(text):
    """Hire days from 21 with the four adjustments applied in the stated order."""
    try:
        low = text.lower()

        if re.search(r"\bpower\b", low):
            power = True
        elif re.search(r"\bhand\b", low):
            power = False
        else:
            return 'unclear'

        if re.search(r"\b(?:not\s+an?|non)[\s-]*trade\b", low):
            trade = False
        elif re.search(r"\btrade\b", low):
            trade = True
        elif re.search(r"\bmember\b", low):
            trade = False
        else:
            return 'unclear'

        if re.search(r"\b(?:not|never|un)[\s-]*reserved\b|\bno\s+reserv", low):
            reserved = False
        elif re.search(r"\breserved\b", low):
            reserved = not re.search(r"reserved\s+by\s+" + _SELF, low)
        else:
            return 'unclear'

        fees = re.findall(r"\bfees?\s*(?:of|are|:)?\s*(\d+(?:\.\d+)?)", low)
        if len(fees) == 1:
            owed = Fraction(fees[0])
        elif not fees and re.search(r"\bno\s+(?:unpaid\s+)?fees?\b", low):
            owed = Fraction(0)
        else:
            return 'unclear'

        days = 21
        if power:
            days = 7
        if trade:
            days *= 2
        if reserved and days > 10:
            days = 10
        if owed > 5:
            days = 0
        answer = str(days)
        return answer if answer in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
