"""Fit boundaries independently of labels, then rank the labels of proposed spans."""

import json
import sys
from hashlib import sha256
from math import sqrt
from pathlib import Path

import numpy as np
import torch as t
from call_language import Language
from desk_serve import load
from desks import INPUT, JUDGE, TOKEN, key
from field_data import states
from ranges import best, grid, packed, partition, spans
from read_grade import records
from retrieve_subject import DOM, fitgroups
from trials_report import grades


def kbest(weights, amount, n, keep=8):
    import heapq

    # All paths have a unique last right edge. Include each empty prefix exactly once.
    previous = [[(0.0, ())] for _ in range(n + 1)]
    full = []
    for k in range(4):
        cur = [[]]
        for j in range(n):
            ends = [(s + weights[i][j], z + ((i, j),)) for i in range(j + 1) for s, z in previous[i]]
            cur.append(heapq.nlargest(keep, cur[-1] + ends))
        full.extend((s + amount[k], z) for s, z in cur[n])
        previous = cur
    ans = heapq.nlargest(keep, full)
    assert len({z for s, z in ans}) == len(ans)
    return ans


def phrase_inputs(train, tests, bank):
    items = [("", r) for r in train + tests]
    features = []
    for h in bank:
        _, mu = packed(items[: len(train)], h)
        b, _ = packed(items, h, mu)
        x = b["words"]
        k, p, q = b["k"], b["start"], b["end"]
        width = q - p + 1
        features.append(x)
    row = t.where(k < len(train))[0]
    n = len(row)
    m = len(train)
    sub = {key: b[key][:n] for key in ["k", "l", "r"]}
    sub["n"] = b["n"][:m]
    ranks = {
        (int(i), int(j), int(z)): p
        for p, (i, j, z) in enumerate(zip(b["k"].tolist(), b["l"].tolist(), b["r"].tolist()))
    }
    ground = [
        (ranks[i, j, z], name, train[i]["action"]) for i in range(m) for j, z, name in spans(train[i])
    ]
    gold = t.tensor([p for p, _a, _b in ground])
    counts = t.tensor([len(r["args"]) - 1 for r in train])
    return b, sub, features, ground, gold, counts, width


def boundary(train, tests, bank, reg=0.01):
    b, sub, features, ground, gold, counts, width = phrase_inputs(train, tests, bank)
    tr = len(sub["k"])
    m = len(train)
    # Learn one conditional distribution over all nonintersecting sets of 1..4 *untyped* spans.
    ids = (
        t.cat(
            [
                width[:, None].clamp(max=7) == t.arange(1, 8)[None, :],
                t.ones(len(width), 1, dtype=t.bool),
            ],
            1,
        ).float()
        * 0.5
    )
    p = [t.zeros(5 * 2304, requires_grad=True) for _ in bank] + [
        t.zeros(8, requires_grad=True),
        t.zeros(4, requires_grad=True),
    ]
    k = b["k"]
    l = b["start"] == b["b"][k]
    r = b["end"] + 1 == b["b"][k] + b["n"][k]

    def score(n):
        raw = sum(x @ v.view(5, -1).T for x, v in zip(features, p))
        a = b["start"][:n]
        c = b["end"][:n]
        total = t.nn.functional.pad(raw[:, 2].cumsum(0), (1, 0))
        inside = raw[a, 0] + raw[c, 1] + (total[c + 1] - total[a]) / width[:n]
        outside = raw[a - 1, 3] * ~l[:n] + raw[(c + 1).clamp(max=len(raw) - 1), 4] * ~r[:n]
        return (inside + outside) / sqrt(5 * len(bank)) + ids[:n] @ p[-2]

    zero = t.zeros((m, 1))
    op = t.optim.LBFGS(p, max_iter=50, history_size=7, line_search_fn="strong_wolfe")

    def step():
        op.zero_grad(set_to_none=True)
        s = score(tr)
        objective = (
            partition(zero, grid(sub, s[:, None]), p[-1]).sum() - s[gold].sum() - p[-1][counts].sum()
        )
        loss = objective + reg * 0.5 * sum(v.square().sum() for v in p)
        loss.backward()
        return loss

    op.step(step)
    s = score(len(width)).detach()
    tab = grid(b, s[:, None]).tolist()
    fill = grid(b, t.zeros((len(width), 1))).tolist()
    count = p[-1].tolist()
    ans = []
    for i, x in enumerate(tests, start=m):
        result = best([0.0], tab[i], fill[i], count, len(x["text"].split()))[-1]
        chosen = kbest(tab[i][0], count, len(x["text"].split()), 16)
        assert chosen[0][1] == tuple((j, k) for j, k, _ in result)
        ans.append(chosen)
    return ans


def norm(x):
    return t.nn.functional.normalize(x, dim=1)


def at(h, rows, sp, mu):
    arr = []
    for r, (l, w) in zip(rows, sp, strict=True):
        X = norm(t.from_numpy(h[r["case"]][1:].copy()) - mu)
        a = t.zeros_like(X[0])
        arr.append(
            t.cat(
                [
                    X[l],
                    X[w],
                    X[l : w + 1].mean(0),
                    X[l - 1] if l > 0 else a,
                    X[w + 1] if w + 1 < len(X) else a,
                ]
            )
        )
    return t.stack(arr) / sqrt(5)


