"""How far can exact values carry a new call? Grading host only for private mode."""

import json
import sys
import zlib
from hashlib import sha256
from pathlib import Path

from desks import DESKS, INPUT, JUDGE, TOKEN, key
from recount import RAW
from trials_report import grades, solved

DOM = {a: d for d, group in DESKS.items() for a in group.split()}
ARMS = ("near", "shared", "atlas", "catalog")
SETS = tuple((a,) for a in ARMS) + (ARMS[:2], ARMS[:3], ARMS)
POLICIES = ("gaps", "label", "gaplabel", "replace")
LOOKUPS = ("action", "domain", "fallback")
from collections import Counter, defaultdict


def align(seq, pred):
    w = seq.split()
    i = 0
    rr = []
    for k, value in pred:
        v = value.split()
        while i < len(w) and w[i : i + len(v)] != v:
            i += 1
        assert i < len(w)
        rr.append((i, i + len(v), k))
        i += len(v)
    return rr


def makebook(tr):
    dic = [defaultdict(Counter) for _ in range(3)]
    for r in tr:
        w = r["text"].split()
        names = {p[:2]: p[-1] for p in align(r["text"], r["args"])}
        a = r["action"]
        for i in range(len(w)):
            for j in range(i + 1, len(w) + 1):
                for table, scope in zip(dic, (a, DOM[a], None)):
                    table[scope, tuple(w[i:j])][names.get((i, j))] += 1
    return dic


def matches(dic, seq, a, lo, hi):
    w = seq.split()
    q = []
    for i in range(len(w)):
        for j in range(i + 1, len(w) + 1):
            for h in range(lo, hi + 1):
                d = dic[h].get(((a, DOM[a], None)[h], tuple(w[i:j])))
                if d:
                    key, n = d.most_common(1)[0]
                    if key is not None and 2 * n > sum(d.values()):
                        q.append((-n / sum(d.values()), -(j - i), h, -n, i, j, key))
                    break
    return sorted(q)


def modify(seq, pred, cand, how):
    result = align(seq, pred)
    used = set()
    for _, _, _, _, i, j, r in cand:
        overlapping = [z for z in result if z[0] < j and i < z[1]]
        if any(z in used for z in overlapping):
            continue
        if how == "label" and not any(x == i and y == j for x, y, _ in overlapping):
            continue
        if how == "gaps" and overlapping:
            continue
        if how == "gaplabel" and any(x != i or y != j for x, y, _ in overlapping):
            continue
        replacement = (i, j, r)
        result = sorted([x for x in result if x not in overlapping] + [replacement])
        used.add(replacement)
    if len(result) > 4:
        return pred
    return [(role, " ".join(seq.split()[i:j])) for i, j, role in result]


def predictions(root, tok, data):
    logs, scores = grades("usual01")
    models = {a: {} for a in ARMS}
    for x in logs:
        if x["event"] != "decode":
            continue
        d, a = x["arm"].split("_")
        body = (root / (x["arm"] + ".private")).read_bytes()
        assert sha256(body).hexdigest() == x["output"]
        seen = {q["case"]: q for q in scores[a]["items"]}
        for c, ids in json.loads(body).items():
            assert ids[-1] == 200010 and c not in models[a]
            text = tok.decode(ids[:-1], skip_special_tokens=False)
            assert key(text) == seen[key(c)]["answer"]
            title, *fields = text.strip().split("|")
            assert DOM[title] == d
            pairs = [tuple(map(str.strip, p.split("="))) for p in fields]
            assert all(len(p) == 2 for p in pairs) and 1 <= len(pairs) <= 4
            align(data[c]["text"], pairs)
            models[a][c] = (title, pairs)
    assert all(v.keys() == data.keys() for v in models.values())
    return models


