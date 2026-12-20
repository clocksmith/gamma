import re
import math
from fractions import Fraction

_PAT = (
    r"^\s*Parcel of (\d+(?:\.\d+)?) kg, (not fragile|fragile), "
    r"sender is (not a member|a member)\s*\.?\s*$"
)

_OPTIONS = ("5", "8", "10", "11", "13", "16", "20")

# For each fee: (fragile, member, whole kg, True if any heavier parcel gives the same fee).
_COMBOS = {
    "5": ((False, True, 5, False), (True, True, 4, False)),
    "8": ((False, False, 4, False), (False, True, 8, False), (True, True, 7, False)),
    "10": ((False, False, 5, False), (False, True, 10, True), (True, True, 9, True)),
    "11": ((True, False, 4, False),),
    "13": ((True, False, 5, False),),
    "16": ((False, False, 8, False),),
    "20": ((False, False, 10, True), (True, False, 9, True)),
}


def _fee(weight, fragile, member):
    """Fee in coins, worked in the stated order."""
    fee = 2 * math.ceil(weight)           # 2 per kg, weight rounded up
    if fragile:
        fee += 3
    fee = min(fee, 20)
    if member:
        fee //= 2                         # half, rounded down
    return fee


def solve(text):
    m = re.match(_PAT, text)
    return str(_fee(Fraction(m.group(1)), m.group(2) == "fragile", m.group(3) == "a member"))


def _weight(rng, kg):
    """A weight that rounds up to kg: the whole number or one decimal below it."""
    if rng.random() < 0.4:
        return str(kg)
    tenth = rng.choice((1, 1, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 9))
    return "%d.%d" % (kg - 1, tenth)


def make(rng):
    target = rng.choice(_OPTIONS)
    fragile, member, kg, open_top = rng.choice(_COMBOS[target])
    if open_top:
        kg += rng.choice((0, 0, 0, 1, 1, 2, 3, 4))
    return "Parcel of %s kg, %s, sender is %s" % (
        _weight(rng, kg),
        "fragile" if fragile else "not fragile",
        "a member" if member else "not a member",
    )
