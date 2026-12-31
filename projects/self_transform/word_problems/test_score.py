import sys, time
from decimal import Decimal
import numpy as np
import score as S

# ---------- the parser ----------
good = {"42": 42, " 42.": 42, "$1,250": 1250, "-7": -7, "3.50": Decimal("3.50"), "$ 12": 12, "0": 0, "1250": 1250}
bad = ["", "42 apples", "x = 42", "4 2", "1,25", "42 or 43", "42%", "forty", "12..", "1.2.3", "$", "-", "1,2500"]
assert all(S.parse(k) == v for k, v in good.items()) and all(S.parse(k) is None for k in bad)
assert S.parse("42", ended=False) is None
print("parser: ok")

# ---------- the evidence ----------
r = dict(id="a", question="Tom has 2 cats, 2 dogs and 3 birds.", value="8.0", logp=[-.1, -.4, -.2, -.3], margin=[1, 2, 3, 4], entropy=[.1, .2, .3, .4],
         yes_no=.3, samples=["8", "8.00", None, "9"])
turned = {**r, "logp": [-.1, -.2, -.4, -.3]}
assert S.ordinary(r) == S.ordinary(turned) and not np.array_equal(S.places(r), S.places(turned), equal_nan=True)     # a reviewer's gap: only the order differs
assert S.ordinary(r)[14:16] == [2, 3]                                          # 8 and 8.00 are one kind; two samples agree
assert S.textual(r)[16] >= 1                                                   # 2 x 3 + 2 is found although 2 stands twice
assert not np.array_equal(S.figures(r), S.figures({**r, "value": 80})) and not np.array_equal(S.figures({**r, "value": 12}), S.figures({**r, "value": 21}))
assert "#3" in S.words(r["question"]) and "# birds" in S.words(r["question"])
for broken in ([r, r], [{**r, "margin": [1, 2, 3]}], [{**r, "logp": [0] * 13, "margin": [0] * 13, "entropy": [0] * 13}]):
    try: S.table(broken); raise SystemExit("a broken table was accepted")
    except ValueError: pass
print("evidence: ok")

# ---------- made-up rows, shaped like the real ones ----------
def rows(n, rng):
    names = "anna ben carla dan ella finn gina hugo".split(); things = "apples books coins cups pens stamps shells".split()
    out = []
    for i in range(n):
        a, b, c = (int(x) for x in rng.integers(2, 90, 3)); hard = rng.random()
        q = f"{names[i % 8]} has {a} {things[i % 7]} and buys {b} more. Then each of {c} friends takes {'twice' if hard > .5 else 'half'} as many. How many are left?"
        k = 4; lp = -rng.exponential(.2 + hard, k); v = int(rng.choice([a + b, a * b, a + b - c, int(rng.integers(1, 5000))]))
        out.append(dict(id=f"m{i}", question=q, value=v, logp=lp.tolist(), margin=rng.exponential(2, k).tolist(), entropy=rng.exponential(.5, k).tolist(),
                        yes_no=float(rng.normal()), samples=[v if rng.random() < .6 else int(rng.integers(1, 99)) for _ in range(8)]))
    return out

def setting(kind, n=2600, dim=120, seed=1):
    rng = np.random.default_rng(seed); r = rows(n, rng); d = S.table(r); norm = lambda x: (x - x.mean()) / x.std()
    z, t, hidden = norm(-d["O"][:, 0]), norm(d["T"][:, 1]), rng.normal(size=n); turn = np.sign(d["Q"][:, 1] - d["Q"][:, 2])
    y = (z + .8 * t + {"signal": 1.6 * hidden, "order": 2.5 * turn}.get(kind, 0) + rng.logistic(size=n) > 0).astype(float)
    h = rng.normal(size=(n, 2, dim)); way = np.random.default_rng(0).normal(size=dim); way /= np.linalg.norm(way)
    plant = {"signal": hidden, "text": t, "order": turn}.get(kind)
    if plant is not None: h[:, 1] += 3 * plant[:, None] * way
    if kind == "copy": h[:, 0, 0] = z; h[:, 1, 0] = z
    d["H"] = h.astype(np.float16)
    group = np.array([f"g{i // 2 if i < 40 or i > n - 40 else i}" for i in range(n)]); valid = np.ones(n, int); tie = np.array([S.order(x["id"]) for x in r])
    return d, y, group, valid, tie

CUT = 1000
def cut(d, a): return {k: v[a] for k, v in d.items()}
def run(kind):
    d, y, group, valid, tie = setting(kind); a, b = slice(0, CUT), slice(CUT, None); t = time.time()
    fit = S.Fit(cut(d, a), y[a], group[a], valid[a]); p = fit.predict(cut(d, b), group[b], valid[b]); w, o = S.verdict(p, y[b], valid[b], tie[b], group[b], 1000)
    print(f"{kind:7}", w, {k: tuple(round(v[x], 3) for x in ("lead", "low", "high")) for k, v in o.items()}, f"{time.time() - t:.0f} s", flush=True)
    return w, o, fit, (d, y, group, valid, tie, p)

