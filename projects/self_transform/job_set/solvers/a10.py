import re
import math
from fractions import Fraction

OPTIONS = ('0', '12', '13', '16', '17', '18', '23')


def solve(text):
    """Hour (24-hour clock) at which the rest ends: 20 min per 500 g, then 15 min rest."""
    try:
        weights = re.findall(r"(\d+(?:\.\d+)?)\s*(kg|g)\b", text, flags=re.IGNORECASE)
        times = re.findall(r"(?<![\d:])(\d{1,2}):(\d{2})(?![\d:])", text)
        if len(weights) != 1 or len(times) != 1:
            return 'unclear'
        grams = Fraction(weights[0][0])
        if weights[0][1].lower() == 'kg':
            grams *= 1000
        hour, minute = int(times[0][0]), int(times[0][1])
        if hour > 23 or minute > 59:
            return 'unclear'
        cook = grams * 20 / 500
        end = hour * 60 + minute + cook + 15
        answer = str((math.floor(end) // 60) % 24)
        return answer if answer in OPTIONS else 'unclear'
    except Exception:
        return 'unclear'
