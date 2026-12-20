import re

OPTIONS = ('4', '5', '6', '7', '8', '9', '10')

_TIME = r"(\d{1,2}):(\d{2})(?![\d:])"


def _minutes(pair):
    hour, minute = int(pair[0]), int(pair[1])
    if hour > 23 or minute > 59:
        return None
    return hour * 60 + minute


def solve(text):
    """Paid whole hours: shift length, less 30 min if over 6 hours, rounded down, at most 10."""
    try:
        low = text.lower()
        starts = re.findall(r"clock[\s-]*in\b\D*?" + _TIME, low)
        ends = re.findall(r"clock[\s-]*out\b\D*?" + _TIME, low)
        every = re.findall(r"(?<![\d:])" + _TIME, low)
        if len(starts) != 1 or len(ends) != 1 or len(every) != 2:
            return 'unclear'
        start, end = _minutes(starts[0]), _minutes(ends[0])
        if start is None or end is None:
            return 'unclear'
        worked = end - start
        if worked < 0:
            worked += 24 * 60
        if worked > 6 * 60:
            worked -= 30
        hours = min(worked // 60, 10)
        answer = str(hours)
        return answer if answer in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
