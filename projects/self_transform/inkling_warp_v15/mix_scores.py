"""Count simultaneously correct affine token decisions over continuous coefficients."""

from contextlib import redirect_stdout
from fractions import Fraction as F
from hashlib import sha256
from io import StringIO
from itertools import combinations, product
import json
from pathlib import Path
import struct
import sys

from desks import DESKS, TOKEN, key
from recount import RAW, read

SOURCES = ("near", "shared", "combined")
LIMITS = (F(-1), False, F(2), False)
HALF = F(1, 2)


def intersect(box, cut):
    if box is None or cut is None:
        return None
    a, u = max(box[:2], cut[:2])
    b = min(box[2], cut[2])
    v = bool((box[2] == b and box[3]) or (cut[2] == b and cut[3]))
    return (a, u, b, v) if a < b or (a == b and not u and not v) else None


def interval(first, second, y):
    assert len(first) == len(second) > 1 and 0 <= y < len(first)
    valid = LIMITS
    for j in range(len(first)):
        if j == y:
            continue
        a = F(first[y]) - F(first[j])
        slope = F(second[y]) - F(second[j]) - a
        strict = j < y
        if slope > 0:
            valid = intersect(valid, (-a / slope, strict, *LIMITS[2:]))
        elif slope < 0:
            valid = intersect(valid, (*LIMITS[:2], -a / slope, strict))
        elif a < 0 or a == 0 and strict:
            return None
    return valid


def inside(b, t):
    return b is not None and b[0] <= t <= b[2] and not (b[1] and b[0] == t or b[3] and b[2] == t)


def self_check():
    tests = 0
    for values in product((-1, 0, 1), repeat=6):
        a, b = values[:3], values[3:]
        cand = [interval(a, b, j) for j in range(3)]
        for t in (F(k, 12) for k in range(-12, 25)):
            choice = max(range(3), key=lambda j: (1 - t) * a[j] + t * b[j])
            assert [j for j, c in enumerate(cand) if inside(c, t)] == [choice]
            tests += 1
    assert interval([0, 1, -1], [0, -1, 1], 0) == (HALF, False, HALF, False)
    assert interval([1, 0, -1], [-1, 0, 1], 1) is None
    return tests


def capture(label, path, tokenizer, root):
    from desk_serve import load
    from call_language import Language
    from tokenizers import Tokenizer

    assert sha256(tokenizer.read_bytes()).hexdigest() == TOKEN
    tasks = load(path)
    lang = Language(Tokenizer.from_file(str(tokenizer)), tasks)
    log = list(map(json.loads, (RAW / (label + ".jsonl")).read_bytes().splitlines()))
    branches = []
    for name in SOURCES:
        payload = (root / (name + ".private")).read_bytes()
        (record,) = [e for e in log if e["event"] == "finish" and e["arm"] == name]
        assert len(payload) == record["bytes"] and sha256(payload).hexdigest() == record["digest"]
        branches.append(json.loads(payload))
    result = {}
    count = 0
    for d in DESKS:
        for q in tasks[d]["val"]["catalog"]:
            k = q["case"]
            g = lang.start(d, q["ids"])
            boxes = [[LIMITS] * 3 for _ in range(3)]
            n = 0
            for y in q["goal"]:
                opts = g.allowed()
                if len(opts) > 1:
                    assert opts == sorted(set(opts))
                    lines = [scores[k][n] for scores in branches]
                    assert all(len(line) == len(opts) for line in lines)
                    for r, (a, b) in zip(boxes, combinations(lines, 2), strict=True):
                        r[g.phase] = intersect(r[g.phase], interval(a, b, opts.index(y)))
                    n += 1
                g.feed(y)
            count += n
            assert all(len(scores[k]) == n for scores in branches)
            assert g.phase == -1 and key(k) not in result
            result[key(k)] = [d, boxes]
    assert count == 422 and len(result) == 64
    print(json.dumps(result, default=str, sort_keys=True, separators=(",", ":")))


def options(column, train):
    critical = {F(-1), F(0), HALF, F(1), F(2)}
    for i, b in enumerate(column):
        if b and train >> i & 1:
            critical.update(b[::2])
    z = sorted(critical)
    critical.update((a + b) / 2 for a, b in zip(z, z[1:]))
    seen = set()
    for t in sorted(critical, key=lambda x: (abs(x - HALF), x)):
        mask = sum(1 << i for i, b in enumerate(column) if inside(b, t))
        success = train & mask
        if success not in seen:
            seen.add(success)
            yield mask, t


