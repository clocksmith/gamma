import re
from fractions import Fraction

OPTIONS = ['deny', 'refund', 'repair', 'swap', 'credit']


def _receipt(t):
    if re.search(r'\b(?:no|without|lost|missing)\b[^,;.]*\breceipt\b', t):
        return False
    if re.search(r'\breceipt\b[^,;.]*\b(?:not\s+shown|missing|lost)\b', t):
        return False
    if re.search(r'\breceipt\b', t):
        return True
    return None


def _faulty(t):
    if re.search(r"\b(?:not|isn't)\s+(?:faulty|broken|defective)\b", t):
        return False
    if re.search(r"\b(?:not\s+working|doesn't\s+work|does\s+not\s+work)\b", t):
        return True
    if re.search(r'\b(?:faulty|broken|defective)\b', t):
        return True
    if re.search(r'\b(?:working|works)\b', t):
        return False
    return None


def _opened(t):
    if re.search(r'\b(?:unopened|sealed|not\s+opened|never\s+opened)\b', t):
        return False
    if re.search(r'\b(?:opened|unsealed)\b', t):
        return True
    return None


def solve(text):
    """First rule that applies: no receipt, price under 10, faulty, opened, over 30 days."""
    try:
        t = text.lower()
        receipt = _receipt(t)
        if receipt is None:
            return 'unclear'
        if not receipt:
            return 'deny'
        p = re.search(r'\bprice\s*:?\s*(?:of\s+|is\s+)?[^\d\s,;]?\s*(\d+(?:\.\d+)?)', t)
        if not p:
            return 'unclear'
        if Fraction(p.group(1)) < 10:
            return 'refund'
        faulty = _faulty(t)
        if faulty is None:
            return 'unclear'
        if faulty:
            return 'repair'
        opened = _opened(t)
        if opened is None:
            return 'unclear'
        if opened:
            return 'swap'
        d = re.search(r'\bbought\s+(\d+)\s+days?\s+ago', t)
        if not d:
            return 'unclear'
        if int(d.group(1)) > 30:
            return 'credit'
        return 'refund'
    except Exception:
        return 'unclear'
