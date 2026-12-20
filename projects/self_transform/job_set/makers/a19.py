import re

FINALS = [0, 2, 4, 5, 7, 9]


def _run(start, events):
    stock = start
    for e in events:
        if e > 0:
            stock += e
        elif -e <= stock:
            stock += e
    return stock


def solve(text):
    m = re.match(r"Start (\d+)\. Events: (.*)", text)
    events = [int(x) for x in re.findall(r"[+-]\d+", m.group(2))]
    return str(_run(int(m.group(1)), events))


def _draw(rng):
    start = rng.randint(0, 12) if rng.random() < 0.65 else rng.randint(13, 30)
    count = 3 if rng.random() < 0.12 else 4
    stock = start
    events = []
    refused = 0
    for _ in range(count):
        if rng.random() < 0.36:
            n = rng.randint(1, 11)
            events.append(n)
            stock += n
            continue
        r = rng.random()
        if r < 0.25 and stock > 0:
            n = stock
        elif r < 0.50:
            n = stock + rng.randint(1, 3)
        elif r < 0.58:
            n = stock + rng.randint(4, 7)
        elif stock > 0:
            n = rng.randint(1, stock)
        else:
            n = rng.randint(1, 6)
        if n > 19:
            n = rng.randint(1, min(stock, 18))
        events.append(-n)
        if n > stock:
            refused += 1
        else:
            stock -= n
    return start, events, refused, stock


def make(rng):
    target = rng.choice(FINALS)
    need_refusal = rng.random() < 0.7
    while True:
        start, events, refused, stock = _draw(rng)
        if stock != target:
            continue
        if need_refusal and refused == 0:
            continue
        if min(events) > 0 or max(events) < 0:
            continue
        return "Start %d. Events: %s." % (
            start, ", ".join("%+d" % e for e in events))
