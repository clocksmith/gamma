import re

OPTIONS = ['0', '2', '4', '5', '7', '9']


def solve(text):
    """Final stock; an order bigger than the current stock is refused."""
    try:
        s = re.search(r'start\s+(\d+)', text, re.I)
        e = re.search(r'events\s*:\s*(.*)', text, re.I | re.S)
        if not s or not e:
            return 'unclear'
        stock = int(s.group(1))
        body = e.group(1).strip().rstrip('.').strip()
        if body and body.lower() not in ('none', 'nothing'):
            for tok in re.split(r'[,;]', body):
                t = re.fullmatch(r'\s*([+\-\u2212\u2013])\s*(\d+)\s*', tok)
                if not t:
                    return 'unclear'
                n = int(t.group(2))
                if t.group(1) == '+':
                    stock += n
                elif n > stock:
                    pass  # refused, changes nothing
                else:
                    stock -= n
        ans = str(stock)
        return ans if ans in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
