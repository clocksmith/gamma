import re

_ENTRY = r"([A-Za-z]+) (\d+)/(\d+)"

_NAMES = (
    ("Abe", "Ada", "Alf", "Amy", "Art"),
    ("Bea", "Ben", "Bev", "Bo", "Bud"),
    ("Cal", "Cam", "Cy", "Cleo"),
    ("Dan", "Dex", "Dot", "Dee"),
    ("Edd", "Eli", "Eve", "Enid"),
    ("Fay", "Flo", "Fox", "Finn"),
    ("Gia", "Gil", "Gus", "Gwen"),
    ("Hal", "Hank", "Hugh", "Hope"),
    ("Ian", "Ira", "Ivy", "Ike"),
    ("Jan", "Jon", "Joy", "Jed"),
    ("Kai", "Ken", "Kit", "Kay"),
    ("Lia", "Lou", "Lex", "Lyn"),
    ("Mae", "Max", "Meg", "Moe"),
    ("Nan", "Ned", "Nia", "Noel"),
    ("Oda", "Ola", "Otis", "Owen"),
    ("Pam", "Pat", "Pia", "Pip"),
    ("Quin",),
    ("Ray", "Rex", "Rob", "Rae"),
    ("Sam", "Sue", "Sid", "Sal"),
    ("Tom", "Tess", "Ted", "Tia"),
    ("Uma", "Una", "Uri", "Ugo"),
    ("Val", "Vic", "Vera", "Van"),
    ("Wes", "Wyn", "Walt", "Win"),
    ("Xan", "Xia"),
    ("Yul", "Yan", "Yves"),
    ("Zed", "Zoe", "Zak"),
)


def solve(text):
    """Count patients aged 65 or more who have waited more than 30 minutes."""
    count = 0
    for _name, age, minutes in re.findall(_ENTRY, text):
        if int(age) >= 65 and int(minutes) > 30:
            count += 1
    return str(count)


def _old(rng):
    r = rng.random()
    if r < 0.35:
        return 65
    if r < 0.55:
        return rng.randint(66, 69)
    return rng.randint(70, 99)


def _young(rng):
    r = rng.random()
    if r < 0.45:
        return 64
    if r < 0.65:
        return rng.randint(55, 63)
    return rng.randint(19, 54)


def _long(rng):
    r = rng.random()
    if r < 0.35:
        return 31
    if r < 0.55:
        return rng.randint(32, 36)
    return rng.randint(37, 99)


def _short(rng):
    r = rng.random()
    if r < 0.45:
        return 30
    if r < 0.6:
        return rng.randint(25, 29)
    return rng.randint(5, 24)


def make(rng):
    """One new item: five patients as name age/minutes waited."""
    target = rng.randint(0, 5)
    hits = set(rng.sample(range(5), target))
    letter = rng.randrange(26)
    parts = []
    for i in range(5):
        name = rng.choice(_NAMES[letter % 26])
        letter += 1 if rng.random() < 0.85 else 2
        if i in hits:
            age, minutes = _old(rng), _long(rng)
        else:
            kind = rng.random()
            if kind < 0.4:
                age, minutes = _old(rng), _short(rng)
            elif kind < 0.8:
                age, minutes = _young(rng), _long(rng)
            else:
                age, minutes = _young(rng), _short(rng)
        parts.append("%s %d/%d" % (name, age, minutes))
    return ", ".join(parts)
