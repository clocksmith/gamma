import re

OPTIONS = ['0', '15', '20', '35', '40', '45', '50']


def solve(text):
    """Final litres in a tank kept between 0 and 50 after each change."""
    try:
        s = re.search(r'starts?\s+at\s+(\d+)\s*(?:litres?|liters?|l)\b', text, re.I)
        c = re.search(r'changes[^:]*:\s*(.*)', text, re.I | re.S)
        if not s or not c:
            return 'unclear'
        level = int(s.group(1))
        if level < 0 or level > 50:
            return 'unclear'
        body = c.group(1).strip().rstrip('.').strip()
        if body and body.lower() not in ('none', 'nothing'):
            for tok in re.split(r'[,;]', body):
                t = re.fullmatch(r'\s*([+\-\u2212\u2013])\s*(\d+)\s*', tok)
                if not t:
                    return 'unclear'
                n = int(t.group(2))
                if t.group(1) == '+':
                    level = min(50, level + n)
                else:
                    level = max(0, level - n)
        ans = str(level)
        return ans if ans in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
