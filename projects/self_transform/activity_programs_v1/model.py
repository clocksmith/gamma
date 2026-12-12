"""Fit a quantized 6-way head and two independent specialist programs."""

import hashlib
import struct

import numpy as np
from scipy.optimize import minimize
from scipy.special import softmax, log_softmax

Q = 256
TASKS = {"motion": 0, "posture": 3}
LAMBDAS = [0.1, 1.0, 10.0, 100.0]


def design(x, center):
    return np.column_stack((x - center, np.ones(len(x))))


def quantize(w):
    q = np.rint(w * Q)
    if not np.isfinite(q).all() or q.min() < -32768 or q.max() > 32767:
        raise OverflowError("head")
    return q.astype("<i2")


def centroid(x, y):
    mu = np.stack([x[y == j, :-1].mean(0) for j in range(1, 7)], axis=1)
    return quantize(np.vstack([mu, -0.5 * (mu**2).sum(0)]) / 4)


def fit(x, y, classes, reg):
    def objective(flat):
        w = flat.reshape(x.shape[1], classes)
        lp = log_softmax(x @ w, axis=1)
        loss = -lp[np.arange(len(y)), y].sum() + 0.5 * reg * (flat @ flat)
        err = np.exp(lp)
        err[np.arange(len(y)), y] -= 1
        return loss, (x.T @ err + reg * w).ravel()

    out = minimize(
        objective,
        np.zeros(x.shape[1] * classes),
        jac=True,
        method="L-BFGS-B",
        options={"maxiter": 1500},
    )
    if not out.success:
        raise RuntimeError(out.message)
    return out.x.reshape(x.shape[1], classes)


def predict(x, w):
    return np.argmax(x @ w, axis=1) + 1


def digest(w):
    return hashlib.sha256(w.tobytes()).hexdigest()


def step(w, z, direction):
    row, a, b = z & 1023, (z >> 10) & 31, (z >> 15) & 31
    k = ((z >> 20) & 511) * (-1 if z >> 29 & 1 else 1) * direction
    if (
        row >= len(w)
        or a >= 6
        or (b >= 6 and b != 31)
        or a == b
        or not 0 < abs(k) <= Q
        or z >> 30
    ):
        raise ValueError("bad instruction")
    writes = [(a, int(w[row, a]) + k)]
    if b != 31:
        writes.append((b, int(w[row, b]) - k))
    if any(not -32768 <= v <= 32767 for _, v in writes):
        raise OverflowError("edit")
    for j, v in writes:
        w[row, j] = v


def replay(base, packet):
    magic, n = struct.unpack("<4sI", packet[:8])
    if magic != b"ACT1" or n > 48:
        raise ValueError("packet")
    codes = struct.unpack(f"<{n}I", packet[8:])
    w = base.copy()
    trace = [digest(w)]
    for z in codes:
        step(w, z, 1)
        trace.append(digest(w))
    end = w.copy()
    for i in range(n - 1, -1, -1):
        step(w, codes[i], -1)
        assert digest(w) == trace[i]
    assert w.tobytes() == base.tobytes()
    return end, trace


def candidate(base, x, y, offset, arm, reg):
    mask = (y > offset) & (y <= offset + 3)
    x = x[mask]
    y = y[mask] - offset - 1
    w = base.copy()
    group = slice(offset, offset + 3)
    initial = base[:, group].astype(float) / Q
    if arm == "adapter":
        dense = fit(x, y, 3, reg)
        w[:, group] = quantize(
            initial.mean(1, keepdims=True) + dense - dense.mean(1, keepdims=True)
        )
        return w, None
    # Exact cross-entropy curvature is bounded by the directional range
    # squared / 4, i.e. 1/4 for a single logit and 1 for opposite pairs.
    dirs = np.array(
        [[1, 0, 0], [0, 1, 0], [0, 0, 1], [1, -1, 0], [1, 0, -1], [0, 1, -1]], float
    )
    curvature = (x * x).sum(0)[:, None] * np.array([0.25] * 3 + [1.0] * 3) + reg * (
        dirs * dirs
    ).sum(1)
    codes = []
    for i in range(48):
        current = w[:, group].astype(float) / Q
        err = softmax(x @ current, axis=1)
        err[np.arange(len(y)), y] -= 1
        grad = (x.T @ err + reg * (current - initial)) @ dirs.T
        # Optimize the bounded integer move directly. No saturation of weights.
        move = np.rint(-grad / curvature * Q)
        move = np.where(abs(move) > Q, np.sign(move) * Q, move)
        score = -grad * (move / Q) - 0.5 * curvature * (move / Q) ** 2
        best = score.argmax(1)
        rank = np.argsort(-score[np.arange(len(x.T)), best], kind="stable")
        if i == 0:
            plan = list(zip(rank[:48], best[rank[:48]]))
        row, d = plan[i] if arm == "fixed" else (rank[0], best[rank[0]])
        k = int(move[row, d])
        if not k:
            continue
        a = int(dirs[d].argmax()) + offset
        b = int(dirs[d].argmin()) + offset if d >= 3 else 31
        code = int(row) | (a << 10) | (b << 15) | (abs(k) << 20) | (int(k < 0) << 29)
        step(w, code, 1)
        codes.append(code)
    packet = struct.pack(f"<4sI{len(codes)}I", b"ACT1", len(codes), *codes)
    end, _ = replay(base, packet)
    assert np.array_equal(end, w)
    return w, packet
