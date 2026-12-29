"""Synthetic feasibility check for facts from memory. No model or dataset.

Run python3 -B facts_fit.py with NumPy, SciPy and scikit-learn. Each line includes the seed.
For J=12, fit class means on the other 11 subjects and rank 360 out-of-fold
scores together. For larger J, draw the exact Gaussian distribution of the
class-mean fit on 30 separate training subjects, then freeze for evaluation.
The ordinary score is known. Before the PCA check, the 64 whitened coordinates retain all signal
in one direction. Use fixed shrinkage tuned for ideal +.03 in every fit.
Illustrative assumptions only. No alias or runtime audit is simulated.
"""
import numpy as np
from scipy.special import ndtri, ndtr

def tail(row):
    """One-sided paired swap p <= .05. Count assignments at least as favorable
 as observed via a subset-sum polynomial with n+1 bits per coefficient.
 Valid for independent fair signs conditional on magnitudes.
 """
    w = [abs(i) for i in row if i]
    n = len(w)
    if n < 5 or sum(row) <= 0:
        return False
    k = sum((-x for x in row if x < 0))
    B = n + 1
    mask = (1 << B * (k + 1)) - 1
    z = 1
    for v in w:
        if v <= k:
            z = z + (z << B * v) & mask
    count = z % ((1 << B) - 1)
    return 20 * count <= 2 ** n
d = 64
D = lambda a: np.sqrt(2) * ndtri(a)
base = D(0.75)
prior = D(0.78) ** 2 - base ** 2

def sub(a):
    return a.sum(1, keepdims=True) - a

def batch(b, rng, mode, j, de, frozen=None):
    """Each batch uses one ordinary score and four weaker rivals.
 Fit adds residual information to ordinary. Twin compares equal fitted
 probes. Equal uses exchangeable frozen scores. Ideal uses unfitted
 scores with random subject shifts. No signal heterogeneity in fit.
 """
    pilot = j == 12
    m = 30 if pilot else 50
    sig = np.sqrt(D(0.75 + de) ** 2 - base ** 2)
    shape = (b, j, m)
    y = rng.random(shape) < np.clip(rng.normal(0.35, 0.08, (b, j, 1)), 0.05, 0.9)
    z = rng.standard_normal(shape)
    u = z + base * y

    def fit():
        """Class mean difference times fixed shrinkage. Gain is the analytic
  held-out AUC increment given the fitted direction, averaged over folds.
  """
        if pilot:
            x = rng.standard_normal((*shape, d))
            x[:, :, :, 0] += sig * y
            n = sub(y.sum(-1, keepdims=True))
            a = np.einsum('bji,bjid->bjd', y.astype(float), x)
            v = 1 / n + 1 / ((j - 1) * m - n)
            w = sub(a) / n - sub(x.sum(2) - a) / ((j - 1) * m - n)
        else:
            n = rng.binomial(50, np.clip(rng.normal(0.35, 0.08, (b, 30)), 0.05, 0.9)).sum(1)[:, None, None]
            v = 1 / n + 1 / (1500 - n)
            w = rng.standard_normal((b, 1, d)) * np.sqrt(v)
            w[:, :, 0] += sig
        w *= prior / (prior + d * v)
        ww = (w * w).sum(-1, keepdims=True)
        gain = ndtr((base ** 2 + sig * w[:, :, :1]) / np.sqrt(2 * (base ** 2 + ww))) - 0.75
        if pilot:
            proj = np.einsum('bjid,bjd->bji', x, w)
        else:
            proj = np.sqrt(ww) * rng.standard_normal(shape) + sig * w[:, :, :1] * y
        return (base * u + proj, gain.mean((1, 2)))

    def noise(r):
        return r * z + np.sqrt(1 - r * r) * rng.standard_normal(shape)
    if frozen is not None:
        shift, var = frozen
        c = base * u + np.sqrt(var) * rng.standard_normal(shape) + shift * y
        gain = np.full(b, ndtr((base**2 + shift) / np.sqrt(2 * (base**2 + var))) - .75)
    elif mode == 'ideal':
        ds = np.clip(rng.normal(0.75 + de, 0.02, (b, j, 1)), 0.51, 0.98)
        c = noise(0.85) + D(ds) * y
        gain = ds.mean((1, 2)) - 0.75
    elif mode == 'equal':
        c = noise(0.85) + base * y
        gain = np.zeros(b)
    else:
        (c, gain) = fit()
        if mode == 'twin':
            (u, ga) = fit()
            gain -= ga

    def rank(a, pooled=True):
        """Return four times B4 catches at 10/20/30/40 percent and catches at 25 percent."""
        if pooled:
            a = a.reshape(b, -1)
        yy = y.reshape(a.shape)
        idx = np.argsort(-a, axis=-1, kind='stable')
        arr = np.take_along_axis(yy, idx, -1).cumsum(-1)
        v = a.shape[-1] // 10
        return (arr[..., v - 1:4 * v:v].sum(-1), arr[..., round(a.shape[-1] * 0.25) - 1])
    (a, t) = rank(c)
    (h, g) = rank(u)
    for i in range(4):
        (f, k) = rank(noise(0.8) + D(0.71) * y)
        h = np.maximum(h, f)
        g = np.maximum(g, k)
    if pilot:
        n = y.sum((1, 2))
        good = (n >= 72) & (n <= 216) & (np.minimum(n, 90) - g >= 15)
        order = np.argsort(u.reshape(b, -1), axis=1)
        aw = np.take_along_axis(y.reshape(b, -1), order, 1)
        auc = (aw * (~aw).cumsum(1)).sum(1) / (n * (360 - n))
        return np.column_stack((gain, (a - h) / 4, a - h >= 4, good & (a - h >= 4), good & (auc <= 0.88) & (a - h >= 4)))
    s = rank(c, False)[0] - rank(u, False)[0]
    lso = s.sum(1) > s.max(1)
    sigtest = np.array([tail(row) for row in s.tolist()])
    return np.column_stack((gain, (a - h) / 4, sigtest, sigtest & lso, sigtest & lso & (a > h) & (t >= g)))

