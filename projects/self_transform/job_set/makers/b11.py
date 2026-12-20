import re

SKIPPED = 12 * 60 + 10
# Answer weights: 35 and 55 each come from one arrival time only.
WEIGHTED = [("0", 4), ("5", 4), ("10", 4), ("15", 4), ("20", 4), ("25", 4),
            ("35", 3), ("55", 3)]


def _wait(arrive):
    ready = arrive + 5
    t = ready
    while True:
        if t % 60 in (10, 40) and t % 1440 != SKIPPED:
            return t - ready
        t += 1


def solve(text):
    m = re.search(r"(\d\d):(\d\d)", text)
    return str(_wait(int(m.group(1)) * 60 + int(m.group(2))))


def _pick(rng, pairs):
    total = sum(w for _, w in pairs)
    r = rng.random() * total
    for value, w in pairs:
        r -= w
        if r < 0:
            return value
    return pairs[-1][0]


def make(rng):
    answer = _pick(rng, WEIGHTED)
    pairs = []
    for arrive in range(6 * 60, 20 * 60, 5):
        if str(_wait(arrive)) != answer:
            continue
        near = 11 * 60 <= arrive <= 12 * 60 + 40
        pairs.append((arrive, 3 if near else 1))
    arrive = _pick(rng, pairs)
    return "Crew arrives at %02d:%02d" % (arrive // 60, arrive % 60)
