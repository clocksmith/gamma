"""G1 on word problems: fit once, freeze, then judge once on questions that no fit has seen.

Blocks of evidence: O (ordinary numbers of the answer), Q (the same per written token), T, D and W (text of question and answer),
H (states at the last token of the number). Every fit is a kernel ridge on wrong = 1, right = 0, and a block joins only if four
inner folds of the fitting rows say that it helps. Nothing here reads a key: marks come in as 0/1, and only for the rows named.
"""
import collections, hashlib, itertools, re
from decimal import Decimal
import numpy as np

SHARE, MARGIN, SEED, CAP = 0.25, 0.02, 20261231, 12
NUMBER = re.compile(r"\s*([$€£]?)\s*(-?)\s*(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s*\.?\s*")
WORDS = dict(zero=0, one=1, two=2, three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10, eleven=11,
             twelve=12, thirteen=13, fourteen=14, fifteen=15, sixteen=16, seventeen=17, eighteen=18, nineteen=19,
             twenty=20, thirty=30, forty=40, fifty=50, sixty=60, seventy=70, eighty=80, ninety=90, hundred=100,
             half=0.5, twice=2, double=2, triple=3, dozen=12, quarter=0.25, third=1 / 3, week=7)


def parse(text, ended=True):
    """The number that the whole answer consists of, or None. Never sees the key."""
    m = NUMBER.fullmatch(text) if ended else None
    return None if m is None else Decimal(m[2] + m[3].replace(",", "") + (m[4] or ""))


def order(ident):
    return hashlib.sha256(f"{SEED}:{ident}".encode()).hexdigest()


# ---------- features ----------
def ordinary(r, extras=True):
    lp, mg, en = (np.asarray(r[k], float) for k in ("logp", "margin", "entropy"))
    f = [lp.sum(), lp.mean(), lp.min(), lp[0], lp[-1], mg.min(), mg.mean(), mg[0], en.max(), en.mean(), en[0],
         len(lp), np.log1p(len(r["question"].split()))]
    if extras:
        kinds = collections.Counter(None if v is None else Decimal(str(v)) for v in r["samples"])      # 5, 5.0 and 5.00 are one kind
        p = np.array(list(kinds.values()), float) / max(1, len(r["samples"]))
        f += [r["yes_no"], kinds[Decimal(str(r["value"]))], len(kinds), float(-(p * np.log(p)).sum()) if len(p) else 0.0]
    return f


def places(r):
    """Log-probability, margin and entropy of every written token at its own place; places that weren't written are missing."""
    out = np.full((3, CAP), np.nan)
    for row, k in zip(out, ("logp", "margin", "entropy")): row[:len(r[k])] = r[k]
    return np.r_[out.ravel(), np.arange(CAP) < len(r["logp"])]


def figures(r):
    """The digits of the answer at their places, counted from the left, from the right and after the point."""
    whole, _, part = format(abs(Decimal(str(r["value"]))), "f").partition("."); x = np.zeros((3, CAP, 10))
    for row, d in zip(x, (whole, whole[::-1], part)):
        for i, c in enumerate(d[:CAP]): row[i, int(c)] = 1
    return x.ravel()


