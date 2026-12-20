import re

_TEXT = (
    r"(Hand|Power) tool, (ordinary|trade) member, "
    r"(not reserved|reserved by someone else), unpaid fees (\d+) coins"
)

# (tool, member, reserved) combinations for each result when fees are 5 or less.
_COMBOS = {
    "7": (("Power", "ordinary", False), ("Power", "ordinary", True)),
    "10": (
        ("Hand", "ordinary", True),
        ("Hand", "trade", True),
        ("Power", "trade", True),
    ),
    "14": (("Power", "trade", False),),
    "21": (("Hand", "ordinary", False),),
    "42": (("Hand", "trade", False),),
}

_ALL = (
    ("Hand", "ordinary", False),
    ("Hand", "ordinary", True),
    ("Hand", "trade", False),
    ("Hand", "trade", True),
    ("Power", "ordinary", False),
    ("Power", "ordinary", True),
    ("Power", "trade", False),
    ("Power", "trade", True),
)


def solve(text):
    """Hire days after the four steps, applied in the stated order."""
    m = re.search(_TEXT, text)
    tool, member, reserved, fees = m.group(1), m.group(2), m.group(3), int(m.group(4))
    days = 21
    if tool == "Power":
        days = 7
    if member == "trade":
        days *= 2
    if reserved == "reserved by someone else" and days > 10:
        days = 10
    if fees > 5:
        days = 0
    return str(days)


def make(rng):
    """One new item: tool kind, membership, reservation and unpaid fees."""
    target = rng.choice(("0", "7", "10", "14", "21", "42"))
    r = rng.random()
    if target == "0":
        tool, member, reserved = rng.choice(_ALL)
        if r < 0.45:
            fees = 6
        elif r < 0.7:
            fees = rng.randint(7, 9)
        else:
            fees = rng.randint(10, 20)
    else:
        tool, member, reserved = rng.choice(_COMBOS[target])
        if r < 0.35:
            fees = 5
        elif r < 0.65:
            fees = 0
        else:
            fees = rng.randint(2, 4)
    return "%s tool, %s member, %s, unpaid fees %d coins" % (
        tool,
        member,
        "reserved by someone else" if reserved else "not reserved",
        fees,
    )
