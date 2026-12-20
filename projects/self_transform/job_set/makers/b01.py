import re

_ENTRY = r"^([A-Za-z]+) (\d+)( R)?$"

_TITLES = (
    ("Atlas", "Arch", "Alder", "Aspen", "Amber"),
    ("Birch", "Brook", "Bloom", "Basil", "Briar"),
    ("Comet", "Cairn", "Cliff", "Cedar", "Coral"),
    ("Dunes", "Delta", "Dawn", "Drift", "Dove"),
    ("Ember", "Elm", "Echo", "Eagle", "Ebony"),
    ("Fables", "Flint", "Frost", "Fern", "Fjord"),
    ("Grove", "Gale", "Glen", "Gorse", "Glade"),
    ("Heron", "Husk", "Hazel", "Heath", "Holly"),
    ("Iris", "Inlet", "Isle", "Ivory", "Ink"),
    ("Jade", "Jetty", "Juno", "Jasper", "Jay"),
    ("Kelp", "Knoll", "Kite", "Kiln", "Kale"),
    ("Lark", "Lotus", "Lime", "Linen", "Lynx"),
    ("Maps", "Moss", "Marsh", "Mint", "Maple"),
    ("Nook", "Nest", "Nova", "Noon", "Nettle"),
    ("Opal", "Orbit", "Oak", "Otter", "Onyx"),
    ("Poems", "Pike", "Plume", "Pearl", "Pine"),
    ("Quill", "Quay", "Quartz", "Quince"),
    ("Reef", "Ridge", "Rune", "Raven", "Rust"),
    ("Sage", "Shale", "Slate", "Spruce", "Swift"),
    ("Tides", "Thorn", "Tarn", "Tulip", "Thyme"),
    ("Umber", "Union", "Urn"),
    ("Vale", "Vine", "Vesper", "Violet"),
    ("Wren", "Wisp", "Wolf", "Willow", "Wharf"),
    ("Yarn", "Yew", "Yarrow", "Yolk"),
    ("Zest", "Zinc", "Zephyr", "Zenith"),
)


def solve(text):
    """Count books more than 7 days overdue and not on reserve."""
    count = 0
    for part in text.split(","):
        m = re.match(_ENTRY, part.strip())
        if int(m.group(2)) > 7 and m.group(3) is None:
            count += 1
    return str(count)


def _late(rng):
    r = rng.random()
    if r < 0.32:
        return 8
    if r < 0.52:
        return rng.randint(9, 10)
    if r < 0.9:
        return rng.randint(11, 25)
    return rng.randint(26, 40)


def _recent(rng):
    if rng.random() < 0.42:
        return 7
    return rng.randint(1, 6)


def make(rng):
    """One new item: six books with days overdue and an R for those on reserve."""
    target = rng.randint(0, 5)
    hits = set(rng.sample(range(6), target))
    letter = rng.randrange(len(_TITLES))
    parts = []
    for i in range(6):
        title = rng.choice(_TITLES[letter % len(_TITLES)])
        letter += 1 if rng.random() < 0.85 else 2
        if i in hits:
            days, reserve = _late(rng), False
        else:
            kind = rng.random()
            if kind < 0.45:
                days, reserve = _recent(rng), False
            elif kind < 0.8:
                days, reserve = _late(rng), True
            else:
                days, reserve = _recent(rng), True
        parts.append("%s %d%s" % (title, days, " R" if reserve else ""))
    return ", ".join(parts)
