import re

OPTIONS = ['0', '1', '2', '3', '4', '5', '6']


def solve(text):
    """Count overdue loans: plain > 21 days, renewed (R) > 35 days."""
    try:
        m = re.search(r'days\s+out\s*:\s*(.*)', text, re.I | re.S)
        if not m:
            return 'unclear'
        body = m.group(1).strip().rstrip('.').strip()
        if not body:
            return 'unclear'
        count = 0
        for tok in re.split(r'[,;]', body):
            t = re.fullmatch(r'\s*(\d+)\s*([Rr]?)\s*', tok)
            if not t:
                return 'unclear'
            days = int(t.group(1))
            limit = 35 if t.group(2) else 21
            if days > limit:
                count += 1
        ans = str(count)
        return ans if ans in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
