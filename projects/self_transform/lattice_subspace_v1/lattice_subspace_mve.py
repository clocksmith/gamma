"""Run with python3 -B lattice_subspace_mve.py HAR_ZIP NEW_OUTPUT_DIRECTORY."""

import os

for key in (
    "VECLIB_MAXIMUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[key] = "1"
import hashlib, io, json, platform, struct, sys, time, zipfile
from pathlib import Path
import numpy as np
import scipy
from scipy.special import softmax, log_softmax
from scipy.stats import binomtest, spearmanr
from scipy.spatial.transform import Rotation
from scipy.linalg import hadamard

OLD = Path(__file__).resolve().parents[1] / "activity_programs_v1/validation"


def sha(x):
    return hashlib.sha256(x).hexdigest()


def save(p, d):
    with p.open("x") as f:
        json.dump(d, f, indent=2, allow_nan=False)
        f.write("\n")


def sign(x):
    a = np.array(x)
    n = int((a != 0).sum())
    return (
        float(binomtest(int((a > 0).sum()), n, 0.5, alternative="greater").pvalue)
        if n
        else 1.0
    )


def holm(p):
    out = {}
    prev = 0
    for i, k in enumerate(sorted(p, key=p.get)):
        prev = max(prev, min(1, p[k] * (len(p) - i)))
        out[k] = prev
    return out


def q16(w):
    w = w.astype("f4")
    s = np.max(abs(w), 1, keepdims=True) / np.float32(16384)
    s[s == 0] = 1
    return np.rint(w / s).astype("<i2"), s


def walsh(rng, n, r):
    size = 1 << (n - 1).bit_length()
    # H D e1 would randomize only one sign. D H e_j randomizes rows.
    h = hadamard(size, dtype=np.int8)
    col = rng.choice(size, r, replace=r > size)
    return (h[:n, col] * rng.choice([-1, 1], (n, 1))).astype(float)


def packet(seed, offset, coef):
    return struct.pack("<4sIBB16b", b"W16A", seed, offset, 16, *coef)


def basis(seed, n):
    rng = np.random.default_rng(seed)
    v = walsh(rng, n, 16)
    pairs = np.array([[1, -1, 0], [1, 0, -1], [0, 1, -1]], float)
    u = pairs[rng.integers(0, 3, 16)].T
    return u, v


def unpack(p, n):
    magic, seed, off, r, *coeff = struct.unpack("<4sIBB16b", p)
    assert magic == b"W16A" and r == 16 and off in (0, 3)
    u, v = basis(seed, n)
    return off, u, v, np.asarray(coeff)


def edit(q, p, sgn):
    off, u, v, c = unpack(p, q.shape[1])
    # Preflight without a matrix-sized delta log, then replay row at a time.
    for commit in (False, True):
        for j, row in enumerate(q[off : off + 3]):
            inc = np.rint(v @ (u[j] * c) * (1024 / 127)).astype("i4") * sgn
            nxt = row.astype("i4") + inc
            if nxt.min() < -32768 or nxt.max() > 32767:
                raise OverflowError
            if commit:
                row[:] = nxt.astype("<i2")


def audit(q, s, p, r):
    def state():
        return sha(q.tobytes() + s.tobytes())

    h = {"base": state()}
    for name, ops in [
        ("a", [(p, 1)]),
        ("ab", [(r, 1)]),
        ("only_b", [(p, -1)]),
        ("zero", [(r, -1)]),
        ("b", [(r, 1)]),
        ("ba", [(p, 1)]),
        ("only_a", [(r, -1)]),
        ("final", [(p, -1)]),
    ]:
        for data, sgn in ops:
            edit(q, data, sgn)
        h[name] = state()
    assert (
        h["base"] == h["final"] == h["zero"]
        and h["a"] == h["only_a"]
        and h["b"] == h["only_b"]
        and h["ab"] == h["ba"]
    )
    # Also overlap both skills on the same rows, with bounded amplitudes.
    chain = []
    for i in range(20):
        z = packet(540 + i, 0, [2 if i % 2 else -2] * 16)
        edit(q, z, 1)
        chain.append(z)
    for z in chain[::2] + chain[1::2]:
        edit(q, z, -1)
    assert state() == h["base"]
    bad = np.full_like(q, 32767)
    before = bad.tobytes()
    try:
        edit(bad, packet(5, 0, [100] * 16), 1)
    except OverflowError:
        assert bad.tobytes() == before
    else:
        raise AssertionError()
    return dict(
        states=h,
        overlap_chain_final=state(),
        veto_atomic=True,
        scale_bytes=s.nbytes,
        weight_bytes=q.nbytes,
    )


def fit16(x, y, off, q, s, reg, seed):
    ix = (y >= off) & (y < off + 3)
    x = x[ix]
    y = y[ix] - off
    u, v = basis(seed, x.shape[1])
    sl = s[off : off + 3]
    z = x @ (q[off : off + 3] * sl).T
    # Design tensor for a continuous fraction of the row maximum /16.
    a = (x @ v)[:, None, :] * (u * sl * 1024)[None, :, :]
    flat = a.reshape(-1, 16)
    theta = np.zeros(16)
    curvature = (flat**2).sum(0) * 0.5 + reg
    for _ in range(48):
        err = softmax(z + (flat @ theta).reshape(z.shape), axis=1)
        err[np.arange(len(y)), y] -= 1
        theta -= 0.35 * (flat.T @ err.ravel() + reg * theta) / curvature
        theta = np.maximum(-1, np.minimum(theta, 1))
    return packet(seed, off, np.rint(theta * 127).astype(int))


def gate1(archive):
    def read(split):
        def arr(key, dtype):
            with archive.open(f"UCI HAR Dataset/{split}/{key}_{split}.txt") as f:
                return np.loadtxt(f, dtype=dtype)

        x = arr("X", float) - np.fromfile(OLD / "center.f64", "<f8")
        return np.c_[x, np.ones(len(x))], arr("y", int) - 1, arr("subject", int)

    x, y, sub = read("train")
    valid = np.isin(sub, np.unique(sub)[15:])

    def original(name):
        return (
            np.fromfile(OLD / (name + ".i16"), "<i2").reshape(562, 6).T.astype("f4")
            / 256
        )

    base = original("base")
    q, s = q16(base)
    choices = {}
    for off, name in [(0, "motion"), (3, "posture")]:
        tm = time.process_time()
        options = []
        for reg in [0.1, 1.0, 10.0, 100.0]:
            p = fit16(x[~valid], y[~valid], off, q, s, reg, 35291 + off)
            edit(q, p, 1)
            hit = (x[valid] @ (q * s).T).argmax(1) == y[valid]
            edit(q, p, -1)
            target = y[valid] // 3 == off // 3
            cross = int(hit[~target].sum())
            initial = (x[valid] @ (q * s).T).argmax(1) == y[valid]
            safe = 100 * (int(initial[~target].sum()) - cross) <= (~target).sum()
            rank = (
                (1, int(hit[target].sum()), cross)
                if safe
                else (0, cross, int(hit[target].sum()))
            )
            options.append((rank, p))
        choices[name] = dict(
            packet=max(options, key=lambda a: a[0])[1].hex(),
            validation=[list(r) for r, _ in options],
            cpu_s=time.process_time() - tm,
        )
    result = dict(choices=choices)
    packets = [bytes.fromhex(a["packet"]) for a in choices.values()]
    result["rollback"] = audit(q, s, *packets)
    result["packet_bytes"] = len(packets[0])
    passed = True
    for split, (a, t, subjects) in [
        ("dev", (x[valid], y[valid], sub[valid])),
        ("seen_test", read("test")),
    ]:
        raw = (a @ base.T).argmax(1)
        start = (a @ (q * s).T).argmax(1)
        drift = float(np.mean(start != raw))
        passed &= drift < 0.001
        report = dict(
            changed_fraction=drift,
            accuracy_change=float((start == t).mean() - (raw == t).mean()),
        )
        ps = {}
        for off, name, p in [(0, "motion", packets[0]), (3, "posture", packets[1])]:
            coord = base.copy()
            z = (OLD / (name + "_program.rev")).read_bytes()
            assert z[:4] == b"ACT1"
            for (code,) in struct.iter_unpack("<I", z[8:]):
                j, col, b = code & 1023, (code >> 10) & 31, (code >> 15) & 31
                amp = ((code >> 20) & 511) * (-1 if code >> 29 & 1 else 1) / 256
                coord[col, j] += amp
                if b != 31:
                    coord[b, j] -= amp

            def on_grid(w):
                code = np.rint(w / s)
                if code.min() < -32768 or code.max() > 32767:
                    return None
                return code.astype("i2") * s

            edit(q, p, 1)
            changed = q * s
            edit(q, p, -1)
            mask = t // 3 == off // 3
            scores = {}
            for label, w in [
                ("base", q * s),
                ("coordinate", coord),
                ("dense", original(name + "_adapter")),
                ("oblique", changed),
            ]:
                grid = on_grid(w)
                # A failed export cannot silently saturate. Preserve historical score separately.
                pred = (a @ (grid if grid is not None else w).T).argmax(1)
                scores[label] = pred == t
                h = scores[label]
                report.setdefault(name, {})[label] = dict(
                    correct=int(h[mask].sum()),
                    n=int(mask.sum()),
                    grid=grid is not None,
                    fixed=int((mask & h & (start != t)).sum()),
                    broken=int((mask & ~h & (start == t)).sum()),
                    cross_net=int(h[~mask].sum() - (start == t)[~mask].sum()),
                    transitions=[
                        [int(label_id + 1), int(u + 1), int(v + 1), int(count)]
                        for (label_id, u, v), count in zip(
                            *np.unique(
                                np.column_stack((t, start, pred))[
                                    mask & (start != pred)
                                ],
                                axis=0,
                                return_counts=True,
                            )
                        )
                    ],
                )
                passed &= grid is not None
            d = report[name]
            gain = d["dense"]["correct"] - d["base"]["correct"]
            net = d["oblique"]["correct"] - d["base"]["correct"]
            d["share"] = net / gain if gain > 0 else None
            diff = scores["oblique"].astype(int) - scores["coordinate"]
            deltas = [
                int(diff[(subjects == j) & mask].sum()) for j in np.unique(subjects)
            ]
            d["per_subject"] = deltas
            ps[name] = sign(deltas)
            d["eligible"] = 0.10 <= d["base"]["correct"] / d["base"]["n"] <= 0.65
            passed &= (
                d["eligible"]
                and gain > 0
                and 4 * net >= 3 * gain
                and -100 * d["oblique"]["cross_net"] <= (~mask).sum()
            )
        report["holm"] = holm(ps)
        passed &= max(report["holm"].values()) < 0.025
        result[split] = report
    result["pass"] = bool(passed)
    return result


# Shift study. Matrix orientation is output by input. Each hidden unit has
# access to three window-level activity magnitudes.
def data(z):
    def read(stem, dtype=float):
        with z.open("UCI HAR Dataset/train/" + stem + "_train.txt") as f:
            return np.loadtxt(f, dtype=dtype)

    y = read("y", int) - 1
    s = read("subject", int)
    raw = np.stack(
        [
            np.stack(
                [read("Inertial Signals/" + key + "_" + axis) for axis in "xyz"], 2
            )
            for key in ("total_acc", "body_acc", "body_gyro")
        ],
        2,
    )
    # Mean pooling commutes exactly with rotation in real arithmetic.
    raw = raw[:, 2:126].reshape(len(y), 62, 2, 3, 3).mean(2)
    return raw, y, s


def features(raw):
    avg = raw.reshape(len(raw), -1)
    rms = np.sqrt(np.mean(np.sum(raw**2, 3), 1))
    return np.column_stack((avg, rms))


def episode(raw, y, s, person, rng, turn=None):
    groups = []
    for j in range(3):
        ix = np.flatnonzero((s == person) & (y == j + (3 if turn is not None else 0)))
        half = len(ix) // 2
        groups.append(
            np.r_[
                rng.choice(ix[: half - 1], 6, replace=False),
                rng.choice(ix[half + 1 :], 8, replace=False),
            ]
        )
    frames = raw[groups].copy()
    if turn is not None:
        for j in range(3):
            alt = (j + 1 + rng.integers(0, 2, 14)) % 3
            frames[j, :, :31] = raw[np.array(groups)[alt, np.arange(14)], :31]
        frames = frames @ turn.T
    label = np.arange(3) + (3 if turn is not None else 0)

    def part(sl):
        x = frames[:, sl].reshape(-1, 62, 3, 3)
        return features(x), np.repeat(label, len(x) // 3)

    return part(slice(0, 6)), part(slice(6, None))


def run(w, batch, grad=False):
    x, y = batch
    h = np.tanh(x @ w[0].T)
    out = h @ w[1].T
    if not grad:
        lp = log_softmax(out, axis=1)
        return float(-lp[np.arange(len(y)), y].mean()), int((out.argmax(1) == y).sum())
    r = softmax(out, axis=1)
    r[np.arange(len(y)), y] -= 1
    r /= len(y)
    return [((r @ w[1]) * (1 - h * h)).T @ x, r.T @ h]


def init_adam():
    return [0, [0.0, 0.0], [0.0, 0.0]]


def adam(w, g, state, lr):
    state[0] += 1
    t, m, v = state
    for i in range(2):
        m[i] = 0.9 * m[i] + 0.1 * g[i]
        v[i] = 0.999 * v[i] + 0.001 * g[i] ** 2
        w[i] -= lr * (m[i] / (1 - 0.9**t)) / (np.sqrt(v[i] / (1 - 0.999**t)) + 1e-8)


def fit_mlp(x, y):
    rng = np.random.default_rng(618)
    w = [rng.normal(size=(16, 561)) * 0.05, rng.normal(size=(6, 16)) * 0.25]
    state = init_adam()
    for _ in range(200):
        idx = rng.choice(len(x), 64, replace=False)
        adam(w, run(w, (x[idx], y[idx]), True), state, 0.004)
    return [v.astype("f4") for v in w]


def rowgrid(w):
    pairs = [q16(v) for v in w]
    return [q for q, _ in pairs], [s for _, s in pairs]


def matrix(q, s):
    return [(b * r).astype(float) for b, r in zip(q, s)]


def fingerprint(q, s):
    return sha(b"".join(m.tobytes() for m in q + s))


def factors(q, seed):
    rng = np.random.default_rng(seed)
    return [
        (walsh(rng, m.shape[0], 8), walsh(rng, m.shape[1], 8), np.zeros(8)) for m in q
    ]


def clone(bank):
    return [tuple(a.copy() for a in item) for item in bank]


def project(g, bank, scale, adapt):
    num = den = 0.0
    residual = []
    for a, (u, v, usage), s in zip(g, bank, scale):
        left = u * s
        gram = (left.T @ left) * (v.T @ v)
        coords = np.linalg.lstsq(gram, ((left.T @ a) * v.T).sum(1), rcond=1e-10)[0]
        proj = (left * coords) @ v.T
        num += np.sum(proj**2)
        den += np.sum(a * a)
        residual.append((a - proj, coords))
    k = float(num / max(1e-30, den))
    assert -1e-8 <= k <= 1 + 1e-8
    nextbank = clone(bank) if adapt else None
    if adapt:
        for (r, coords), (u, v, usage), s in zip(residual, nextbank, scale):
            usage[:] = 0.9 * usage + 0.1 * abs(coords) / (abs(coords).sum() + 1e-18)
            if k < 0.5:
                j = int(usage.argmin())
                b = r[np.argmax((r * r).sum(1))].copy()
                for _ in range(2):
                    a = r @ b
                    a /= np.linalg.norm(a) + 1e-20
                    b = r.T @ a
                    b /= np.linalg.norm(b) + 1e-20
                a /= s[:, 0]
                u[:, j] = a / (abs(a).max() + 1e-20)
                v[:, j] = b / (abs(b).max() + 1e-20)
                usage[j] = 1 / 8
    return k, nextbank


def delta(item, c):
    u, v, _ = item
    return np.rint((u * c) @ v.T * (2047 / 127)).astype("i4")


def checked_add(q, d, sign):
    tmp = q.astype("i4") + sign * d
    if tmp.min() < -32768 or tmp.max() > 32767:
        raise OverflowError()
    q[:] = tmp


def adapt_basis(q, scale, bank, support, live):
    # The first pass in C is reserved for proposer work for the next episode.
    # Each incremental undo regenerates its delta from the same basis.
    start = fingerprint(q, scale)
    coeff = [np.zeros(8) for _ in q]
    moment = init_adam()
    packed = [np.zeros(8, dtype="i1") for _ in q]
    for step in range(6):
        g = run(matrix(q, scale), support, True)
        if step == 0:
            k, new = project(g, bank, scale, live)
            if live:
                continue
        grad = [
            (((u.T @ (a * s)) * v.T).sum(1) * 2047)
            for a, (u, v, _), s in zip(g, bank, scale)
        ]
        adam(coeff, grad, moment, 0.24)
        for j, (w, item) in enumerate(zip(q, bank)):
            checked_add(w, delta(item, packed[j]), -1)
            packed[j] = np.rint(127 * np.tanh(coeff[j])).astype("i1")
            checked_add(w, delta(item, packed[j]), 1)
    out = matrix(q, scale)
    for w, item, c in zip(q, bank, packed):
        checked_add(w, delta(item, c), -1)
    assert start == fingerprint(q, scale)
    return out, k, new, bytes(np.concatenate(packed)).hex()


def coords(q, scale, batch):
    start = fingerprint(q, scale)
    log = []
    for _ in range(6):
        g = run(matrix(q, scale), batch, True)
        for j, (m, s, a) in enumerate(zip(q, scale, g)):
            order = np.argsort(-abs(a * s).ravel(), kind="stable")
            count = 0
            for z in order:
                d = -int(np.sign(a.flat[z])) * 4096
                v = int(m.flat[z]) + d
                if -32768 <= v <= 32767:
                    m.flat[z] = v
                    log.append((j, int(z), d))
                    count += 1
                    if count == 4:
                        break
            assert count == 4
    out = matrix(q, scale)
    for j, z, d in reversed(log):
        q[j].flat[z] = int(q[j].flat[z]) - d
    assert start == fingerprint(q, scale) and len(log) == 48
    return out, b"".join(
        struct.pack("<HH", j, z | (32768 if d < 0 else 0)) for j, z, d in log
    ).hex()


def tune(raw, y, s, ids, base):
    rng = np.random.default_rng(8821)
    losses = {}
    for lr in [0.0003, 0.001, 0.003, 0.01, 0.03]:
        rng = np.random.default_rng(8821)
        scores = []
        for person in ids[5:7]:
            for turn in [None, Rotation.from_rotvec([0.5, 0.3, 0.4]).as_matrix()]:
                a, b = episode(raw, y, s, person, rng, turn)
                w = [m.copy() for m in base]
                mem = init_adam()
                for _ in range(6):
                    adam(w, run(w, a, True), mem, lr)
                scores.append(run(w, b)[0])
        losses[lr] = float(np.mean(scores))
    return min(losses, key=losses.get), losses


def gate2(archive):
    raw, y, s = data(archive)
    ids = np.unique(s)
    select = np.isin(s, ids[:5])
    original = fit_mlp(features(raw[select]), y[select])
    q, scale = rowgrid(original)
    initial = fingerprint(q, scale)
    base = matrix(q, scale)
    lr, grid = tune(raw, y, s, ids, base)
    check = np.isin(s, ids[15:])
    allx = features(raw[check])

    def decisions(w):
        return (np.tanh(allx @ w[0].T) @ w[1].T).argmax(1)

    old = decisions(original)
    new = decisions(base)
    drift = float(np.mean(old != new))
    drift_acc = float(np.mean(new == y[check]) - np.mean(old == y[check]))
    arms = ["B1", "B2", "B3", "B4a", "B4b", "C"]
    times = {k: 0.0 for k in arms}
    streams = []
    for seed in range(24):
        rng = np.random.default_rng(97000 + seed)
        fixed = factors(q, 2012 + seed)
        bank = clone(fixed)
        upright = []
        for i in range(16):
            a, b = episode(raw, y, s, ids[7 + i % 8], rng)
            _, _, bank, _ = adapt_basis(q, scale, bank, a, True)
            upright.append(b)
        panel = tuple(np.concatenate(parts) for parts in zip(*upright))
        panel0 = (features(raw[np.isin(s, ids[7:15])]), y[np.isin(s, ids[7:15])])
        fork = clone(bank)
        carry = [m.copy() for m in base]
        mem = init_adam()
        axis = rng.standard_normal(3)
        angle = rng.uniform(35, 60)
        turn = Rotation.from_rotvec(
            axis / np.linalg.norm(axis) * np.deg2rad(angle)
        ).as_matrix()
        episodes = []
        for i in range(24):
            person = int(ids[15 + (i + seed) % 6])
            a, b = episode(raw, y, s, person, rng, turn)
            record = {"person": person, "base": run(base, b)}
            for k in arms:
                st = time.process_time_ns()
                cap = packet_hex = None
                if k == "B1":
                    w, packet_hex = coords(q, scale, a)
                elif k in ("B4a", "B4b"):
                    if k == "B4a":
                        w, adamstate = [m.copy() for m in base], init_adam()
                    else:
                        w, adamstate = carry, mem
                    for _ in range(6):
                        adam(w, run(w, a, True), adamstate, lr)
                else:
                    use = {"B2": fixed, "B3": fork, "C": bank}[k]
                    w, cap, nxt, packet_hex = adapt_basis(q, scale, use, a, k == "C")
                    if k == "C":
                        bank = nxt
                loss, n = run(w, b)
                times[k] += (time.process_time_ns() - st) / 1e9
                record[k] = dict(loss=loss, correct=n, capture=cap, packet=packet_hex)
            episodes.append(record)
        assert fingerprint(q, scale) == initial

        def retention(batch):
            clean = run(base, batch)
            restored = run(matrix(q, scale), batch)
            assert clean == restored
            return dict(
                n=len(batch[1]),
                base=clean,
                restored=restored,
                continual=run(carry, batch),
            )

        streams.append(
            dict(
                seed=seed,
                degrees=angle,
                episodes=episodes,
                upright=retention(panel),
                six_way=retention(panel0),
            )
        )
    stats = {}

    def losses(k):
        return np.array(
            [
                np.mean([ep[k]["loss"] for ep in stream["episodes"]])
                for stream in streams
            ]
        )

    c = losses("C")
    ps = {}
    for k in arms:
        l = losses(k)
        stats[k] = dict(
            loss=float(l.mean()),
            accuracy=float(
                np.mean(
                    [
                        ep[k]["correct"] / 24
                        for stream in streams
                        for ep in stream["episodes"]
                    ]
                )
            ),
            cpu_s=times[k],
            relative_C=float(1 - c.mean() / l.mean()),
            C_wins=int(sum(l > c)),
        )
        if k != "C":
            ps[k] = sign(l - c)
    points = []
    flat = [ep for stream in streams for ep in stream["episodes"]]
    for j, ep in enumerate(flat):
        den = ep["base"][0] - ep["B4a"]["loss"]
        if den > 0:
            for k in ["B2", "B3", "C"]:
                points.append(
                    [j, k, ep[k]["capture"], (ep["base"][0] - ep[k]["loss"]) / den]
                )
    rho = (
        float(spearmanr([p[2] for p in points], [p[3] for p in points]).statistic)
        if points
        else None
    )
    retained = {}
    for key in ["upright", "six_way"]:
        a = np.mean([r[key]["base"][1] / r[key]["n"] for r in streams])
        b = np.mean([r[key]["continual"][1] / r[key]["n"] for r in streams])
        retained[key] = dict(
            base=float(a), restored=float(a), continual=float(b), loss=float(1 - b / a)
        )
    acc = float(np.mean([ep["base"][1] / 24 for ep in flat]))
    gates = dict(
        base_agreement=drift < 0.001 and abs(drift_acc) < 0.001,
        headroom=0.10 <= acc <= 0.65 and 0.10 <= retained["upright"]["base"] <= 0.65,
        margin=all(stats[k]["relative_C"] >= 0.03 for k in ps),
        holm=max(holm(ps).values()) < 0.025,
        retention=all(d["loss"] >= 0.05 for d in retained.values()),
        capture=rho is not None and rho >= 0.8,
    )
    return dict(
        summary=dict(
            gates=gates,
            passed=all(gates.values()),
            trial_count=len(flat),
            base_B=acc,
            base_drift=drift,
            accuracy_delta=drift_acc,
            lr=lr,
            tuning=grid,
            arms=stats,
            holm=holm(ps),
            retention=retained,
            rho=rho,
            eligible=len(points) // 3,
            dictionary_bytes=sum(a.nbytes for item in bank for a in item),
            q_hash=initial,
            scale_bytes=sum(a.nbytes for a in scale),
            q_bytes=sum(a.nbytes for a in q),
            backbone_macs_per_episode=6 * 18 * (2 * 561 * 16 + 3 * 16 * 6)
            + 24 * (561 * 16 + 16 * 6),
        ),
        streams=streams,
        points=points,
    )


def plot(points, rho, path):
    # Preserve every finite observation, including negative and >1 recovery.
    if not points:
        return
    import math

    colors = {"B2": "#207c88", "B3": "#ca7321", "C": "#5944ba"}

    def signed(y):
        return math.asinh(y)

    lo, hi = (
        min([signed(p[3]) for p in points] + [-1]),
        max([signed(p[3]) for p in points] + [1]),
    )
    height = 410
    width = 690

    def y(v):
        return 125 + height * (hi - signed(v)) / (hi - lo)

    def x(v):
        return 76 + width * v

    def label(a, b, val, size=13, color="#1d3345", anchor="start"):
        return f'<text x="{a}" y="{b}" font-size="{size}" fill="{color}" text-anchor="{anchor}">{val}</text>'

    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="830" height="635" viewBox="0 0 830 635" font-family="Arial,sans-serif"><rect width="830" height="635" fill="white"/>',
        label(25, 34, "Does gradient capture predict query improvement?", 24),
        label(
            25,
            62,
            f"24 development streams · {len(points) // 3}/576 episodes with positive reset-Adam gains · Spearman ρ = {rho:.3f}",
            15,
        ),
    ]
    for k, title, pos in [
        ("B2", "Fixed Walsh", 75),
        ("B3", "Frozen at fork", 290),
        ("C", "Evolving", 520),
    ]:
        out.append(label(pos, 91, title, 15, colors[k]))
    xmax = max(p[2] for p in points) * 1.04 or 1
    for i in range(6):
        xx = x(i / 5)
        out.extend(
            [
                f'<path d="M{xx} 125v410" stroke="#dae0e5"/>',
                label(xx, 558, f"{xmax * i / 5:.3g}", 12, anchor="middle"),
            ]
        )
    for val in [0, 1, -1, 10, -10, 100, -100, 1000, -1000, 10000, -10000]:
        yy = y(val)
        if 125 <= yy <= 535:
            out.extend(
                [
                    f'<path d="M76 {yy}h690" stroke="#a4b1c0"/>',
                    label(65, yy + 4, str(val), 12, anchor="end"),
                ]
            )
    for _, k, cap, share in points:
        out.append(
            f'<circle cx="{x(cap / xmax):.3f}" cy="{y(share):.3f}" r="2.35" fill="{colors[k]}" opacity=".48"/>'
        )
    out.extend(
        [
            label(76, 116, "Fraction of Adam loss gain recovered (asinh scale)", 13),
            label(410, 588, "Pre-fit gradient capture κ", 16, anchor="middle"),
            label(
                25,
                616,
                "Each point is one basis and episode. Repeated participants and streams are dependent.",
                13,
            ),
        ]
    )
    path.write_text("\n".join(out + ["</svg>"]) + "\n")


def main():
    if not __debug__:
        raise ValueError()
    start = time.perf_counter()
    data_path, output = map(Path, sys.argv[1:])
    output.mkdir()
    print(
        "[run-contract] run_name=lattice_mve pairs_input_spec=PROTOCOL.md resume_from=none resume_stage=none decode=greedy eval_dataset_paths=UCI_HAR device=cpu schedule=A_then_B runtime_mode=cpu"
    )
    for line in (OLD / "LOCK.sha256").read_text().splitlines():
        h, p = line.split("  ")
        assert sha((OLD / p).read_bytes()) == h
    data = data_path.read_bytes()
    assert (
        sha(data) == "c00b803081a5c797cd5e4b83700a9810b38d53d9d84e01917e090e1fdbc81031"
    )
    with (
        zipfile.ZipFile(io.BytesIO(data)) as outer,
        zipfile.ZipFile(io.BytesIO(outer.read("UCI HAR Dataset.zip"))) as z,
    ):
        first = gate1(z)
        save(output / "gate1.json", first)
        split = time.perf_counter()
        print("gate1", first["pass"], split - start, flush=True)
        second = gate2(z)
        print("gate2", second["summary"], flush=True)
    save(output / "gate2.json", second["summary"])
    save(output / "streams.json", second["streams"])
    save(output / "points.json", second["points"])
    plot(second["points"], second["summary"]["rho"], output / "capture.svg")
    save(
        output / "run.json",
        dict(
            source=sha(Path(__file__).read_bytes()),
            har_sha256=sha(data),
            prior_lock=sha((OLD / "LOCK.sha256").read_bytes()),
            numpy=np.__version__,
            scipy=scipy.__version__,
            python=platform.python_version(),
            platform=platform.platform(),
            gate1_s=split - start,
            gate2_s=time.perf_counter() - split,
            elapsed_s=time.perf_counter() - start,
            cloud_usd=0,
            promote=False,
        ),
    )


if __name__ == "__main__":
    main()
