import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.linalg.blas import dsyrk, dsymm, dtrsm, dsymv
from scipy.linalg.lapack import dpotri


def gram(A, X, sign=1.0):
    return dsyrk(sign, X.T, beta=1.0, c=A, overwrite_c=1)


def fac(A):
    return cho_factor(A, check_finite=False)


def sol(f, r):
    return cho_solve(f, r, check_finite=False)


def loss(r):
    t = np.clip(r, -0.2, 0.2)
    return t @ (r - 0.5 * t)


def setup(X, y, p, b, fused=False):
    Z = X.reshape(-1, b, X.shape[1])
    H = (Z.transpose(0, 2, 1) @ y.reshape(-1, b, 1))[:, :, 0]
    Y = y.reshape(-1, b)
    sums = np.vstack((np.zeros(X.shape[1]), np.cumsum(H, axis=0)))
    B = sums[p:-1] - sums[: -p - 1]
    start = gram(np.eye(X.shape[1], order="F") * 10, X[: p * b])
    s = fac(start)
    w = sol(s, B[0])
    A = start.copy(order="F")
    fixed = 0.0
    live = 0.0
    residuals = []
    points = []
    for j, h in enumerate(B):
        if j:
            A = gram(gram(A, Z[j - 1], -1.0), Z[p + j - 1])
            g = h - dsymv(1.0, A, w)
            v = sol(s, g)
            Av = dsymv(1.0, A, v)
            q = v @ Av
            if q > 0:
                w = w + (g @ v / q) * v
            else:
                assert not np.any(g)
        if fused:
            live += loss(Y[p + j] - Z[p + j] @ sol(fac(A), h))
        residuals.append(g - (g @ v / q) * Av if j and q > 0 else np.zeros_like(w))
        points.append(w)
        fixed += loss(Y[p + j] - Z[p + j] @ w)
    if fused:
        return live, fixed
    return (
        (start, np.array(points), np.array(residuals)),
        s,
        Z,
        Y,
        B,
        p,
        0.98 * fixed,
    ), fixed


def exact(start, s, Z, Y, B, p, gate):
    A = start[0].copy(order="F")
    t = 0.0
    for j, h in enumerate(B):
        if j:
            A = gram(gram(A, Z[j - 1], -1.0), Z[p + j - 1])
            s = fac(A)
        t += loss(Y[p + j] - Z[p + j] @ sol(s, h))
        if t > gate:
            break
    return float(t), bool(t <= gate)


def woodbury(start, s, Z, Y, B, p, gate):
    inv, info = dpotri(s[0])
    assert not info
    t = 0.0
    for j, h in enumerate(B):
        if j:
            for X, sign in ((Z[p + j - 1], 1.0), (Z[j - 1], -1.0)):
                U = dsymm(1.0, inv, X.T)
                M = X @ U
                M *= sign
                M.flat[:: len(X) + 1] += 1
                D = dtrsm(1.0, fac(M)[0], U, side=1, overwrite_b=True)
                inv = dsyrk(-sign, D, beta=1.0, c=inv, overwrite_c=1)
        t += loss(Y[p + j] - Z[p + j] @ dsymv(1.0, inv, h))
        if t > gate:
            break
    return float(t), bool(t <= gate)


def bracket(start, s, Z, Y, B, p, gate, k=12, steps=4):
    if k > p:
        raise ValueError("Window too short")
    _, b, d = Z.shape
    assert p % k == 0
    start, points, residuals = start
    chunks = [
        gram(np.zeros_like(start, order="F"), Z[j : j + k].reshape(-1, d))
        for j in range(0, len(Z), k)
    ]
    a = sum(chunks[1 : p // k], np.eye(d, order="F") * 10)
    lo = hi = 0.0

    for j in range(0, len(B), k):
        r = residuals[j : j + k].T
        n = r.shape[1]
        old = Z[j : j + k].reshape(-1, d)
        new = Z[p + j : p + j + n].reshape(-1, d)
        # Inside this group, all normal matrices lie
        # between the always-present core and the union including both edges.
        small = a
        left = chunks[j // k]
        right = chunks[(p + j) // k]
        big = small + left + right
        fl = fac(small)
        fu = fac(big)
        if j + n < len(B):
            a = small + right - chunks[j // k + 1]
        edges = np.vstack((old, new))
        omit = np.arange(k)[:, None] < np.arange(n)[None, :]
        mask = np.vstack((omit, ~omit[:n]))
        u = sol(fu, r)
        v = u
        q = r
        w = 0.0
        for i in range(steps):
            # union preconditioned simultaneous conjugate gradients
            act = (edges @ v).reshape(n + k, b, n)
            Av = q - edges.T @ (act * mask[:, None, :]).reshape(-1, n)
            rho = np.einsum("ij,ij->j", r, u)
            alpha = rho / np.maximum(1.0e-100, np.einsum("ij,ij->j", v, Av))
            w = w + alpha * v
            r = r - Av * alpha
            u = sol(fu, r)
            if i + 1 < steps:
                beta = np.einsum("ij,ij->j", r, u) / np.maximum(1.0e-100, rho)
                v = u + beta * v
                q = r + beta * q
        v = sol(fl, r)
        err = 0.25 * np.maximum(0, np.einsum("ij,ij->j", v - u, r))
        w = w + (v + u) * 0.5 + points[j : j + n].T

        target = Z[p + j : p + j + n]
        z = Y[p + j : p + j + n] - (target @ w.T[:, :, None])[:, :, 0]
        grad = (target.transpose(0, 2, 1) @ np.clip(z, -0.2, 0.2)[:, :, None])[
            :, :, 0
        ].T
        gnorm = np.einsum("ij,ij->j", grad, sol(fl, grad) - sol(fu, grad))
        width = np.sqrt(np.maximum(0, err * gnorm)).sum()
        val = loss(z.ravel())
        lo += val - width
        hi += val + width + 0.05 * err @ np.einsum("ijk,ijk->i", target, target)

    return float(lo), float(hi)


def dual(*args):
    lo, hi = bracket(*args, k=12, steps=7)
    gate = args[-1]
    tol = 1.0e-8 * max(1.0, gate)
    if np.isfinite([lo, hi]).all() and lo <= hi:
        if lo > gate + tol:
            return lo, False, hi
        if hi < gate - tol:
            return max(0.0, lo), True, hi
    v, dec = exact(*args)
    return v, dec, None
