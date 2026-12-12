import numpy as np
from scipy.linalg import cho_solve, cho_factor
from scipy.linalg.blas import dsyrk


def plus(A, x):
    return dsyrk(1.0, x.T, beta=1.0, c=A, overwrite_c=1)


def fac(A):
    return cho_factor(A, check_finite=False)


def sol(s, b):
    return cho_solve(s, b, check_finite=False)


def setup(X, y, p, b):
    head = X[: b * p]
    A = plus(np.eye(X.shape[1], order="F") * 10, head)
    s = fac(A)
    B = head.T @ y[: p * b]
    w = sol(s, B)
    F = w.copy()
    x = X[p * b :]
    z = y[p * b :]
    fixed = 0.0
    for i in range(0, len(x), b):
        r = z[i : i + b] - x[i : i + b] @ F
        fixed += r @ r
        F += sol(s, x[i : i + b].T @ r) * (p / (p + 1 + i // b))
    return (A, s, B, w, x, z, b, 0.98 * fixed), fixed


def exact(A, s, B, w, x, y, b, gate):
    L = 0.0
    A = A.copy(order="F")
    for i in range(0, len(x), b):
        X = x[i : i + b]
        r = y[i : i + b] - X @ w
        L += r @ r
        if L > gate or i + b == len(y):
            return float(L), bool(L <= gate)
        A = plus(A, X)
        w = w + sol(fac(A), X.T @ r)
    return float(L), bool(L <= gate)


def floor(A, s, B, w, x, y, b, gate):
    end = plus(A.copy(order="F"), x)
    rhs = B + x.T @ y
    return float(y @ y + B @ w - rhs @ sol(fac(end), rhs))


def prefix(A, s, B, w, x, y, b, gate):
    L = floor(A, s, B, w, x, y, b, gate)
    A = A.copy(order="F")
    for i in range(0, len(x), b):
        if L > gate:
            return float(L), False
        X = x[i : i + b]
        g = X.T @ (y[i : i + b] - X @ w)
        A = plus(A, X)
        d = sol(fac(A), g)
        w = w + d
        L += g @ d
    return float(L), bool(L <= gate)


def woodbury(A, s, B, w, x, y, b, gate, replay=False):
    L = 0.0 if replay else floor(A, s, B, w, x, y, b, gate)
    if L > gate:
        return L, False
    from scipy.linalg.lapack import dpotri
    from scipy.linalg.blas import dsymm, dtrsm

    inv, info = dpotri(s[0])
    if info:
        raise ArithmeticError()
    for i in range(0, len(x), b):
        X = x[i : i + b]
        r = y[i : i + b] - X @ w
        if replay:
            L += r @ r
            if L > gate or i + b == len(y):
                return float(L), bool(L <= gate)
        Z = dsymm(1.0, inv, X.T)
        M = X @ Z
        M.flat[:: b + 1] += 1
        C = fac(M)
        v = sol(C, r)
        if not replay:
            L += r @ (r - v)
        if L > gate or i + b == len(y):
            return float(L), bool(L <= gate)
        w = w + Z @ v
        D = dtrsm(1.0, C[0], Z, side=1, overwrite_b=True)
        inv = dsyrk(-1.0, D, beta=1.0, c=inv, overwrite_c=1)
    return float(L), bool(L <= gate)
