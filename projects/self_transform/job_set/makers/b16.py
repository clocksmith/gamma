import re

_PAT = (
    r"^\s*Bought (\d+) days? ago, (sealed|opened), (has receipt|no receipt), "
    r"price (\d+), (works|faulty)\s*\.?\s*$"
)

_OPTIONS = ("refund", "credit", "swap", "deny", "repair")


def _outcome(days, opened, receipt, price, faulty):
    """Start at refund; each step that fits overrides the ones before it."""
    out = "refund"
    if days > 30:
        out = "credit"
    if opened:
        out = "swap"
    if not receipt and price > 20:
        out = "deny"
    if faulty and days < 90:
        out = "repair"
    return out


def solve(text):
    m = re.match(_PAT, text)
    return _outcome(
        int(m.group(1)),
        m.group(2) == "opened",
        m.group(3) == "has receipt",
        int(m.group(4)),
        m.group(5) == "faulty",
    )


def _days(rng):
    """Days since purchase, leaning on both day thresholds."""
    r = rng.random()
    if r < 0.14:
        return 30
    if r < 0.28:
        return 31
    if r < 0.42:
        return 89
    if r < 0.56:
        return 90
    if r < 0.72:
        return rng.randint(2, 29)
    if r < 0.86:
        return rng.randint(32, 88)
    return rng.choice((91, 95, 100, 120, 150, 180, 200, 365))


def _price(rng):
    """Price, leaning on the price threshold."""
    r = rng.random()
    if r < 0.2:
        return 20
    if r < 0.4:
        return 21
    if r < 0.6:
        return rng.randint(5, 19)
    return rng.choice((22, 25, 30, 35, 40, 45, 60, 80, 100, 150, 300))


def make(rng):
    target = rng.choice(_OPTIONS)
    while True:
        days = _days(rng)
        opened = rng.random() < 0.5
        receipt = rng.random() < 0.5
        price = _price(rng)
        faulty = rng.random() < 0.5
        if _outcome(days, opened, receipt, price, faulty) == target:
            break
    return "Bought %d days ago, %s, %s, price %d, %s" % (
        days,
        "opened" if opened else "sealed",
        "has receipt" if receipt else "no receipt",
        price,
        "faulty" if faulty else "works",
    )
