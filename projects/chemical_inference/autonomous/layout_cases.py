"""Document occupancy screen. Public development inputs, never a blind gate.

Take disjoint 8-line chunks at three fixed column offsets. A space or a
cell beyond end of line is 0. Other characters count as 1. Train only on
Python and evaluate only on JS and Markdown. Do not select by ink density,
difficulty, or solver outcome. The two masks on each crop are paired.
"""

from collections import Counter
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TRAIN = ("bounds.py", "dynamics.py", "pilot.py", "population.py", "predictions.py")
EVAL = {"javascript": ("capture.mjs",), "markdown": ("decision.md", "population_notes.md")}
MASKS = ((2, 6, 3, 4), (1, 4, 5, 8))


def crops(filename):
    rows = (ROOT / filename).read_text(encoding="utf-8").expandtabs(4).splitlines()
    for top in range(0, len(rows) - 7, 8):
        for left in (0, 16, 32):
            yield "".join(
                "0" if cell.isspace() else "1"
                for row in rows[top:top + 8]
                for cell in row[left:left + 16].ljust(16)
            )


def training():
    return [crop for name in TRAIN for crop in crops(name)]


def evaluation():
    cases = []
    for family, files in EVAL.items():
        for filename in files:
            for truth in crops(filename):
                for top, left, height, width in MASKS:
                    obs = list(truth)
                    for y in range(top, top + height):
                        start = y * 16 + left
                        obs[start:start + width] = "?" * width
                    cases.append((family, "".join(obs), truth))
    return cases


def digest():
    payload = json.dumps([training(), evaluation()], separators=(",", ":"))
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


if __name__ == "__main__":
    print("train", len(training()), "eval", Counter(f for f, _, _ in evaluation()))
    print("sha256", digest())
