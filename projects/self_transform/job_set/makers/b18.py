import re

_CUTOFF = 18 * 60

# (child, pain over 6, has a referral, arrives after 18:00) for each queue
_CASES = {
    "Main": ((False, False, False, False),),
    "Kids": (
        (True, False, False, False),
        (True, False, True, False),
        (True, False, True, True),
    ),
    "Fast": (
        (False, True, False, False),
        (True, True, False, False),
        (True, True, True, False),
        (True, True, True, True),
    ),
    "Desk": (
        (False, False, True, False),
        (False, False, True, True),
        (False, True, True, False),
        (False, True, True, True),
    ),
    "Late": (
        (False, False, False, True),
        (False, True, False, True),
        (True, False, False, True),
        (True, True, False, True),
    ),
}
_QUEUES = ("Main", "Kids", "Fast", "Desk", "Late")


def solve(text):
    m = re.search(
        r"(Adult|Child), pain score (\d+), (no referral|has a referral), "
        r"arrives (\d{1,2}):(\d{2})",
        text,
    )
    child = m.group(1) == "Child"
    pain = int(m.group(2))
    referral = m.group(3) == "has a referral"
    arrives = int(m.group(4)) * 60 + int(m.group(5))
    queue = "Main"
    if child:
        queue = "Kids"
    if pain > 6:
        queue = "Fast"
    if referral and not child:
        queue = "Desk"
    if arrives > _CUTOFF and not referral:
        queue = "Late"
    return queue


def _minute(rng):
    if rng.random() < 0.6:
        return rng.choice((0, 0, 15, 30, 30, 45))
    return rng.randrange(0, 60, 5)


def _arrival(rng, late):
    if late:
        if rng.random() < 0.35:
            return _CUTOFF + rng.choice((1, 1, 1, 2, 5, 10, 15))
        return max(_CUTOFF + 5, rng.randint(18, 22) * 60 + _minute(rng))
    if rng.random() < 0.35:
        return _CUTOFF - rng.choice((0, 0, 0, 1, 1, 5, 10, 15))
    return rng.randint(7, 17) * 60 + _minute(rng)


def make(rng):
    queue = rng.choice(_QUEUES)
    child, high, referral, late = rng.choice(_CASES[queue])
    if high:
        pain = 7 if rng.random() < 0.4 else rng.randint(8, 10)
    else:
        pain = 6 if rng.random() < 0.35 else rng.randint(1, 5)
    arrives = _arrival(rng, late)
    return "%s, pain score %d, %s, arrives %02d:%02d" % (
        "Child" if child else "Adult",
        pain,
        "has a referral" if referral else "no referral",
        arrives // 60,
        arrives % 60,
    )