def generate(directory, tokenizer, usual):
    from tokenizers import Tokenizer

    assert sha256(tokenizer.read_bytes()).hexdigest() == TOKEN
    tok = Tokenizer.from_file(str(tokenizer))
    raw = json.loads((directory / "slot-inputs.json").read_bytes())
    assert key(raw) == INPUT
    data = {r["case"]: r for r in raw["dev"]}
    assert all(sorted(r) == ["case", "ids", "text"] for r in data.values())
    fit = []
    for a in DOM:
        group = [q for q in raw["fit"] if q["action"] == a]
        fit += sorted(group, key=lambda r: key(["desks-v1", r["case"]]))[:6]
    assert len(fit) == 192
    index = makebook(fit)
    coded = [[r["action"], r["text"], r["args"]] for r in fit]
    packed = zlib.compress(json.dumps(coded, separators=(",", ":")).encode(), 9)
    dictionary = {tuple(p) for t in fit for p in t["args"]}
    values = {v for a, v in dictionary}
    roles = {a for a, v in dictionary}
    models = predictions(usual, tok, data)
    edited = {}
    for c, r in data.items():
        for m, out in models.items():
            a, p = out[c]
            for h, (lo, hi) in zip(LOOKUPS, [(0, 0), (1, 1), (0, 2)], strict=True):
                candidates = matches(index, r["text"], a, lo, hi)
                for policy in POLICIES:
                    new = modify(r["text"], p, candidates, policy)
                    align(r["text"], new)
                    assert 1 <= len(new) <= 4
                    edited[c, m, h, policy] = new
    # Only the scorer and the counterfactual ceilings may use the references.
    target = json.loads((directory / "slot-judge.json").read_bytes())
    assert key(target) == JUDGE
    rec = {}
    for r in target["dev"]:
        c = r["case"]
        ref = list(map(tuple, r["args"]))
        hit = {m: out[c][0] == r["action"] for m, out in models.items()}
        called = {m: hit[m] and models[m][c][1] == ref for m in models}
        repair = {
            m: {h: [int(hit[m] and edited[c, m, h, k] == ref) for k in POLICIES] for h in LOOKUPS}
            for m in models
        }
        maxes = {}
        complete = all(a in roles for a, v in ref)
        for group in SETS:
            any_action = any(hit[m] for m in group)
            rawpairs = {p for m in group for p in models[m][c][1]}
            literals = values | {v for a, v in rawpairs}
            covered = all(v in literals for a, v in ref)
            maxes["+".join(group)] = list(
                map(
                    int,
                    [
                        any(called[m] for m in group),
                        any_action and set(ref) <= rawpairs,
                        any_action and set(ref) <= rawpairs | dictionary,
                        any_action and complete and covered,
                        complete and covered,
                        covered,
                    ],
                )
            )
        rec[key(c)] = dict(
            called=called,
            action=hit,
            repair=repair,
            ceilings=maxes,
            known=[
                int(any(v in values for a, v in ref)),
                int(all(v in values for a, v in ref)),
                int(set(ref) <= dictionary),
            ],
        )
    return json.dumps(
        dict(size=len(packed), digest=sha256(packed).hexdigest(), items=rec),
        sort_keys=True,
        separators=(",", ":"),
    )


def public():
    rows = json.loads((RAW / "lookup.json").read_bytes())
    subset = rows["items"]
    _, g = grades("usual01")
    assert len(subset) == 128
    print("# When the application knows previous field values\n")
    print(f"Compressed list of 192 teaching examples, {rows['size']:,} bytes before integrity checks.\n")
    print("| Method | Dictionary | Original | Insert | Rename | Either | Replace |")
    print("|---|---|---:|---:|---:|---:|---:|")
    for m in ARMS:
        wins = solved(g[m])
        assert wins == {c for c, q in subset.items() if q["called"][m]}
        acts = {t["case"] for t in g[m]["items"] if t["action"]}
        assert acts == {c for c, q in subset.items() if q["action"][m]}
        for h in LOOKUPS:
            row = [m, h, len(wins)]
            for j in range(len(POLICIES)):
                made = {c for c, q in subset.items() if q["repair"][m][h][j]}
                assert made <= acts
                row.append(f"{len(made)} (+{len(made - wins)}, −{len(wins - made)})")
            print("| " + " | ".join(map(str, row)) + " |")
    print("\nEach entry gives complete answers, gains and losses against the unmodified method.\n")
    print("## Upper limits with every correct answer supplied to the selector\n")
    print(
        "| Predictions | Whole | Recombine | Add known pairs | Free labels | Perfect action | All labels |"
    )
    print("|---|---:|---:|---:|---:|---:|---:|")
    for group in SETS:
        title = "+".join(group)
        vals = [q["ceilings"][title] for q in subset.values()]
        for r, q in zip(vals, subset.values(), strict=True):
            assert r == sorted(r) and set(r) <= {0, 1} and len(r) == 6
            assert r[0] == any(q["called"][m] for m in group)
        print("| " + title + " | " + " | ".join(str(sum(k)) for k in zip(*vals)) + " |")
    some, allv, both = [sum(k) for k in zip(*(q["known"] for q in subset.values()))]
    print(
        f"\nAmong 128 open calls, {some} had at least one value in support, {allv} had every value and {both} had every role and value pair."
    )


if __name__ == "__main__":
    assert __debug__
    if len(sys.argv) == 1:
        public()
    else:
        args = list(map(Path, sys.argv[1:]))
        result = generate(*args)
        assert generate(*args) == result
        print(result)
