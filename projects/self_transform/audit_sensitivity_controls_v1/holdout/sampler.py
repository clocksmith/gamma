import hashlib
import itertools
import json
import math
from pathlib import Path


def main():
    seed = bytes.fromhex(Path("seed.hex").read_text())
    counter = itertools.count()

    def uniform():
        digest = hashlib.sha256(seed + next(counter).to_bytes(8, "big")).digest()
        return (int.from_bytes(digest[:6], "big") + 0.5) / (2 ** 48)

    cases = []
    for family in ("diagonal", "rotated"):
        for index in range(1, 13):
            low = 1.0 + 0.5 * uniform()
            high = 3.0 + uniform()
            a, b, d = low, 0.0, high
            if family == "rotated":
                while True:
                    angle = math.tau * uniform()
                    c, s = math.cos(angle), math.sin(angle)
                    b = (low - high) * s * c
                    if abs(b) >= 0.1:
                        break
                a, d = low*c*c + high*s*s, low*s*s + high*c*c
            center = [8.0 * uniform() - 4.0 for _ in range(2)]
            radius = 1.0 + 3.0 * uniform()
            direction = math.tau * uniform()
            start = [center[0] + radius * math.cos(direction),
                     center[1] + radius * math.sin(direction)]
            cases.append(dict(id=f"{family}-{index:02d}", family=family,
                              hessian=[[a, b], [b, d]], center=center, start=start))
    with Path("cases.json").open("x") as output:
        output.write(json.dumps({"schema": 1, "cases": cases}, indent=2) + "\n")


if __name__ == "__main__":
    main()
