"""Run with Python 3 to create the holdout, or run again to verify it."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
import secrets

HERE = Path(__file__).resolve().parent


def require(condition):
    if not condition:
        raise ValueError("Holdout validation failed")


def symmetries():
    # Entries are source pixel indices for each output pixel.
    grid = [list(range(i, i + 8)) for i in range(0, 64, 8)]
    result = []
    for turn in range(4):
        if turn:
            result.append([v for row in grid for v in row])
        result.append([v for row in grid for v in reversed(row)])
        grid = [list(row) for row in zip(*grid[::-1])]
    require(len(set(map(tuple, result))) == 7)
    return result


def make_cases(master):
    rng = random.Random(int(master, 16))
    kinds = ["image", "labels"] * 48
    rng.shuffle(kinds)
    seeds = rng.sample(range(1, 2**31), len(kinds))
    choices = symmetries()
    cases = []
    for kind, seed in zip(kinds, seeds):
        if kind == "image":
            first = rng.sample(choices, 4)
        else:
            first = []
            while len(first) < 4:
                p = rng.sample(range(10), 10)
                if p not in first and all(i != j for i, j in enumerate(p)):
                    first.append(p)
        while True:
            second = rng.sample(first, 4)
            if second != first and second[0] != first[-1]:
                break
        cases.append(dict(kind=kind, seed=seed, tasks=first + second))
    return cases


def verify(cases):
    require(Counter(c["kind"] for c in cases) == {"image": 48, "labels": 48})
    require(len({c["seed"] for c in cases}) == 96)
    edges = [(i, i + d) for i in range(64) for d in (1, 8)
             if (i % 8 != 7 if d == 1 else i < 56)]
    for case in cases:
        require(set(case) == {"kind", "seed", "tasks"})
        require(type(case["seed"]) is int and 0 < case["seed"] < 2**31)
        tasks = list(map(tuple, case["tasks"]))
        require(len(tasks) == 8 and len(set(tasks)) == 4)
        require(set(tasks[:4]) == set(tasks[4:]) and tasks[:4] != tasks[4:])
        require(all(a != b for a, b in zip(tasks, tasks[1:])))
        image = case["kind"] == "image"
        identity = tuple(range(64 if image else 10))
        for p in tasks:
            require(tuple(sorted(p)) == identity and p != identity)
            if image:
                # A bijection preserving every grid edge is a square symmetry.
                for a, b in edges:
                    y, x = divmod(p[a], 8)
                    r, c = divmod(p[b], 8)
                    require(abs(y - r) + abs(x - c) == 1)
            else:
                require(all(i != j for i, j in enumerate(p)))


def save_or_check(name, payload):
    path = HERE / name
    if not path.exists():
        with path.open("xb") as f:
            f.write(payload)
    require(path.read_bytes() == payload)


def main():
    path = HERE / "seed.txt"
    if not path.exists():
        with path.open("x", encoding="ascii") as f:
            f.write(secrets.token_hex(32) + "\n")
    master = path.read_text(encoding="ascii").strip()
    require(len(master) == 64 and all(c in "0123456789abcdef" for c in master))
    cases = make_cases(master)
    verify(cases)
    payload = json.dumps(cases, separators=(",", ":")).encode("ascii") + b"\n"
    save_or_check("cases.json", payload)
    verify(json.loads((HERE / "cases.json").read_bytes()))
    manifest = "".join(
        sha256((HERE / name).read_bytes()).hexdigest() + "  " + name + "\n"
        for name in ("generate.py", "seed.txt", "cases.json")
    )
    save_or_check("SHA256SUMS", manifest.encode("ascii"))
    print(manifest, end="")


if __name__ == "__main__":
    main()