def numbers(q):
    out = [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*\.?\d*", q) if x.strip(",.")]
    return out + [float(WORDS[w]) for w in re.findall(r"[a-z]+", q.lower()) if w in WORDS]


def steps(a, b):
    yield a + b; yield a - b; yield b - a; yield a * b
    if b: yield a / b
    if a: yield b / a


def textual(r):
    v, ns = float(r["value"]), numbers(r["question"])[:12]
    near = lambda x: abs(x - v) < 1e-6 * max(1, abs(v))
    pairs = list(itertools.combinations(range(len(ns)), 2))
    hit1 = sum(near(x) for i, j in pairs for x in steps(ns[i], ns[j]))
    hit2 = sum(near(x) for i, j in pairs for y in steps(ns[i], ns[j])
               for k in range(len(ns)) if k not in (i, j) for x in steps(y, ns[k]))          # places, so equal numbers count apart
    spot = [i for i, x in enumerate(ns) if near(x)]; total = sum(ns); product = float(np.prod(ns)) if ns else 0.0
    big = max([abs(n) for n in ns] or [1]) or 1
    s = str(int(abs(v))); q = r["question"].lower()
    return [np.log1p(abs(v)), np.log((abs(v) + 1) / (big + 1)), len(s), len(s) - len(s.rstrip("0")), int(s[0]), v % 2,
            v % 5 == 0, v == int(v), v < 0, bool(spot), spot[0] == 0 if spot else False, spot[-1] == len(ns) - 1 if spot else False,
            near(total), near(product), sum(x > abs(v) for x in ns), min(hit1, 5), min(hit2, 20), hit1 + hit2 == 0, len(ns),
            q.count("%") + q.count("percent"), q.count("$"), q.count("each"), q.count(" than "), q.count("/"),
            q.count("."), len(q)]


def words(q):
    w = re.sub(r"\d[\d,]*\.?\d*", " # ", q.lower()); w = re.findall(r"[a-z]+|#", w)
    return w + [a + " " + b for a, b in zip(w, w[1:])] + [f"#{x:g}" for x in numbers(q)]         # the numbers themselves, too


def bag(rows, size=2 ** 14):
    x = np.zeros((len(rows), size), np.float32)
    for i, r in enumerate(rows):
        for w in words(r["question"]):
            x[i, int(hashlib.md5(w.encode()).hexdigest()[:8], 16) % size] += 1
    return np.log1p(x)


# ---------- blocks of evidence: every scale comes from the fitting rows ----------
class Block:
    """Similarity of any rows to the fitting rows, from one view of the evidence. Missing values take the mean of the fitting rows that have one."""
    def __init__(self, x, kind):
        x = np.asarray(x, np.float64); self.kind = kind
        if kind == "count":
            self.idf = np.log((1 + len(x)) / (1 + (x > 0).sum(0))); self.z = self.put(x); self.size = float((self.z ** 2).sum(1).mean()); return
        have = np.isfinite(x); z = np.where(have, x, 0); self.mu = z.sum(0) / np.maximum(have.sum(0), 1)
        self.sd = np.where(have, x, self.mu).std(0); self.keep = self.sd > 1e-9; self.z = self.put(x)
        s = (self.z ** 2).sum(1); self.size = float(s.mean())
        if kind == "bell": self.size = float(np.median(self.gaps(self.z[:1500], self.z[:1500]))) + 1e-9

    def put(self, x):
        x = np.asarray(x, np.float64)
        if self.kind == "count":
            z = x * self.idf; return (z / np.maximum(np.linalg.norm(z, axis=1, keepdims=True), 1e-9)).astype(np.float32)
        z = np.where(np.isfinite(x), x, self.mu)
        return np.clip((z[:, self.keep] - self.mu[self.keep]) / self.sd[self.keep], -6, 6).astype(np.float32)

    @staticmethod
    def gaps(a, b): return np.maximum((a ** 2).sum(1)[:, None] + (b ** 2).sum(1)[None] - 2 * a @ b.T, 0)

    def like(self, x):
        z = self.put(x); return np.exp(-self.gaps(z, self.z) / self.size) if self.kind == "bell" else z @ self.z.T / self.size


VIEWS = dict(o=("line", "O"), O=("bell", "O"), p=("line", "O0"), P=("bell", "O0"), q=("line", "Q"), Q=("bell", "Q"), t=("line", "T"), w=("count", "W"),
             n=("bell", "O", "T"), m=("bell", "O0", "T"), d=("line", "D"), D=("bell", "D", "Q"))


def view(data, name):
    if name[0] == "h": return data["H"][:, int(name[1:])]
    keys = VIEWS[name][1:]; return data[keys[0]] if len(keys) == 1 else np.concatenate([data[k] for k in keys], 1)


def solve(k, y, ridge):
    mu = y.mean(); a = k.astype(np.float64); a[np.diag_indices(len(y))] += ridge
    c = np.linalg.cholesky(a); return mu, np.linalg.solve(c.T, np.linalg.solve(c, y - mu))


def platt(s, y):
    """Two numbers that turn scores into probabilities, by Newton's method, slightly held back."""
    m, d = s.mean(), s.std() + 1e-9; x = np.c_[(s - m) / d, np.ones(len(s))]; b = np.zeros(2)
    for _ in range(50):
        p = 1 / (1 + np.exp(-x @ b)); g = x.T @ (p - y) + 1e-3 * b
        h = (x * (p * (1 - p))[:, None]).T @ x + 1e-3 * np.eye(2); step = np.linalg.solve(h, g); b -= step
        if abs(step).max() < 1e-9: break
    return float(m), float(d), float(b[0]), float(b[1])


def need(right, what):
    if not right: raise ValueError(what)


def checked(data, group, valid):
    n = len(group); ok = np.asarray(valid); need(np.isin(ok, (0, 1)).all(), "validity must be 0 or 1"); ok = ok.astype(bool)
    need(len(ok) == n and all(len(v) == n for v in data.values()), "lengths differ")
    need(all(np.isfinite(v[ok]).all() for k, v in data.items() if k != "Q"), "evidence is not finite")
    q = data["Q"].reshape(n, 4, CAP)[ok]; need((np.isfinite(q[:, :3]) == (q[:, 3:] == 1)).all(), "a written token lacks a value")
    return ok


ARMS = ("O", "O+T", "O+H", "O+T+H", "O+T, no extras", "log-probability")


class Fit:
    """Chooses and fits every arm on the fitting rows alone. Afterwards it only predicts: it takes no marks any more."""
    def __init__(self, data, y, group, valid):
        ok = checked(data, group, valid); y = np.asarray(y, float); need(len(y) == len(ok) and np.isin(y, (0, 1)).all(), "marks must be 0 or 1")
        data = {k: v[ok] for k, v in data.items()}; self.y = y[ok]; self.part = np.array([int(order(f"inner:{g}")[:8], 16) % 4 for g, v in zip(group, ok) if v])
        need(len(set(self.part.tolist())) == 4, "four inner folds are needed")
        self.layers = data["H"].shape[1]; self.blocks, self.k = {}, {}
        for name in (*VIEWS, *(f"h{j}" for j in range(self.layers))):
            self.blocks[name] = Block(view(data, name), "line" if name[0] == "h" else VIEWS[name][0]); self.k[name] = self.blocks[name].like(view(data, name))
        o, ot = self.grow("o", "O", "n"); _, bare = self.grow("p", "P", "m")
        self.choice = {"O": o, "O+T": ot, "O+H": self.states(o), "O+T+H": self.states(ot), "O+T, no extras": bare}; self.final = {}
        for arm, (mix, ridge) in self.choice.items():
            mu, w = solve(self.mixed(self.k, mix), self.y, ridge); self.final[arm] = (mu, w, platt(self.held(mix, ridge), self.y))
        del self.k

    @staticmethod
    def mixed(k, mix): return sum(v * k[b] for b, v in mix.items() if v)

    def held(self, mix, ridge):
        k, p = self.mixed(self.k, mix), np.zeros(len(self.y))
        for f in range(4):
            te, tr = np.flatnonzero(self.part == f), np.flatnonzero(self.part != f); mu, w = solve(k[np.ix_(tr, tr)], self.y[tr], ridge); p[te] = mu + k[np.ix_(te, tr)] @ w
        return p

    def best(self, tries): return min(tries, key=lambda t: float(((self.held(*t) - self.y) ** 2).mean()))

    def join(self, base, more, stretch=(1.0, 2.0)):
        """A block joins only if the inner folds say that it lowers the squared error."""
        mix, r = base; return self.best([base] + [({**mix, **m}, r * s) for m in more for s in stretch])

    def grow(self, a, b, both):
        first = self.best([({a: 1.0, b: v}, r) for v in (0, 1.0) for r in (0.1, 0.3, 1.0, 3.0)])
        first = self.join(first, [dict(q=u, Q=v) for u, v in ((0.5, 0), (0, 0.5), (0.5, 0.5), (0, 2.0), (2.0, 2.0))])
        second = self.join(first, [{both: v, "t": v / 2, "w": u} for v in (0.5, 2.0) for u in (0.5, 2.0)])
        return first, self.join(second, [dict(d=u, D=v) for u, v in ((0.5, 0), (0, 0.5), (0.5, 0.5), (0, 2.0))])

    def states(self, base): return self.join(base, [{f"h{j}": v} for j in range(self.layers) for v in (0.5, 2.0)])

    def predict(self, data, group, valid):
        """Probability of being wrong for new rows. No marks go in. Invalid answers get 1: they stand first on every list anyway."""
        ok = checked(data, group, valid); p = {a: np.ones(len(ok)) for a in ARMS}; data = {k: v[ok] for k, v in data.items()}
        used = {b for mix, _ in self.choice.values() for b, v in mix.items() if v}; k = {b: self.blocks[b].like(view(data, b)) for b in used}
        for arm, (mu, w, (m, d, slope, base)) in self.final.items():
            p[arm][ok] = 1 / (1 + np.exp(-(slope * (mu + self.mixed(k, self.choice[arm][0]) @ w - m) / d + base)))
        p["log-probability"][ok] = -data["O"][:, 0]                                   # the raw sum, no fit
        need(all(np.isfinite(v).all() for v in p.values()), "a score is not a finite number"); return p


# ---------- lists and verdict: only for rows that no fit has seen ----------
def top(score, valid, tie, k):
    return np.lexsort((tie, -score, valid))[:k]                    # invalid answers first, then the highest scores


def lead(p, y, valid, tie, a, b, rows):
    k = int(SHARE * len(rows)); v, t, w = valid[rows], tie[rows], y[rows]         # rounded down: never more than a quarter
    return (int(np.count_nonzero(w[top(p[a][rows], v, t, k)])) - int(np.count_nonzero(w[top(p[b][rows], v, t, k)]))) / k


def bounds(p, y, valid, tie, group, a, b, reps=4000, seed=SEED):
    """Draws whole groups with replacement and ranks again each time. A row's place in the order is fixed, so places can stand for scores."""
    rng = np.random.default_rng(seed); g = {}; n = len(y); wrong = np.asarray(y) > 0; place = []
    for arm in (a, b): q = np.empty(n, int); q[top(p[arm], valid, tie, n)] = np.arange(n); place.append(q)
    def caught(q, rows, k): return int(np.count_nonzero(wrong[rows[np.argpartition(q[rows], k - 1)[:k]]]))
    for i, x in enumerate(group): g.setdefault(x, []).append(i)
    g = sorted((np.array(v) for v in g.values()), key=len); lone = np.array([v[0] for v in g if len(v) == 1], int); more = [v for v in g if len(v) > 1]; draws = []
    for _ in range(reps):
        j = rng.integers(len(g), size=len(g)); one = j[j < len(lone)]
        rows = np.concatenate([lone[one], *(more[i - len(lone)] for i in j[j >= len(lone)])]); k = int(SHARE * len(rows))
        draws.append((caught(place[0], rows, k) - caught(place[1], rows, k)) / k)
    return tuple(np.quantile(draws, (0.05, 0.95)))


def verdict(p, y, valid, tie, group, reps=4000):
    y, valid, tie = np.asarray(y, float), np.asarray(valid, int), np.asarray(tie); n = np.arange(len(y)); out = {}
    need(np.isin(y, (0, 1)).all() and np.isin(valid, (0, 1)).all() and y[valid == 0].all(), "marks and validity must be 0 or 1, and an invalid answer is wrong")
    need(len(set(tie.tolist())) == len(y) == len(valid) == len(group) and set(p) == set(ARMS) and all(len(v) == len(y) and np.isfinite(v).all() for v in p.values()), "IDs or scores are not usable")
    for rival in ("O+T", "O", "O+T, no extras", "log-probability"):
        lo, hi = bounds(p, y, valid, tie, group, "O+T+H", rival, reps)
        out[rival] = dict(lead=lead(p, y, valid, tie, "O+T+H", rival, n), low=float(lo), high=float(hi))
    need(all(-1 <= x <= 1 for v in out.values() for x in v.values()), "a lead lies outside -1 to 1")
    word = "pass" if all(v["low"] > MARGIN for v in out.values()) else "no useful gain" if out["O+T"]["high"] < MARGIN else "open"
    return word, out


def table(rows):
    """Evidence for every row; an invalid answer (value None) gets a row of zeros that no fit uses."""
    if len({r["id"] for r in rows}) != len(rows): raise ValueError("an ID appears twice")
    if any(not len(r["logp"]) == len(r["margin"]) == len(r["entropy"]) <= CAP for r in rows if r["value"] is not None): raise ValueError("values per token don't fit")
    def fill(f):
        got = [None if r["value"] is None else f(r) for r in rows]; size = len(next(g for g in got if g is not None))
        return np.array([[0.0] * size if g is None else g for g in got], float)
    return dict(O=fill(ordinary), O0=fill(lambda r: ordinary(r, False)), T=fill(textual), Q=fill(places), D=fill(figures), W=bag(rows))
