import re


def solve(text):
    body = text.split(":", 1)[1] if ":" in text else text
    count = 0
    for token in body.split():
        m = re.fullmatch(r"([A-Z])(\d+)(h?)", token.strip(",.;"))
        if not m:
            continue
        zone, kg, hold = m.group(1), int(m.group(2)), m.group(3)
        if zone in ("N", "E") and kg > 20 and not hold:
            count += 1
    return str(count)


def _over(rng):
    r = rng.random()
    if r < 0.4:
        return rng.choice((21, 21, 22, 23))
    if r < 0.9:
        return rng.randint(24, 60)
    return rng.randint(61, 99)


def _under(rng):
    if rng.random() < 0.55:
        return rng.choice((20, 20, 20, 19, 18))
    return rng.randint(8, 17)


def _miss(rng):
    r = rng.random()
    if r < 0.35:
        return rng.choice("NE") + str(_under(rng))
    if r < 0.55:
        return rng.choice("NE") + str(_over(rng)) + "h"
    if r < 0.60:
        return rng.choice("NE") + str(_under(rng)) + "h"
    if r < 0.90:
        return rng.choice("SW") + str(_over(rng))
    if r < 0.95:
        return rng.choice("SW") + str(_under(rng))
    return rng.choice("SW") + str(_over(rng)) + "h"


def make(rng):
    target = rng.randrange(5)
    while True:
        parcels = [rng.choice("NE") + str(_over(rng)) for _ in range(target)]
        parcels += [_miss(rng) for _ in range(6 - target)]
        holds = sum(1 for p in parcels if p.endswith("h"))
        others = sum(1 for p in parcels if p[0] in "SW")
        if holds > 2 or others < 1 or others > 4:
            continue
        rng.shuffle(parcels)
        return "Parcels: " + " ".join(parcels)
