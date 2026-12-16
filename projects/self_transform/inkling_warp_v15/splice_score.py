"""Fitting-only replay. Matched candidate choices and the unchanged model scores."""

from pathlib import Path
from hashlib import sha256
import sys
import json
from desks import DESKS, TOKEN, key
from recount import RAW, read

NAMES = ("near", "shared", "combined")
RULES = ("plain", "length", "align", "ratio")
WEIGHTS = (0.25, 0.5, 1.0, 2.0)
COUNTS = (35, 24, 37)


def check_solver():
    import numpy as np
    from splice import Forest, split, width, gap
    from call_language import BAR, END
    from collections import defaultdict

    # Independently enumerate every placement, then sum by every token prefix.
    cases = 0
    worst = 0.0
    t = lambda s: tuple([2 + ord(v) for v in s])
    records = [
        dict(text="a b a", action="xy", args=[("v", "a"), ("vv", "a")]),
        dict(text="a", action="x", args=[("v", "a")]),
        dict(text="x a t", action="xy", args=[("vv", "a")]),
        dict(text="a b c", action="x", args=[("v", "a"), ("v", "b"), ("v", "c")]),
    ]
    assert t("a") != (BAR,)
    for query in ["b", "a a", "a a b", "a c a a", "a b c b a b"]:
        words = tuple(query.split())
        n = len(words)
        terms = [
            (i, j, t(" ".join(words[i:j])))
            for i in range(n)
            for j in range(i + 1, n + 1)
        ]
        forest = Forest(records, words, terms, t)
        direct = defaultdict(lambda: defaultdict(lambda: np.zeros(2)))
        for r in records:
            if n < len(r["args"]):
                continue
            title, spans, last = split(r, t)
            placements = []

            def visit(p, step, x, w):
                if step == len(spans):
                    placements.append((x, w * gap(last, words[p:])))
                    return
                a, b, role = spans[step]
                marker = END if step + 1 == len(spans) else BAR
                for i, j, rep in terms:
                    if i >= p:
                        visit(
                            j,
                            step + 1,
                            x + role + rep + (marker,),
                            w * gap(a, words[p:i]) * width(b, words[i:j]),
                        )

            visit(0, 0, title, np.ones(2))
            s = sum(w[1] for _, w in placements)
            for x, w in placements:
                for i, tok in enumerate(x):
                    direct[x[:i]][tok] += w / s
        for x, m in direct.items():
            keys = list(m) + [1]
            data = np.array([m[c] for c in keys])
            error = abs(forest.probabilities(x, keys) - data / data.sum(0)).max()
            worst = max(worst, float(error))
            cases += 1
    assert cases > 200 and worst < 1e-10
    return [cases, worst]


def run(label, path, tokenizer, book, root):
    import numpy as np
    from bound_book import HEADER, expand
    from bound_run import PIN
    from call_language import Language
    from desk_serve import load
    from tokenizers import Tokenizer
    from pair_order import request
    import zlib
    from splice import Forest

    assert __debug__ and sha256(tokenizer.read_bytes()).hexdigest() == TOKEN
    tasks = load(path)
    blob = book.read_bytes()
    assert sha256(blob).hexdigest() == PIN
    tok = Tokenizer.from_file(str(tokenizer))
    lang = Language(tok, tasks)
    check, _, _ = expand(tok, blob)
    assert lang.schema == check.schema
    _, _, size, _ = HEADER.unpack_from(blob)
    groups = json.loads(zlib.decompress(blob[HEADER.size : HEADER.size + size]))[2]
    examples = {
        d: [
            dict(action=act, text=txt, args=fields)
            for act, rows in group
            for txt, fields, _ in rows
        ]
        for d, group in groups
    }
    events = list(map(json.loads, (RAW / (label + ".jsonl")).read_bytes().splitlines()))
    branches = []
    for name in NAMES:
        data = (root / (name + ".private")).read_bytes()
        (e,) = [e for e in events if e["event"] == "finish" and e["arm"] == name]
        assert len(data) == e["bytes"] and sha256(data).hexdigest() == e["digest"]
        branches.append(json.loads(data))
    result = {}
    count = 0
    for d in DESKS:
        assert len(examples[d]) == 6 * len(DESKS[d].split())
        for q in tasks[d]["val"]["catalog"]:
            g = lang.start(d, q["ids"])
            forest = Forest(examples[d], request(lang, q).split(), g.terms, lang.tokens)
            active = np.ones((3, 4, len(WEIGHTS)), dtype=bool)
            j = 0
            for i, y in enumerate(q["goal"]):
                options = g.allowed()
                if len(options) > 1:
                    logp = forest.shifts(q["goal"][:i], options)
                    shifts = np.column_stack(
                        [np.zeros(len(options)), logp[:, 1], logp[:, 0], logp[:, 2]]
                    )
                    lines = np.array([b[q["case"]][j] for b in branches])
                    values = (
                        lines[:, None, None, :]
                        + np.asarray(WEIGHTS)[None, None, :, None]
                        * shifts.T[None, :, None, :]
                    )
                    active &= values.argmax(3) == options.index(y)
                    j += 1
                g.feed(y)
            assert g.phase == -1 and all(len(b[q["case"]]) == j for b in branches)
            count += j
            result[key(q["case"])] = [
                d,
                "".join("1" if x else "0" for x in active.flatten()),
            ]
    assert len(result) == 64 and count == 422
    print(
        json.dumps(
            dict(items=result, decisions=count, tests=check_solver()),
            sort_keys=True,
            separators=(",", ":"),
        )
    )


def summarize(label):
    assert __debug__
    data = read(RAW / (label + ".splice.json"))
    n, worst = data["tests"]
    assert n > 200 and worst < 1.0e-10 and data["decisions"] == 422
    desks = {k: d for k, (d, bits) in data["items"].items()}
    assert sorted(desks.values()) == sorted(
        d for d, group in DESKS.items() for _ in range(2 * len(group.split()))
    )
    assert all(len(b) == 48 and set(b) <= {"0", "1"} for d, b in data["items"].values())
    print("# Fitting examples as editable sentences\n")
    print(
        "| Source | Rule | ¼ | ½ | 1 | 2 | Selected | Full | Omitted domains | Gains | Losses |"
    )
    print("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for i, name in enumerate(NAMES):

        def solve(j):
            return {x for x, (_, b) in data["items"].items() if b[i * 16 + j] == "1"}

        plain = solve(0)
        assert len(plain) == COUNTS[i] and all(solve(j) == plain for j in range(4))
        for j, rule in enumerate(RULES):
            options = [solve(4 * j + t) for t in range(4)]

            def best(keys):
                return max(range(4), key=lambda u: len(keys & options[u]))

            choice = best(desks.keys())
            omitted = set()
            for d in DESKS:
                test = {k for k, v in desks.items() if v == d}
                omitted.update(options[best(desks.keys() - test)] & test)
            line = [
                name,
                rule,
                *map(len, options),
                WEIGHTS[choice],
                len(options[choice]),
                len(omitted),
                len(omitted - plain),
                len(plain - omitted),
            ]
            print("|", " | ".join(map(str, line)), "|")
    print(
        f"\n{n:,} prefixes agreed with direct enumeration. Largest probability error {worst:.4g}."
    )


if __name__ == "__main__":
    if len(sys.argv) == 2:
        summarize(sys.argv[1])
    else:
        run(sys.argv[1], *map(Path, sys.argv[2:]))
