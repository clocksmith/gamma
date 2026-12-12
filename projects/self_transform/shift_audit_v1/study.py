"""MovieLens streaming. All predictions are made before reveal, at the same two support sizes."""

import json
import time
import resource
import numpy as np

N = 1682
SHOTS = (5, 15)
SCALE = 4096


def dev(seed=4242):
    d = np.loadtxt("dev.tsv", dtype=int)
    rng = np.random.default_rng(seed)
    out = []
    for uid in rng.permutation(np.arange(1, 301)):
        rows = rng.permutation(d[d[:, 0] == uid])
        out.append(
            dict(user=int(uid), items=(rows[:, 1] - 1).tolist(), y=rows[:, 2].tolist())
        )
    return out


class State:
    """Online item and pair moments. Row i col j means i conditioned on seeing j."""

    def __init__(self):
        self.n = 0
        self.appearance = np.zeros(N)
        self.total = np.zeros(N)
        self.corrected = np.zeros(N)
        self.energy = np.zeros(N)
        self.mass = np.zeros(N)
        self.C, self.R, self.P, self.V, self.E = [
            np.zeros((N, N), dtype="f") for _ in range(5)
        ]

    def mean(self):
        mu = (self.total.sum() + 3.5 * 20) / (self.appearance.sum() + 20)
        return (self.corrected + mu * 6) / (self.appearance + 6)

    def add(self, i, y):
        m = self.mean()[i]
        e = y - m
        b = e.sum() / (len(i) + 7)
        r = e - b
        self.n += 1
        self.appearance[i] += 1
        self.total[i] += y
        self.corrected[i] += y - b
        self.energy[i] += r**2
        self.mass[i] += np.log(len(i) / 100)
        idx = np.ix_(i, i)
        self.C[idx] += 1
        self.R[idx] += r[:, None]
        self.P[idx] += np.outer(r, r)
        self.V[idx] += (r * r)[:, None]
        self.E[idx] += y[:, None]

    def features(self, s, y, t):
        # t only indexes independent output coordinates; no query-set statistics.
        n = len(s)
        m = self.mean()
        pop = self.appearance
        mu = self.total.sum() / max(1, pop.sum())
        raw = (self.total + 6 * mu) / (pop + 6)
        b = (y - m[s]).sum() / (n + 5)
        r = y - m[s] - b

        def block(a):
            return a[np.ix_(t, s)].astype(float)

        c = block(self.C)
        dot = block(self.P)
        left = block(self.R)
        right = block(self.R.T)
        den = np.sqrt((block(self.V) + 1) * (block(self.V.T) + 1))
        # local residual association, signed approach to support, exposure
        cov = (dot - left * right / (c + 6)) / (c + 10)
        cos = dot / den * c / (c + 20)
        base = m[t] + b
        sim = cos @ r / (np.abs(cos).sum(1) + 1)
        exposure = (block(self.E) - c * raw[t, None]) / (c + 12)
        uncommon = np.log((pop[s] + 5) / (self.n + 10))
        activity = self.mass / (pop + 8)
        co = np.log((c + 4) / ((pop[t, None] * pop[s] + 1) / (self.n + 1) + 4))
        # support-only jackknife: reliability of inferring an individual's taste
        sc = self.C[np.ix_(s, s)]
        sk = self.P[np.ix_(s, s)] / (sc + 12)
        np.fill_diagonal(sk, 0)
        err = sk @ r
        agree = (r @ err) / (r @ r + 0.5)
        lam = 1 + np.linalg.norm(sk, 2)
        shrink = np.linalg.solve(sk + np.eye(n) * lam, r)
        # joint corrections inferred from previous users' co-ratings
        rr = y - y.mean()
        std = (np.sum(r * r) + 5) / (n + 5) - 1
        popgap = uncommon.mean() + 1.5
        a = activity[s].mean()
        k = cov @ shrink
        u = (left / (c + 10)).sum(1)
        h = co.mean(1)
        ma = m[t] - mu
        v = self.energy[t] / (pop[t] + 10)
        fields = [
            ma * 0 + 1,
            ma,
            raw[t] - m[t],
            1 / (pop[t] + 5) ** 0.5,
            activity[t],
            b,
            std,
            a,
            popgap,
            ma * b,
            ma * std,
            ma * popgap,
            ma * a,
            ma * y.mean() - 3.5 * ma,
            v,
            v * b,
            h,
            h * ma,
            co @ rr / n,
            co @ r / n,
            sim,
            k,
            (cos @ r),
            (dot / (c + 10)) @ rr,
            u,
            (right / (c + 10)) @ rr,
            exposure.sum(1),
            (left / (c + 10)) @ rr,
            exposure @ rr,
            agree * k,
            agree * u,
            agree * ma,
            (co @ rr / n) * std,
            (co @ rr / n) * b,
            (co @ rr / n) * ma,
            k * b,
            k * std,
            u * std,
            u * b,
            activity[t] * a,
            h * popgap,
            h * b,
            (co @ uncommon) / n,
            ((c > 0).sum(1) / n),
            (v - 1) * std,
            (pop[s] @ rr) / (self.n * n),
            r.mean(),
            rr @ rr / n,
        ]
        x = np.column_stack(np.broadcast_arrays(*fields))
        return base, x, sim


