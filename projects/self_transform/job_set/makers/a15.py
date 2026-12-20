import re

OTHERS = ["Lee", "Mo", "Nia", "Oz"]
PENALTIES = [0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 3]


def _runners(text):
    found = re.findall(r"([A-Z][a-z]+) (\d+)/(\d+)", text)
    return [(name, int(sec), int(pen)) for name, sec, pen in found]


def _place(runners, who):
    keys = {}
    for name, sec, pen in runners:
        keys[name] = (sec + 5 * pen, pen)
    mine = keys[who]
    ahead = 0
    for name in keys:
        if name != who and keys[name] < mine:
            ahead += 1
    return 1 + ahead


def solve(text):
    return str(_place(_runners(text), "Kim"))


def make(rng):
    target = rng.randint(1, 5)
    want_tie = rng.random() < 0.55
    while True:
        base = rng.randint(55, 85)
        names = list(OTHERS)
        names.insert(rng.randint(0, 4), "Kim")
        adj = {}
        pen = {}
        for name in names:
            adj[name] = base + rng.randint(0, 6)
            pen[name] = rng.choice(PENALTIES)
        if want_tie:
            adj[rng.choice(OTHERS)] = adj["Kim"]
        keys = set((adj[name], pen[name]) for name in names)
        if len(keys) != len(names):
            continue
        runners = [(name, adj[name] - 5 * pen[name], pen[name]) for name in names]
        if _place(runners, "Kim") != target:
            continue
        return ", ".join("%s %d/%d" % r for r in runners)