def roles(train, v, bank, zs, acts, domains):
    training = [(r, (i, j), s) for r in train for i, j, s in spans(r)]
    queries = [
        (r, (i, j))
        for r, z in zip(v, zs)
        for i, j in sorted(set(pair for _, js in z[:8] for pair in js))
    ]
    indexes = {(r["case"], ij): k for k, (r, ij) in enumerate(queries)}
    TR, TS, TY = zip(*training)
    QR, QS = zip(*queries)
    A = []
    B = []
    for h in bank:
        center = t.from_numpy(np.concatenate([h[r["case"]][1:] for r in train])).mean(0)
        A.append(at(h, TR, TS, center))
        B.append(at(h, QR, QS, center))
    N = len(A)
    aa = t.cat(A, 1) / sqrt(N)
    bb = t.cat(B, 1) / sqrt(N)
    # Add operation and domain profile as additive log-offsets, roles unseen with an operation still legal.
    dot = aa @ aa.T
    cor = bb @ aa.T
    N = len(aa)
    names = sorted(set(TY))
    truth = t.tensor([names.index(r) for r in TY])
    y = t.nn.functional.one_hot(truth).float()
    dist = cor @ t.linalg.solve(dot + t.eye(N) * 0.1, y)
    nn = norm
    cos = nn(bb) @ nn(aa).T
    k = (20 * cos).softmax(1) @ y
    freq = y.sum(0)
    act = t.tensor([[x["action"] == acts[q["case"]] for x in TR] for q in QR]).float() @ y
    dom = t.tensor([[DOM[x["action"]] == domains[q["case"]] for x in TR] for q in QR]).float() @ y
    bias = (act + 0.5).log() + 0.5 * (dom + 0.5).log() - 0.6 * (freq + 0.5).log()
    preds = {
        "ridge": 8 * dist + bias,
        "neighbors": (k + 0.0001).log() + bias,
        "mix": 5 * dist + 0.5 * (k + 0.0001).log() + bias,
    }

    return indexes, names, preds


def evaluate(v, zs, role):
    indexes, names, preds = role
    for r, z in zip(v, zs, strict=True):
        real = spans(r)
        wanted = tuple((i, j) for i, j, _ in real)
        path = next((i + 1 for i, (_, p) in enumerate(z) if p == wanted), 99)
        result = {}
        for mode, score in preds.items():
            ranks = []
            for i, j, name in real:
                idx = indexes.get((r["case"], (i, j)))
                if name not in names or idx is None:
                    ranks.append(99)
                else:
                    order = t.argsort(score[idx], stable=True, descending=True)
                    ranks.append(1 + int((order == names.index(name)).nonzero()[0, 0]))
            result[mode] = max(ranks)
        yield dict(case=key(r["case"]), path=path, role=result)


def probe(folder, source, study):
    raw = json.loads((folder / "slot-inputs.json").read_bytes())
    assert key(raw) == INPUT
    h = states(folder, source)
    pre = records(h, source, study, 6)
    for i in range(4):
        tr, val = fitgroups(raw, i)
        queries = [{k: r[k] for k in ("case", "text")} for r in val]
        choices = {}
        for depth, bank in (("early", [pre]), ("late", [h]), ("both", [pre, h])):
            proposals = boundary(tr, queries, bank)
            choices[depth] = proposals
        z = choices["early"]
        acts = {r["case"]: r["action"] for r in val}
        dom = {k: DOM[v] for k, v in acts.items()}
        for depth, bank in (("early", [pre]), ("late", [h]), ("both", [pre, h])):
            roles0 = roles(tr, queries, bank, z, acts, dom)
            graded = list(evaluate(val, z, roles0))
            yield dict(
                fold=i,
                depth=depth,
                typed=graded,
                other=[
                    next(
                        (
                            i + 1
                            for i, (_, p) in enumerate(path)
                            if p == tuple((a, b) for a, b, _ in spans(r))
                        ),
                        99,
                    )
                    for path, r in zip(choices[depth], val, strict=True)
                ],
            )


def firstdiff(source, reference, tokenizer, usual):
    from tokenizers import Tokenizer

    tasks = load(source)
    ref = json.loads(reference.read_bytes())
    assert key(ref) == JUDGE and sha256(tokenizer.read_bytes()).hexdigest() == TOKEN
    wanted = {x["case"]: x for x in ref["dev"]}
    lang = Language(Tokenizer.from_file(str(tokenizer)), tasks)
    names = {lang.text(seq) for seq in lang.labels}
    logs, g = grades("usual01")
    out = {}
    for event in logs:
        if event["event"] != "decode":
            continue
        arm = event["arm"]
        body = (usual / (arm + ".private")).read_bytes()
        assert sha256(body).hexdigest() == event["output"]
        d, m = arm.split("_")
        scores = {q["case"]: q for q in g[m]["items"]}
        mode = m if m != "shared" else "catalog"
        for k, actual in json.loads(body).items():
            row = next(q for q in tasks[d]["dev"][mode] if q["case"] == k)
            p = lang.start(d, row["ids"])
            r = wanted[k]
            assert key(lang.text(actual[:-1])) == scores[key(k)]["answer"]
            if any(a not in names for a, b in r["args"]):
                error = "absent"
            elif actual == r["goal"]:
                error = "correct"
            else:
                for u, v in zip(actual, r["goal"]):
                    if u != v:
                        assert u in p.allowed() and v in p.allowed()
                        error = ["action", "role", "mutable"][p.phase]
                        break
                    p.feed(u)
                else:
                    raise ValueError("inconsistent termination")
            assert (error == "correct") == scores[key(k)]["exact"]
            out.setdefault(m, {})[key(k)] = error
    return out


if __name__ == "__main__":
    t.set_num_threads(1)
    folder, source, study, inputs, tokenizer, usual = map(Path, sys.argv[1:])
    diff = firstdiff(inputs, folder / "slot-judge.json", tokenizer, usual)
    print(
        json.dumps(
            dict(folds=list(probe(folder, source, study)), fixed=diff),
            separators=(",", ":"),
            sort_keys=True,
        )
    )
