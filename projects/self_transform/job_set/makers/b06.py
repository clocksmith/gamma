import re

_NAMES = ("Amy", "Dan", "Kim", "Ned", "Ray", "Sue")


def _run(queue, events):
    """Apply events to a copy of queue; None if a cut meets an empty queue."""
    line = list(queue)
    for kind, who in events:
        if kind == "in":
            line.append(who)
        elif kind == "vip":
            line.insert(0, who)
        else:
            if not line:
                return None
            line.pop(0)
    return line


def solve(text):
    m = re.match(r"\s*Queue:\s*(.*?)\.\s*Events:\s*(.*?)\.?\s*$", text)
    queue = [n.strip() for n in m.group(1).split(",") if n.strip()]
    events = []
    for part in m.group(2).split(","):
        words = part.split()
        if not words:
            continue
        events.append((words[0], words[1] if len(words) > 1 else None))
    line = _run(queue, events)
    return line[0] if line else ""


def make(rng):
    target = rng.choice(_NAMES)
    while True:
        size = rng.choice((1, 2, 2, 2, 3, 3))
        length = rng.choice((4, 5, 5, 5, 6, 6))
        arrivals = rng.choice((2, 3))
        kinds = ["cut"] * (length - arrivals)
        kinds += [rng.choice(("in", "in", "in", "vip", "vip")) for _ in range(arrivals)]
        rng.shuffle(kinds)
        if kinds[-1] == "vip":
            continue
        queue = list(range(size))
        events = []
        person = size
        for kind in kinds:
            if kind == "cut":
                events.append((kind, None))
            else:
                events.append((kind, person))
                person += 1
        line = _run(queue, events)
        if not line:
            continue
        others = [n for n in _NAMES if n != target]
        rng.shuffle(others)
        names = {}
        for who in range(person):
            names[who] = target if who == line[0] else others.pop()
        words = []
        for kind, who in events:
            words.append(kind if who is None else "%s %s" % (kind, names[who]))
        return "Queue: %s. Events: %s" % (
            ", ".join(names[who] for who in queue),
            ", ".join(words),
        )
