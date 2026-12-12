"""Create once, then reproduce and verify a private user stream. Run with python3 freeze.py."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import hmac
import json
import secrets
import struct

BASE = Path(__file__).resolve().parent
SOURCE = BASE.parent / "ml-100k.zip"
SEED = BASE / "seed.bin"
EVENTS = BASE / "events.json"
LOCK = BASE / "freeze.json"

def require(ok):
    if not ok:
        raise ValueError("Holdout consistency check failed")

def encode(x):
    return (json.dumps(x, separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")

def digest(data):
    return sha256(data).hexdigest()

def write_once(path, data):
    if not path.exists():
        with path.open("xb") as out:
            out.write(data)
        path.chmod(0o400)
    require(path.read_bytes() == data)

def load():
    with ZipFile(SOURCE) as f:
        raw = f.read("ml-100k/u.data")
    data = {}
    rows = raw.splitlines()
    require(len(rows) == 100000)
    for line in rows:
        user, item, rating, _ = map(int, line.split())
        require(1 <= user <= 943 and 1 <= item <= 1682 and 1 <= rating <= 5)
        ratings = data.setdefault(user, {})
        require(item - 1 not in ratings)
        ratings[item - 1] = float(rating)
    require(set(data) == set(range(1, 944)))
    return {u: data[u] for u in range(301, 944)}, digest(raw)

def generate(data, seed):
    # Distinct domain prefixes separate the stream order from each user's item order.
    def shuffled(domain, values):
        keys = {v: hmac.digest(seed, domain + struct.pack(">I", v), "sha256") for v in values}
        require(len(set(keys.values())) == len(values))
        return sorted(values, key=keys.__getitem__)

    events = []
    for u in shuffled(b"users", data):
        items = shuffled(b"items" + struct.pack(">I", u), data[u])
        events.append(dict(user=u, items=items, y=[data[u][i] for i in items]))
    return events

def validate(events, data):
    require(len(events) == 643 and {e["user"] for e in events} == set(data))
    cases, answers = [], []
    for event in events:
        require(set(event) == {"user", "items", "y"})
        u, items, y = event["user"], event["items"], event["y"]
        require(type(u) is int and u > 300)
        require(len(items) == len(y) == len(set(items)) == len(data[u]) > 15)
        require(all(type(i) is int and 0 <= i < 1682 for i in items))
        require(all(type(r) is float and 1 <= r <= 5 for r in y))
        require(dict(zip(items, y)) == data[u])
        queries = items[15:]
        require(set(items[:5]) < set(items[:15]) and not set(items[:15]).intersection(queries))
        require(set(queries) == set(data[u]).difference(items[:15]))
        for k in (5, 15):
            cases.append([u, k, items[:k], y[:k], queries])
            answers.append([u, k, queries, y[15:]])
    return digest(encode(cases)), digest(encode(answers))

def main():
    data, source_hash = load()
    if not SEED.exists():
        require(not EVENTS.exists() and not LOCK.exists())
        write_once(SEED, secrets.token_bytes(32))
    seed = SEED.read_bytes()
    require(len(seed) == 32)
    events = generate(data, seed)
    cases, answers = validate(events, data)
    payload = encode(events)
    write_once(EVENTS, payload)
    require(validate(json.loads(EVENTS.read_bytes()), data) == (cases, answers))
    freeze = dict(source=source_hash, generator=digest(Path(__file__).read_bytes()),
                  seed_commitment=digest(seed), events=digest(payload), cases=cases, answers=answers)
    write_once(LOCK, encode(freeze))
    for name in ("events", "cases", "answers"):
        print(name, freeze[name])
    print("freeze", digest(LOCK.read_bytes()))

if __name__ == "__main__":
    main()
