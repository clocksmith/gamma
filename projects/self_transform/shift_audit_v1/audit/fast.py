from methods import sol, fac, plus
import numpy as np


def decide(A, s, B, w, x, y, b, gate, k=16, iters=3):
    L = U = 0.0
    A = A.copy(order="F")
    norms = np.einsum("ij,ij->i", x, x).reshape(-1, b).sum(axis=1) / 10.0
    for i in range(0, len(x), b * k):
        X = x[i : i + b * k]
        z = y[i : i + len(X)] - X @ w
        count = len(z) // b
        if count == 1:
            L += z @ z
            U += z @ z
            break
        V = X.reshape(count, b, -1)
        g = (V.transpose(0, 2, 1) @ z.reshape(count, b, 1))[:, :, 0]
        A = plus(A, X)
        e = fac(A)
        # Every inner prefix shares the block-end solve. Last column updates the anchor exactly.
        M = np.cumsum(g, axis=0).T
        v = sol(e, M)
        nxt = w + v[:, -1]
        r = M[:, :-1]
        u = v[:, :-1]
        idx = np.arange(1, count)
        mask = np.arange(count)[:, None] >= idx[None, :]
        p = u
        q = r
        for j in range(iters):
            D = (X @ p).reshape(count, b, -1)
            Dp = X.T @ (D * mask[:, None, :]).reshape(len(X), count - 1)
            if iters > 1:
                ap = q - Dp
                rho = np.einsum("ij,ij->j", r, u)
                alpha = rho / np.maximum(1.0e-100, np.einsum("ij,ij->j", ap, p))
                r = r - ap * alpha
                z[b:] -= (D[idx, :, idx - 1] * alpha[:, None]).ravel()
                u = sol(e, r)
                if j + 1 < iters:
                    beta = np.einsum("ij,ij->j", r, u) / np.maximum(1.0e-100, rho)
                    q = r + q * beta
                    p = u + p * beta
            else:
                r = Dp
                u = sol(e, r)
                z[b:] -= D[idx, :, idx - 1].ravel()
        # D = inverse(start) - inverse(end). Recenter with midpoint inverse.
        # Bound the remaining correction in the ellipsoid defined by D.
        start = sol(s, r)
        err = np.maximum(0, np.einsum("ij,ij->j", start - u, r) * 0.25)
        z[b:] -= (V[1:] @ ((start + u).T[:, :, None] * 0.5)).ravel()
        grad = (V[1:].transpose(0, 2, 1) @ z[b:].reshape(count - 1, b, 1))[:, :, 0].T
        q = np.einsum("ij,ij->j", grad, sol(s, grad) - sol(e, grad))
        width = 2 * np.sqrt(np.maximum(err * q, 0.0)).sum()
        L += z @ z - width
        U += z @ z + width + err @ norms[i // b + 1 : i // b + count]
        s = e
        w = nxt
    return float(L), float(U)


def certify(*data):
    from methods import exact, woodbury

    A, s, B, w, x, y, b, gate = data
    thin = len(w) > 5 * b
    k, it = (16, 4) if thin else (13, 1)
    L, U = decide(*data, k=k, iters=it)
    tol = 1.0e-8 * max(1.0, abs(gate))
    if np.isfinite([L, U]).all() and U >= L:
        if L > gate + tol:
            return L, False, U, "lower"
        if U < gate - tol:
            return max(0.0, L), True, U, "upper"
    if thin:
        value, v = woodbury(*data, replay=True)
    else:
        value, v = exact(*data)
    return value, v, (value if v else None), "fallback"
