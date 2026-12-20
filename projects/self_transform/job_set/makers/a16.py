import re

_PAT = (
    r"^\s*(Receipt shown|No receipt), price (\d+), (faulty|working), "
    r"(opened|sealed), bought (\d+) days? ago\s*\.?\s*$"
)


def _outcome(receipt, price, faulty, opened, days):
    """First rule that applies, in the stated order."""
    if not receipt:
        return "deny"
    if price < 10:
        return "refund"
    if faulty:
        return "repair"
    if opened:
        return "swap"
    if days > 30:
        return "credit"
    return "refund"


def solve(text):
    m = re.match(_PAT, text)
    return _outcome(
        m.group(1) == "Receipt shown",
        int(m.group(2)),
        m.group(3) == "faulty",
        m.group(4) == "opened",
        int(m.group(5)),
    )


def _low_price(rng):
    """A price under 10."""
    return 9 if rng.random() < 0.45 else rng.randint(3, 8)


def _high_price(rng):
    """A price of 10 or more."""
    r = rng.random()
    if r < 0.3:
        return 10
    if r < 0.4:
        return rng.choice((11, 12))
    return rng.choice((15, 18, 20, 25, 30, 35, 40, 45, 50, 60, 75, 80, 95, 120, 150))


def _recent(rng):
    """Bought 30 days ago or less."""
    r = rng.random()
    if r < 0.35:
        return 30
    if r < 0.45:
        return 29
    return rng.randint(2, 28)


def _old(rng):
    """Bought over 30 days ago."""
    r = rng.random()
    if r < 0.35:
        return 31
    if r < 0.45:
        return rng.choice((32, 33, 35))
    return rng.choice((38, 40, 45, 50, 60, 75, 90, 100, 120))


def _any_days(rng):
    return _old(rng) if rng.random() < 0.5 else _recent(rng)


def make(rng):
    r = rng.random()
    if r < 0.16:                          # no receipt
        receipt = False
        price = _low_price(rng) if rng.random() < 0.3 else _high_price(rng)
        faulty = rng.random() < 0.5
        opened = rng.random() < 0.5
        days = _any_days(rng)
    elif r < 0.30:                        # cheap item, later rules tempting
        receipt = True
        price = _low_price(rng)
        faulty = rng.random() < 0.6
        opened = rng.random() < 0.5
        days = _any_days(rng)
    elif r < 0.48:                        # faulty
        receipt = True
        price = _high_price(rng)
        faulty = True
        opened = rng.random() < 0.5
        days = _any_days(rng)
    elif r < 0.66:                        # opened
        receipt = True
        price = _high_price(rng)
        faulty = False
        opened = True
        days = _any_days(rng)
    elif r < 0.84:                        # old purchase
        receipt = True
        price = _high_price(rng)
        faulty = False
        opened = False
        days = _old(rng)
    else:                                 # nothing applies
        receipt = True
        price = _high_price(rng)
        faulty = False
        opened = False
        days = _recent(rng)
    return "%s, price %d, %s, %s, bought %d days ago." % (
        "Receipt shown" if receipt else "No receipt",
        price,
        "faulty" if faulty else "working",
        "opened" if opened else "sealed",
        days,
    )
