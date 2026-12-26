"""Small statistics helpers. Standard library only."""
from __future__ import annotations

import math


def autocorrelation_time(series: list[float], window: float = 5.0) -> float:
    """tau = 1 + 2 * sum of correlations, in units of the sample spacing. N samples are worth N / tau.

    The sum stops at the first lag that is at least `window` times the running tau. A shorter
    window misses slow modes that carry a small part of the variance.
    """
    size = len(series)
    mean = math.fsum(series) / size
    x = [v - mean for v in series]
    c0 = math.sumprod(x, x) / size
    if c0 <= 1e-300:
        return 1.0
    tau = 1.0
    for lag in range(1, size // 4):
        tau += 2.0 * math.sumprod(x[:-lag], x[lag:]) / (size - lag) / c0
        if lag >= window * max(tau, 1.0):
            break
    return max(tau, 1.0)


def chi_square_tail(statistic: float, freedom: int) -> float:
    """P(chi-square with `freedom` degrees of freedom >= statistic)."""
    if freedom <= 0 or statistic <= 0.0:
        return 1.0
    a, x = freedom / 2.0, statistic / 2.0
    scale = math.exp(-x + a * math.log(x) - math.lgamma(a))
    if x < a + 1.0:  # series for the lower tail
        term = total = 1.0 / a
        k = a
        while abs(term) > abs(total) * 1e-16:
            k += 1.0
            term *= x / k
            total += term
        return max(0.0, 1.0 - total * scale)
    b = x + 1.0 - a  # continued fraction for the upper tail
    c, d = 1e300, 1.0 / b
    h = d
    for k in range(1, 100000):
        step = -k * (k - a)
        b += 2.0
        d = 1.0 / (step * d + b or 1e-300)
        c = b + step / c or 1e-300
        h *= d * c
        if abs(d * c - 1.0) < 1e-15:
            break
    return min(1.0, h * scale)


def pooled_chi_square(observed: list[int], expected: list[float], least: float = 5.0) -> tuple[float, int]:
    """Chi-square statistic and degrees of freedom.

    Neighbouring cells are pooled in the given order until each pool expects at least `least`.
    A short last pool joins the one before it.
    """
    pools: list[list[float]] = []
    o = e = 0.0
    for seen, want in zip(observed, expected, strict=True):
        o += seen
        e += want
        if e >= least:
            pools.append([o, e])
            o = e = 0.0
    if e > 0.0 or o > 0.0:
        if pools:
            pools[-1][0] += o
            pools[-1][1] += e
        else:
            pools.append([o, e])
    return math.fsum((o - e) ** 2 / e for o, e in pools), len(pools) - 1


def binomial_tail(count: int, trials: int, p: float) -> float:
    """Exact two-sided tail: twice the smaller of P(X <= count) and P(X >= count), at most 1."""
    if p <= 0.0 or p >= 1.0:
        return 1.0 if count == (0 if p <= 0.0 else trials) else 0.0
    odds = p / (1.0 - p)
    here = math.exp(math.lgamma(trials + 1) - math.lgamma(count + 1) - math.lgamma(trials - count + 1)
                    + count * math.log(p) + (trials - count) * math.log1p(-p))

    def side(step: int) -> float:
        """Sum of the terms from `count` outwards. Past the mean they fall at least geometrically."""
        total = term = here
        k = count
        while 0 <= k + step <= trials:
            term *= odds * (trials - k) / (k + 1) if step > 0 else k / (odds * (trials - k + 1))
            k += step
            total += term
            if term <= total * 1e-17:
                break
        return total

    # Sum the side that points away from the mean; the other is its complement.
    outer = side(1) if count > trials * p else side(-1)
    return min(1.0, 2.0 * min(outer, 1.0 - outer + here))