def run(mode, j, de, reps, seed):
    rng = np.random.default_rng(seed)
    values = np.concatenate([batch(min(100, reps - i), rng, mode, j, de) for i in range(0, reps, 100)])
    mean = values.mean(0)
    print(mode, j, de, reps, seed, *[f'{x:.6f}' for x in mean], f'{values[:, -1].std() / np.sqrt(reps):.6f}')
def pca_summary(fits=80, panels=50, seed=8109):
    """Train PCA on two 2,304-wide synthetic states and freeze each fit.
    The signal is a random direction independent of isotropic within-class
    noise. Fit the same shrunk class-mean head on standardized PCs. The
    oracle uses the true residual mean shift restricted to the learned PCs.
    For either head the test projection is Gaussian given the fit and label.
    Report MC SE across independent training fits, averaging panels within fit.
    """
    from sklearn.decomposition import PCA
    from sklearn.preprocessing import StandardScaler
    rng = np.random.default_rng(seed)
    rows = {(mode, j): [] for mode in ('pca', 'pc_oracle') for j in (32, 64)}
    retained = []
    for _ in range(fits):
        y = (rng.random((30, 50)) < np.clip(rng.normal(.35, .08, (30, 1)), .05, .90)).ravel()
        mu = rng.standard_normal(4608)
        mu *= np.sqrt(prior) / np.linalg.norm(mu)
        x = rng.standard_normal((1500, 4608))
        x[y] += mu
        # Some Accelerate builds set floating point flags on finite products.
        # Explicitly check outputs, PCA orthogonality and projected variance.
        with np.errstate(over='ignore', divide='ignore', invalid='ignore'):
            p = PCA(d, svd_solver='randomized', random_state=0).fit(x)
            z = p.transform(x)
            gram = p.components_ @ p.components_.T
            signal = p.components_ @ mu
        if not (np.all(np.isfinite(z)) and np.all(np.isfinite(signal))
                and np.allclose(gram, np.eye(d), atol=1e-9) and np.all(z.var(0) > 0)):
            raise ArithmeticError('invalid PCA')
        scale = StandardScaler().fit(z)
        z = scale.transform(z)
        v = 1 / y.sum() + 1 / (~y).sum()
        head = (z[y].mean(0) - z[~y].mean(0)) * prior / (prior + d * v)
        retained.append(np.sum(signal**2) / prior)
        for mode, weights in [('pca', head / scale.scale_), ('pc_oracle', signal)]:
            shift = np.sum(weights * signal)
            var = np.sum(weights**2)
            for j in (32, 64):
                a = batch(panels, rng, mode, j, .03, (shift, var))
                rows[mode, j].append(a.mean(0))
    print('PCA seed fits panels_per_fit mean_retained_signal_energy_fraction')
    print(seed, fits, panels, f'{np.mean(retained):.6f}')
    print('mode subjects fitted_gain pooled_B4_lead exact with_stability all_checks mcse_gain mcse_last')
    for (mode, j), data in rows.items():
        se = np.std(data, axis=0, ddof=1) / np.sqrt(fits)
        print(mode, j, *[f'{v:.6f}' for v in np.mean(data, axis=0)], f'{se[0]:.6f}', f'{se[-1]:.6f}')

if __name__ == '__main__':
    print('mode subjects ideal_auc_increment trials seed fitted_gain pooled_B4_lead direction with_headroom with_auc mcse_last')
    run('fit', 12, 0.03, 10000, 8101)
    run('fit', 12, 0, 10000, 8102)
    run('twin', 12, 0.03, 10000, 8103)
    print('mode subjects ideal_auc_increment trials seed fitted_gain pooled_B4_lead exact with_stability all_checks mcse_last')
    run('fit', 32, 0.03, 6000, 8104)
    run('fit', 64, 0.03, 4000, 8105)
    run('equal', 32, 0, 8000, 8106)
    run('twin', 32, 0.03, 8000, 8107)
    run('ideal', 32, 0.03, 6000, 8108)
    print('confirmation_count total_count CPU_hours_at_55_steps')
    seconds = (4.4 * 3600 - 150 - 43795 * 0.0471) / 86775
    for n in (800, 1600, 3200):
        total = n + 360 + 1500
        print(n, total, f'{(total * 55 * seconds + 3 * (150 + 16 * 80 * 0.0471 + 60)) / 3600:.2f}')

    print('CPU_hours_1500_fit_3200_confirmation_only', f'{(4700 * 55 * seconds + 2 * (150 + 16 * 80 * .0471 + 60)) / 3600:.2f}')
    pca_summary()
