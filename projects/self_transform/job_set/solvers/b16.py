import re
from fractions import Fraction

OPTIONS = ['refund', 'credit', 'swap', 'deny', 'repair']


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
    """Start at refund; apply every step that fits in order, a later one overriding."""
    try:
        t = text.lower()
        d = re.search(r'\bbought\s+(\d+)\s+days?\s+ago', t)
        p = re.search(r'\bprice\s*:?\s*(?:of\s+|is\s+)?[^\d\s,;]?\s*(\d+(?:\.\d+)?)', t)
        receipt = _receipt(t)
        faulty = _faulty(t)
        opened = _opened(t)
        if not d or not p or receipt is None or faulty is None or opened is None:
            return 'unclear'
        days = int(d.group(1))
        price = Fraction(p.group(1))
        out = 'refund'
        if days > 30:
            out = 'credit'
        if opened:
            out = 'swap'
        if (not receipt) and price > 20:
            out = 'deny'
        if faulty and days < 90:
            out = 'repair'
        return out
    except Exception:
        return 'unclear'
