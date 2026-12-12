"""Generate a fixed holdout from the upstream test splits and exclusions.

To reproduce, copy this script and seed.bin into a clean sibling directory
with the same upstream inputs. Existing results are never overwritten.
"""
import hashlib
import json
import os
from pathlib import Path
import random
import re
import unicodedata

ROOT = Path(__file__).resolve().parent
LANGS = ("en", "de", "es")
ALPHABET = " abcdefghijklmnopqrstuvwxyz"
INDEX = {char: i for i, char in enumerate(ALPHABET)}
PREFIX = "# text = "
COUNT = 384
BLOCK = 12
SEED = ROOT / "seed.bin"
CASES = ROOT / "cases.json"
MANIFEST = ROOT / "SHA256SUMS"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def normalize(text):
    folded = unicodedata.normalize("NFKD", text.casefold())
    bare = "".join(c for c in folded if not unicodedata.combining(c))
    return re.sub("[^a-z]+", " ", bare).strip()


def candidates(language, seen):
    with (ROOT.parent / "corpus" / (language + "-test")).open(encoding="utf-8") as source:
        for line in source:
            if not line.startswith(PREFIX):
                continue
            text = normalize(line[len(PREFIX):])
            key = digest(text.encode("ascii"))
            if len(text) >= 40 and key not in seen:
                seen.add(key)
                yield key, text


def encode(key, text):
    ids = [INDEX[c] for c in " " + text + " "]
    return dict(id=key, x=[27*i + j for i, j in zip(ids, ids[1:-1])], y=ids[2:])


def generate(rng, excluded):
    seen = set(excluded)
    data = {}
    for language in LANGS:
        pool = list(candidates(language, seen))
        selected = sorted(rng.sample(range(len(pool)), COUNT))
        data[language] = [encode(*pool[i]) for i in selected]
        print(language, "eligible", len(pool), "selected", len(selected))
    return data


def validate(data, excluded):
    assert tuple(data) == LANGS and COUNT % BLOCK == 0
    seen = set()
    for language, rows in data.items():
        assert len(rows) == COUNT
        expected_order = []
        for row in rows:
            assert set(row) == {"x", "y", "id"}
            key, x, y = row["id"], row["x"], row["y"]
            assert key not in excluded and key not in seen
            seen.add(key)
            expected_order.append(key)
            assert len(x) == len(y) >= 40
            assert all(0 <= k < 27 for k in y)
            assert 0 < x[0] < 27 and y[-1] == 0
            assert all(b == (a % 27)*27 + c for a, b, c in zip(x, x[1:], y))
            text = "".join(ALPHABET[i] for i in [x[0]] + y[:-1])
            assert normalize(text) == text and digest(text.encode("ascii")) == key
        selected = set(expected_order)
        assert [k for k, _ in candidates(language, set()) if k in selected] == expected_order
        print(language, "validated blocks", len(rows)//BLOCK, "trigrams", sum(len(row["y"]) for row in rows))
    print("unique", len(seen), "excluded overlap", len(seen & excluded))


def main():
    os.umask(0o077)
    if CASES.exists() or MANIFEST.exists():
        raise SystemExit("Output exists")
    lines = (ROOT.parent / "excluded.txt").read_text(encoding="ascii").splitlines()
    if not lines or any(not re.fullmatch("[0-9a-fA-F]{64}", line) for line in lines):
        raise SystemExit("Invalid exclusion list")
    excluded = {line.lower() for line in lines}
    if not SEED.exists():
        with SEED.open("xb") as file:
            file.write(os.urandom(32))
    seed = SEED.read_bytes()
    assert len(seed) == 32
    data = generate(random.Random(int.from_bytes(seed, "big")), excluded)
    payload = (json.dumps(data, separators=(",", ":")) + "\n").encode("ascii")
    validate(json.loads(payload), excluded)
    with CASES.open("xb") as file:
        file.write(payload)
    assert CASES.read_bytes() == payload
    with MANIFEST.open("x", encoding="ascii") as manifest:
        for path in (SEED, Path(__file__).resolve(), CASES):
            print(digest(path.read_bytes()), "  ", path.name, sep="", file=manifest)
    print(MANIFEST.read_text(encoding="ascii"), end="")


if __name__ == "__main__":
    main()
