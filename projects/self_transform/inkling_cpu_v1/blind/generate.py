"""Reproduce the frozen, unlabeled holdout for 'N even?' and 'N<500?'."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SEED = "5126a2cae3023700879a342bac8316b0e1a67d0db04a83bb89d745ae6e503218"


def rank(stage, n):
    """Seeded random ordering independent of the Python random module version."""
    return hashlib.sha256(f"{SEED}/{stage}/{n}".encode("ascii")).digest()


def generate():
    cases = []
    for even in (False, True):
        for below in (False, True):
            pool = [
                n for n in range(100, 900)
                if (n // 10) % 10 in (6, 7, 8, 9)
                and (n % 2 == 0) == even
                and (n < 500) == below
            ]
            cases.extend(sorted(pool, key=lambda n: rank("sample", n))[:12])
    return sorted(cases, key=lambda n: rank("shuffle", n))


if __name__ == "__main__":
    (ROOT / "cases.json").write_bytes((json.dumps(generate(), indent=2) + "\n").encode("ascii"))
    manifest = "".join(
        f"{hashlib.sha256((ROOT / name).read_bytes()).hexdigest()}  {name}\n"
        for name in ("generate.py", "cases.json")
    )
    (ROOT / "SHA256SUMS").write_bytes(manifest.encode("ascii"))