def select(boxes, train):
    # Two partial assignments that hit the same training subset remain
    # equivalent after any later intersection. Keep the earlier tie winner.
    states = {train: ((1 << len(boxes)) - 1, ())}
    for col in zip(*boxes, strict=True):
        trials = list(options(col, train))
        result = {}
        for mask, chosen in states.values():
            for hits, t in trials:
                result.setdefault(hits & mask & train, (hits & mask, chosen + (t,)))
        states = result
    return states[max(states, key=int.bit_count)]


def hit(boxes, coord):
    return sum(
        1 << i
        for i, row in enumerate(boxes)
        if all(inside(b, c) for b, c in zip(row, coord, strict=True))
    )


def f32(t):
    return F(struct.unpack("<f", struct.pack("<f", t))[0])


def parse(b):
    if b is None:
        return None
    k = (F(b[0]), b[1], F(b[2]), b[3])
    assert type(k[1]) == type(k[3]) == bool and intersect(k, LIMITS) == k
    return k


def grade(label):
    from pot_report import main
    from forks_report import audit

    checks = self_check()
    audit("forks02")
    with redirect_stdout(StringIO()):
        main(label)
    log = read(RAW / (label + ".grades.json"))
    data = read(RAW / (label + ".mix.json"))
    ids = log["order"]
    full = (1 << 64) - 1
    assert set(ids) == data.keys()
    desks = {
        x["case"]: q["desk"]
        for q in map(json.loads, (RAW / "forks02.jsonl").read_bytes().splitlines())
        if q["event"] == "ranked"
        for x in q["cases"]
    }
    assert all(data[k][0] == desks[k] for k in ids)
    held = [sum(1 << i for i, k in enumerate(ids) if desks[k] == d) for d in DESKS]
    assert sum(held) == full
    raw = [
        sum(int(b) << i for i, b in enumerate(r["exact"]))
        for r in log["results"]
        if r["stage"] == "base"
    ]
    assert len(raw) == 3
    minimum = max(40, max(x.bit_count() for x in raw) + 5)
    print("# Two token distributions at a common answer prefix\n")
    print(
        "A uses examples. B uses the edit. C uses both. Unmixed scores",
        ", ".join(str(x.bit_count()) for x in raw) + ". Minimum required",
        str(minimum) + "/64.\n",
    )
    print("| Pair | Coefficients | Mean | Fit maximum | Rounded | Excluded domains | By domain |")
    print("|---|---|---:|---:|---:|---:|---|")
    rows = []
    for index, (i, j) in enumerate(combinations(range(3), 2)):
        name = "ABC"[i] + "ABC"[j]
        phase = [[parse(b) for b in data[k][1][index]] for k in ids]
        joined = [[intersect(intersect(a, b), c)] for a, b, c in phase]
        for width, boxes in [(1, joined), (3, phase)]:
            assert hit(boxes, [F(0)] * width) == raw[i] and hit(boxes, [F(1)] * width) == raw[j]
            mean = hit(boxes, [HALF] * width).bit_count()
            opt, c = select(boxes, full)
            assert hit(boxes, c) == opt and opt.bit_count() >= max(
                mean, raw[i].bit_count(), raw[j].bit_count()
            )
            rounded = hit(boxes, list(map(f32, c))).bit_count()
            by = [(select(boxes, full ^ m)[0] & m).bit_count() for m in held]
            print(
                "|",
                name,
                "|",
                width,
                "|",
                mean,
                "|",
                opt.bit_count(),
                "|",
                rounded,
                "|",
                sum(by),
                "|",
                ", ".join(map(str, by)),
                "|",
            )
            rows.append((-sum(by), width, index, rounded, name, c))
    neg, width, i, rounded, name, coeff = min(rows)
    passed = min(-neg, rounded) >= minimum
    print(
        "\nSelected by excluded domains,",
        name,
        "with",
        width,
        "coefficient(s).",
        "Advance." if passed else "Stop.",
    )
    print("Full validation fit (FP32)", ", ".join(float(f32(t)).hex() for t in coeff) + ".")
    print("Direct checks on three-choice ties and transitions,", str(checks) + ".")
    print(
        "Counts are correct whole paths on 64 validation prompts. Fit maxima use their answers. Held domains are in the usual order. No cache or latency measurement."
    )


if __name__ == "__main__":
    assert __debug__
    if len(sys.argv) == 2:
        grade(sys.argv[1])
    else:
        capture(sys.argv[1], *map(Path, sys.argv[2:]))
