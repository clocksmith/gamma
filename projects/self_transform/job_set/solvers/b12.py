import re

OPTIONS = ['night', 'dawn', 'day', 'dusk', 'late']


def solve(text):
    """Part of day in which firing ends; a cold kiln takes twice the firing time."""
    try:
        low = text.lower()
        s = re.search(r'starts?\s+(?:at\s+)?(\d{1,2}):(\d{2})', low)
        f = re.search(
            r'fires?\s+(?:for\s+)?(?:(\d+)\s*h(?:ours?|rs?)?\b\.?)?\s*(?:and\s+)?'
            r'(?:(\d+)\s*min(?:utes?|s)?\b)?',
            low)
        if not s or not f or (f.group(1) is None and f.group(2) is None):
            return 'unclear'
        h, mi = int(s.group(1)), int(s.group(2))
        if h > 23 or mi > 59:
            return 'unclear'
        if re.search(r'\bnot\s+(?:a\s+)?cold\b', low):
            cold = False
        elif re.search(r'\bcold\b', low):
            cold = True
        elif re.search(r'\b(?:warm|hot|heated|preheated)\b', low):
            cold = False
        else:
            return 'unclear'
        minutes = int(f.group(1) or 0) * 60 + int(f.group(2) or 0)
        if cold:
            minutes *= 2
        end = (h * 60 + mi + minutes) % 1440
        hour = end // 60
        if hour <= 3:
            return 'night'
        if hour <= 7:
            return 'dawn'
        if hour <= 15:
            return 'day'
        if hour <= 19:
            return 'dusk'
        return 'late'
    except Exception:
        return 'unclear'
