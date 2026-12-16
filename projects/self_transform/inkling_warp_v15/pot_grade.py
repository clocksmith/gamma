"""Regenerate a distribution over legal continuations and grade the open validation paths."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import torch as t
from call_language import Language
from desk_serve import load
from desks import DESKS, INPUT, TOKEN, key
from field_data import states
from pot_capture import WEIGHT
from potential import Potential, testpaths
from ranges import decode, fit, labels, packed, score
from read_grade import records
from retrieve_subject import DOM, fitgroups
from tokenizers import Tokenizer


def guide(folder, capture, study, dev=None):
    xs = json.loads((folder / "slot-inputs.json").read_bytes())
    assert key(xs) == INPUT
    learn, valid = fitgroups(xs, 3)
    tr = [(DOM[r["action"]], r) for r in learn]
    qs = [(DOM[r["action"]], {k: r[k] for k in ("case", "text")}) for r in valid] if dev is None else dev
    h = states(folder, capture)
    early = records(h, capture, study, 6)
    trdata, mu = packed(tr, early)
    packet, info = fit(tr, trdata, mu, 0.5)
    means, params, actions, fields, pairing = decode(packet, info)
    data, _ = packed(qs, early, means)
    a, e = score(data, params, labels(qs, actions), pairing)

    def where(i):
        d, r = qs[i]
        rows = data["k"] == i
        m = len(DESKS[d].split())
        b = e[rows, :m].transpose(0, 1).contiguous().double().numpy()
        val = a[i, :m].double().numpy()
        return dict(
            edges=b,
            action=val,
            order=tuple(zip(data["l"][rows].tolist(), (data["r"][rows] + 1).tolist())),
            count=params["count"].double().numpy(),
            fields=fields,
            domain=d,
        )

    items = {r["case"]: where(i) for i, (d, r) in enumerate(qs)}
    return items, info


def prepare(prior, lang, g):
    assert prior["domain"] == g.d
    terms = tuple(g.terms)
    assert prior["order"] == tuple((i, j) for i, j, _ in terms)
    assert [lang.text(q) for q in lang.labels] == prior["fields"]
    n = [name for name, _ in lang.actions[g.d]]
    assert [lang.text(q) for q in n] == DESKS[g.d].split()
    return Potential(n, lang.labels, terms, prior["action"], prior["edges"], prior["count"])


def targets(book, lang, tasks, mode):
    for d in DESKS:
        for r in tasks[d]["val"][mode]:
            g = lang.start(d, r["ids"])
            a = prepare(book[r["case"]], lang, g)
            decisions = []
            for y in r["goal"]:
                allowed = g.allowed()
                assert a.phase == g.phase and a.part == g.part
                if len(allowed) > 1:
                    choice = a.shift(allowed)
                    assert np.isfinite(choice).all() and choice.max() == 0.0
                    decisions.append((g.phase, allowed.index(y), choice))
                g.feed(y)
                a.consume(y)
            assert a.phase == g.phase == -1
            yield r["case"], decisions


def main(folder, capture, study, path, tokenizer, where):
    t.set_num_threads(1)
    tests = [testpaths(j, 811 + j) for j in range(1, 5)]
    assert hashlib.sha256(tokenizer.read_bytes()).hexdigest() == TOKEN
    tok = Tokenizer.from_file(str(tokenizer))
    tasks = load(path)
    lang = Language(tok, tasks)
    items, info = guide(folder, capture, study)
    paths = dict(targets(items, lang, tasks, "catalog"))
    count = sum(map(len, paths.values()))
    assert len(paths) == 64 and count == 422
    for k, choices in targets(items, lang, tasks, "near"):
        for a, b in zip(paths[k], choices, strict=True):
            assert a[:2] == b[:2] and np.array_equal(a[2], b[2])
    hits = [int(all(q[2].argmax() == q[1] for q in x)) for x in paths.values()]
    print(sum(hits), len(hits), info["bytes"], flush=True, file=sys.stderr)
    ev = list(map(json.loads, (where / "events.jsonl").read_bytes().splitlines()))
    assert ev[-1]["event"] == "complete"

    def single(k):
        (row,) = [r for r in ev if r["event"] == k]
        return row

    assert single("input")["weights"] == WEIGHT
    single("open")
    data = []
    for name in ("near", "shared", "combined"):
        (done,) = [r for r in ev if r.get("arm") == name and r["event"] == "finish"]
        b = (where / (name + ".private")).read_bytes()
        assert hashlib.sha256(b).hexdigest() == done["digest"] and len(b) == done["bytes"]
        m = json.loads(b)
        assert paths.keys() == m.keys()
        batch = []
        prompt = "catalog" if name == "shared" else "near"
        for d in DESKS:
            q = tasks[d]["val"][prompt]
            batch.extend(q[i : i + 3] for i in range(0, len(q), 3))
        ix = next(j for j, r in enumerate(ev) if r["event"] == "begin" and r["arm"] == name) + 1
        for source, bk in zip(batch, ev[ix : ix + len(batch)], strict=True):
            assert bk["event"] == "batch" and key(source) == bk["inputs"]
            assert key({r["case"]: m[r["case"]] for r in source}) == bk["scores"]
        for scope, gain in [("base", 0.0)] + [
            (phase, u) for phase in ("field", "linked", "all") for u in (0.25, 0.5, 1.0)
        ]:
            active = {"base": (), "field": (1,), "linked": (1, 2), "all": (0, 1, 2)}[scope]
            exact = []
            totals = [0, 0, 0]
            nll = []
            for c, row in paths.items():
                right = True
                for (s, gold, shift), original in zip(row, m[c], strict=True):
                    orig = np.asarray(original)
                    assert (
                        len(orig) == len(shift)
                        and np.isfinite(orig).all()
                        and abs(orig).max() <= 30.0001
                    )
                    v = orig + shift * (gain if s in active else 0.0)
                    ok = v.argmax() == gold
                    totals[s] += int(ok)
                    right &= ok
                    nll.append(float(np.logaddexp.reduce(v) - v[gold]))
                exact.append(int(right))
            assert len(exact) == 64 and len(nll) == 422
            data.append(
                dict(
                    name=name,
                    stage=scope,
                    gain=gain,
                    loss=sum(nll) / len(nll),
                    exact="".join(map(str, exact)),
                    hits=totals,
                )
            )
    return dict(fitted=info, tests=tests, solo=hits, results=data, order=[key(c) for c in paths])


if __name__ == "__main__":
    print(
        json.dumps(
            main(*[Path(f).resolve() for f in sys.argv[1:]]), separators=(",", ":"), sort_keys=True
        )
    )