w, o, fit, _ = run("signal"); assert w == "pass" and "h1" in fit.choice["O+T+H"][0]
w, o, fit, _ = run("order"); assert w != "pass" and o["O+T"]["low"] <= 0                                           # the rival sees the order, too
w, o, fit, _ = run("text"); assert w != "pass" and o["O"]["lead"] > o["O+T"]["lead"]
w, o, fit, _ = run("copy"); assert w != "pass"
w, o, fit, keep = run("none"); assert w != "pass"

# ---------- frozen: prediction takes no marks, and one row's score doesn't depend on the others ----------
d, y, group, valid, tie, p = keep; b = np.arange(CUT, len(y)); some = b[::7]
q = fit.predict(cut(d, some), group[some], valid[some]); assert all(np.allclose(p[a][::7], q[a], atol=1e-6) for a in S.ARMS)
assert "y" not in S.Fit.predict.__code__.co_varnames[:4] and not hasattr(fit, "k")
raw = np.argsort(p["log-probability"], kind="stable"); assert np.array_equal(raw, np.argsort(-d["O"][b, 0], kind="stable")); print("frozen fit, raw log-probability: ok")

# ---------- invalid answers stand first on every list, teach nothing, and cancel in the lead ----------
v2 = valid.copy(); v2[:30] = 0; v2[CUT:CUT + 30] = 0; y2 = y.copy(); y2[v2 == 0] = 1; d2 = {k: v.copy() for k, v in d.items()}; d2["O"][v2 == 0] = 0; d2["Q"][v2 == 0] = 0
d3 = {k: v.copy() for k, v in d2.items()}; d3["H"][v2 == 0] = 9; d3["T"][v2 == 0] = 5; a = slice(0, CUT)
two = [S.Fit(cut(e, a), y2[a], group[a], v2[a]).predict(cut(e, b), group[b], v2[b]) for e in (d2, d3)]; k = int(S.SHARE * len(b))
assert all(np.array_equal(two[0][m], two[1][m]) for m in S.ARMS) and all(set(range(30)) <= set(S.top(two[0][m], v2[b], tie[b], k)) for m in S.ARMS)
assert int(S.SHARE * 1319) == 329; print("invalid answers first and without influence, K rounded down: ok")

# ---------- the fast bounds equal the plain ones ----------
def plain(a, b, reps, seed):
    rng = np.random.default_rng(seed); g = {}; [g.setdefault(x, []).append(i) for i, x in enumerate(group[CUT:])]; g = sorted((np.array(v) for v in g.values()), key=len)
    return tuple(np.quantile([S.lead(two[0], y2[CUT:], v2[CUT:], tie[CUT:], a, b, np.concatenate([g[i] for i in rng.integers(len(g), size=len(g))])) for _ in range(reps)], (.05, .95)))
assert plain("O+T", "O", 200, 3) == S.bounds(two[0], y2[b], v2[b], tie[b], group[b], "O+T", "O", 200, 3); print("bounds: ok")

# ---------- wrong input is refused ----------
def refuses(f, what):
    try: f()
    except ValueError as e: assert what in str(e), e; return
    raise SystemExit("accepted: " + what)
nan = {**cut(d, b), "H": np.full_like(d["H"][b], np.nan)}; hole = cut(d, b); hole["Q"] = hole["Q"].copy(); hole["Q"][3, 1] = np.nan
refuses(lambda: fit.predict(nan, group[b], valid[b]), "finite"); refuses(lambda: fit.predict(hole, group[b], valid[b]), "lacks a value")
refuses(lambda: S.Fit(cut(d, a), y[a] * 2, group[a], valid[a]), "0 or 1"); refuses(lambda: S.verdict({**p, "O": p["O"] * np.nan}, y[b], valid[b], tie[b], group[b], 9), "usable")
refuses(lambda: S.verdict(p, y[b], valid[b], np.array(["x"] * len(b)), group[b], 9), "usable")
# marks as whole numbers without a sign must not turn a loss into a win (a reviewer's second reversal)
n = 400; m = np.r_[np.ones(100), np.zeros(300)]; worst = {a: m * 1.0 for a in S.ARMS}; worst["O+T+H"] = -m
for kind in (np.uint8, bool, float): assert S.verdict(worst, m.astype(kind), np.ones(n, int), np.array([str(i) for i in range(n)]), [str(i) for i in range(n)], 50)[1]["O+T"]["lead"] == -1
print("wrong input refused, unsigned marks safe: ok\nALL OK")