class Rule:
    def __init__(self, reg, mode):
        self.reg = reg
        self.mode = mode
        self.G = None

    def step(self, x, y, after):
        if self.G is None:
            self.G = np.eye(x.shape[1]) * self.reg
            self.w = np.zeros(x.shape[1])
            self.m = self.w.copy()
            self.v = self.w.copy()
            self.age = 0
        self.age += 1
        # Equal user weighting. Scale batch by 100 for regularization units.
        d = x.T @ (y - x @ self.w) * (100 / len(y))
        h = (x.T @ x) * (100 / len(y))
        if self.mode.startswith("adam"):
            lr = float(self.mode[4:])
            self.m = 0.9 * self.m + 0.1 * d
            self.v = 0.999 * self.v + 0.001 * d * d
            self.w += (
                lr
                * self.m
                / (1 - 0.9**self.age)
                / (np.sqrt(self.v / (1 - 0.999**self.age)) + 1e-8)
            )
            return
        if after and self.mode == "static":
            return
        if not after or self.mode != "fixed":
            self.G += h
        # fixed keeps the inverse metric at fork. Diminishing steps in both.
        if not after:
            self.start = self.age
        shrink = self.start / self.age if after and self.mode == "fixed" else 1.0
        self.w += shrink * np.linalg.solve(self.G, d)


def apply(base, edit):
    # Integer translation on an independent coordinate of a weight vector.
    # Support and proposer are unchanged until inverse has executed.
    z = np.rint(base * SCALE).astype(np.int32)
    delta = np.rint(edit * SCALE).astype(np.int32)
    assert np.all((z >= -32768) & (z <= 32767)) and np.all(
        (z.astype("i8") + delta >= -32768) & (z.astype("i8") + delta <= 32767)
    )
    w = z.astype(np.int16)
    w += delta.astype("i2")
    out = np.clip(w / SCALE, 1, 5)
    w -= np.rint(edit * SCALE).astype("i2")
    assert np.array_equal(w, z)
    return out


def run(events, fork, config, path):
    state = State()
    rules = {
        k: {n: Rule(reg, mode) for n in SHOTS} for k, (reg, mode) in config.items()
    }
    results = {k: [] for k in [*config, "bias", "knn"]}
    raw = []
    timer = time.perf_counter()
    clock = {k: 0.0 for k in ["features", "observe", *config]}
    for j, event in enumerate(events):
        i = np.array(event["items"])
        y = np.array(event["y"], dtype=float)
        after = j >= fork
        t = i[15:]
        pend = []
        if j == fork:
            anchor = {n: rules["live"][n].w.copy() for n in SHOTS}
            assert np.array_equal(anchor[5], rules["fixed"][5].w)
        if j >= 5:
            pred = {k: dict(user=event["user"]) for k in results}
            for n in SHOTS:
                tic = time.perf_counter()
                base, x, sim = state.features(i[:n], y[:n], t)
                clock["features"] += time.perf_counter() - tic
                pend.append((n, base, x))
                if after:
                    preds = dict(
                        bias=np.clip(base, 1, 5), knn=np.clip(base + sim, 1, 5)
                    )
                    for k, f in rules.items():
                        tic = time.perf_counter()
                        preds[k] = apply(base, x @ f[n].w)
                        clock[k] += time.perf_counter() - tic
                    for k, v in preds.items():
                        pred[k]["p" + str(n)] = v.tolist()
            if after:
                for k in pred:
                    results[k].append(pred[k])
            # Reveal the rest of this user's history only after both predictions.
            for n, base, x in pend:
                for k, f in rules.items():
                    tic = time.perf_counter()
                    f[n].step(x, y[15:] - base, after)
                    clock[k] += time.perf_counter() - tic
            if after:
                raw.append(
                    {
                        k: [
                            np.mean((np.array(v["p" + str(n)]) - y[15:]) ** 2)
                            for n in SHOTS
                        ]
                        for k, v in pred.items()
                    }
                )
        tic = time.perf_counter()
        state.add(i, y)
        clock["observe"] += time.perf_counter() - tic
    metrics = {k: np.mean([v[k] for v in raw], axis=0).tolist() for k in results}
    summary = dict(
        mse=metrics,
        wall=time.perf_counter() - timer,
        timers=clock,
        highwater=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        pairs=int(sum(len(e["items"]) - 15 for e in events[fork:])),
        users=len(raw),
    )
    print(json.dumps(summary), flush=True)
    if path:
        with open(path + ".json", "x") as f:
            json.dump(results, f)
        with open(path + ".timing.json", "x") as f:
            json.dump(summary, f, indent=2)
    return metrics


if __name__ == "__main__":
    config = {"live": (400, "live"), "fixed": (400, "fixed"), "static": (400, "static")}
    for a in [0.001, 0.003, 0.01, 0.03]:
        config["adam" + str(a)] = (0, "adam" + str(a))
    for a in [2, 20, 100, 1000, 4000]:
        config["ridge" + str(a)] = (a, "live")
    for seed in [4242, 109, 501]:
        run(dev(seed), 120, config, None)
