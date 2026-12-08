"""Reference definitions written directly from the problem statement, sharing no code with the encoder.

Used to check dictionaries that solvers return and to brute-force optima on tiny instances.
"""
from itertools import combinations


def eligible(s, files, L):
    if not s or s in files:
        return False
    if len(s) == 1:
        return True
    if L is not None and len(s.encode("utf-8")) > L:
        return False
    return sum(1 for f in files if s in f) >= 2


def parses(text, D):
    ok = [False] * (len(text) + 1)
    ok[0] = True
    for j in range(1, len(text) + 1):
        ok[j] = any(ok[i] and text[i:j] in D for i in range(j))
    return ok[-1]


def check_dictionary(files, D, L):
    """Return None if D is a valid dictionary, else a reason."""
    D = set(D)
    for s in D:
        if not eligible(s, files, L):
            return f"ineligible entry {s!r}"
    for idx, f in enumerate(files):
        if not parses(f, D):
            return f"file {idx} does not parse"
    return None


def brute_force_optimum(files, L, limit=None):
    """Smallest valid dictionary size, or None if none exists (exhaustive by increasing size)."""
    cands = sorted({f[i:j] for f in files for i in range(len(f)) for j in range(i + 1, len(f) + 1)
                    if eligible(f[i:j], files, L)})
    # entries must be usable somewhere; all candidates are substrings so keep all
    top = len(cands) if limit is None else min(limit, len(cands))
    for k in range(0, top + 1):
        for D in combinations(cands, k):
            Ds = set(D)
            if all(parses(f, Ds) for f in files):
                return k
    return None
