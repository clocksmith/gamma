"""Independent v2 codec for small synthetic controls only."""

from pathlib import Path
import sys, json
import numpy as np

sys.path.insert(
    0, str(Path(__file__).resolve().parent.parent / "inkling_activation_ridge_v1")
)
import ridge as r
import test_ridge as v1


def atoms(d):
    m, n = d.shape
    assert r.extent(m) == m and r.extent(n) == n
    # Matching pursuit on the union of two normalized bases.
    found = {}
    rem = d.astype(float).copy()
    for _ in range(72):
        i, j = map(int, np.unravel_index(np.argmax(abs(rem)), rem.shape))
        coeff = r.walsh(r.walsh(rem).T).T / (m * n)
        a, b = map(int, np.unravel_index(np.argmax(abs(coeff)), rem.shape))
        if abs(rem[i, j]) >= abs(coeff[a, b]) * np.sqrt(m * n):
            key = (32768 + i, j)
            v = int(round(rem[i, j]))
            rem[i, j] -= v
        else:
            key = (a, b)
            v = int(round(coeff[a, b] * 256))
            rem -= next(r.tiles((m, n), [(a, b, v)]))[1]
        if not v:
            break
        found[key] = found.get(key, 0) + v
        if np.max(abs(rem)) < 0.5:
            break
    return [(i, j, v) for (i, j), v in sorted(found.items()) if v]


def encode(model, terms):
    tag = r.HEADER.pack(b"HY02", 0, len(terms), *model.q.shape, model.base)
    body = tag + b"".join(r.ATOM.pack(*term) for term in terms)
    return body + r.sha256(body).digest()


def decode(model, p):
    assert r.sha256(p[:-32]).digest() == p[-32:] and len(p) <= 512
    magic, site, count, m, n, h = r.HEADER.unpack_from(p)
    assert (magic, site, m, n, h) == (
        b"HY02",
        0,
        *model.q.shape,
        model.base,
    ) and count <= 72
    assert len(p) == 74 + 6 * count
    d = np.zeros((m, n), np.int32)
    for i, j, v in r.ATOM.iter_unpack(p[42:-32]):
        if i & 32768:
            d[i & 32767, j] += v
        else:
            d += next(r.tiles((m, n), [(i, j, v)]))[1]
    assert abs(d).max() <= 2048
    return d


def evaluate(w, d, support, query):
    model = r.Lattice(w)
    terms = atoms(d)

    def trial(p, point):
        change = decode(model, p)
        model.q[:] = model.q.astype(np.int32) + change
        try:
            return float(point(model.q * model.scale[:, None]))
        finally:
            model.q[:] = model.q.astype(np.int32) - decode(model, p)
            model.check()

    pos = encode(model, terms)
    neg = encode(model, [(i, j, -v) for i, j, v in terms])
    signs = [trial(p, support) for p in (pos, neg)]
    packet = [pos, neg][int(signs[1] > signs[0])]
    return dict(
        support=signs,
        query=trial(packet, query),
        bytes=len(packet),
        base=model.base.hex(),
        restored=r.digest(model.q, model.scale).hex(),
    )


def replay():
    old = {}
    result = {}
    for name, n in [("sparse", 16), ("reversed", 8)]:
        old[name] = (v1.sparse_case() if n == 16 else v1.fixture(-1))[1]["packet"][
            "margin"
        ]
        w = np.zeros((n, n))
        w[:, -1] = 16384
        x = np.eye(n)[0] if n == 16 else np.r_[np.ones(7), 0]
        keys = np.tile(x, (3, 1))
        dirs = np.tile(np.eye(n)[0], (3, 1))
        l, k = r.ridge(keys, dirs, np.ones(n))

        def margin(weights):
            return weights[0, 0] - 60 if n == 16 else -weights[0] @ x - 5

        result[name] = evaluate(w, l.T @ k, margin, margin)
        result[name]["old"] = old[name]
    return result


def fresh(seed):
    rng = np.random.default_rng(seed)
    results = []
    for typ in ["sparse", "dense", "mixed"]:
        for i in range(16):
            w = rng.normal(size=(16, 16))
            d = np.zeros_like(w)
            if typ != "sparse":
                a, b = rng.integers(0, 16, size=2)
                d += next(r.tiles((16, 16), [(a, b, 256 * int(rng.integers(2, 8)))]))[1]
            if typ != "dense":
                d.flat[rng.choice(256, 4, replace=False)] += rng.integers(
                    25, 60, size=4
                )
            sign = rng.choice([-1, 1])
            direction = d * r.quantize(w)[1][:, None]

            def probe():
                x = rng.normal(size=16)
                y = direction @ x
                return lambda v: sign * ((v - w) @ x) @ y / (y @ y) - 0.5

            a, b = probe(), probe()
            row = evaluate(w, d, a, b)
            results.append(dict(kind=typ, **row))
    return results


if __name__ == "__main__":
    print(json.dumps(dict(original=replay(), fresh=fresh(int(sys.argv[1]))), indent=2))
