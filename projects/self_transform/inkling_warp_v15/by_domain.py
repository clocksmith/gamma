"""One fixed choice per known domain. Raw requests stay on the grading host."""

from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from itertools import product
import json
from pathlib import Path
import sys

from assistant_controls import combined
from desks import DESKS, INPUT, JUDGE, TOKEN, key
from recount import RAW, read
from trials_report import grades

NEAR, EDIT = ("near", 6), ("shared", 11)


def assignment(label):
    from forks_report import audit
    from pot_report import main

    audit("forks02")
    with redirect_stdout(StringIO()):
        main(label)
    v = read(RAW / (label + ".grades.json"))
    validation = {}
    for r in map(json.loads, (RAW / "forks02.jsonl").read_bytes().splitlines()):
        if r["event"] == "ranked":
            for x in r["cases"]:
                validation[x["case"]] = r["desk"]
    assert len(validation) == 64 and validation.keys() == set(v["order"])
    hits = {}
    for r in v["results"]:
        if r["stage"] == "base":
            assert not r["gain"]
            hits[r["name"]] = [
                validation[i] for i, b in zip(v["order"], r["exact"], strict=True) if int(b)
            ]
    counts = []
    for d, names in DESKS.items():
        assert list(validation.values()).count(d) == 2 * len(names.split())
        counts.append((hits["near"].count(d), hits["shared"].count(d)))
    return counts, tuple(NEAR if a > b else EDIT for a, b in counts)


def package(blob, choices):
    assert len(choices) == 6 and set(choices) <= {NEAR, EDIT}
    mask = sum((q == EDIT) << i for i, q in enumerate(choices))
    b = blob + bytes([128 + mask])
    return b + sha256(b).digest()


def open_book(tok, packet):
    from repair_book import application, restore

    assert len(packet) == 15967 and sha256(packet[:-32]).digest() == packet[-32:]
    bits = packet[-33]
    assert 128 <= bits < 192
    for i, d in enumerate(DESKS):
        use_edit = bool(bits & 1 << i)
        _, ask, edit, check = restore(tok, application(packet[:-33], 23 if use_edit else 6))
        assert (edit is not None) == use_edit
        yield d, ask, use_edit, check


def reconstruct(choices, bundle, source, folder, tokenizer, usual):
    from repair_book import Tokenizer, predictions, load

    t = tokenizer.read_bytes()
    assert sha256(t).hexdigest() == TOKEN
    tok = Tokenizer.from_file(str(tokenizer))
    inputs = read(folder / "slot-inputs.json")
    assert key(inputs) == INPUT
    data = {r["case"]: r["text"] for r in inputs["dev"]}
    q = load(source)
    answers = predictions(usual, tok, {r["case"]: r for r in inputs["dev"]})
    packet = package(bundle.read_bytes(), choices)
    calls = {}
    for i, (d, ask, edited, check) in enumerate(open_book(tok, packet)):
        mode = EDIT if edited else NEAR
        assert mode == choices[i]
        for row in q[d]["dev"]["catalog" if edited else "near"]:
            k = row["case"]
            assert k not in calls and row["ids"] == ask(d, data[k])
            a, v = answers[mode[0]][k]
            calls[k] = a + "".join("|" + r + "=" + s for r, s in check(data[k], a, v))
    g = read(folder / "slot-judge.json")
    assert key(g) == JUDGE and len(calls) == len(g["dev"]) == 128
    ok = sorted(key(r["case"]) for r in g["dev"] if r["target"] == calls[r["case"]])
    print(
        json.dumps(
            dict(
                packet=sha256(packet).hexdigest(),
                mask=packet[-33],
                calls=key(calls),
                exact=key(ok),
                count=len(ok),
            ),
            sort_keys=True,
        )
    )


def report(label, counts, policy):
    log, group = grades("usual01")
    dev, _ = combined()
    checks = read(RAW / "lookup.json")["items"]
    assert dev.keys() == checks.keys()
    table = {}
    for d, m in product(DESKS, group):
        ids = {i for i in dev if dev[i] == d}
        steps = [q for q in log if q["event"] == "batch" and q["arm"] == d + "_" + m]
        assert min(group[m]["facts"]) == 15 and sum(q["items"] for q in steps) == len(ids)
        for j in range(-1, 12):
            db = ("action", "domain", "fallback")[j // 4]
            hits = {
                i
                for i in ids
                if (checks[i]["called"][m] if j < 0 else checks[i]["repair"][m][db][j % 4])
            }
            table[d, (m, j)] = hits, steps

    def row(modes):
        hits, batches = zip(*(table[d, p] for d, p in zip(DESKS, modes, strict=True)))
        steps = sum(batches, [])
        seconds = sum(s["prefill_s"] + s["decode_s"] for s in steps)
        costs = [sum(s[f] for s in steps) for f in ("prefix", "nodes", "emitted")]
        return set.union(*hits), seconds, (*costs, max(s["cache_bytes"] for s in steps)), modes

    ref = row((NEAR,) * 6)
    fixed = row((EDIT,) * 6)
    chosen = row(policy)
    result = read(RAW / (label + ".domain.json"))
    assert result["exact"] == key(sorted(chosen[0])) and result["count"] == len(chosen[0])
    assert result["mask"] == 128 + sum((p == EDIT) << i for i, p in enumerate(policy))
    assert len(bytes.fromhex(result["packet"])) == len(bytes.fromhex(result["calls"])) == 32
    assert len(ref[0]) == 74 and len(fixed[0]) == 70 and len(ref[0] | fixed[0]) == 85
    print("# One validation decision for each domain\n")
    print("| Domain | Validation examples | Validation edit | Use | Open examples | Open edit |")
    print("|---|---:|---:|---|---:|---:|")
    for d, (a, b), p in zip(DESKS, counts, policy, strict=True):
        print(
            "|",
            d,
            "|",
            a,
            "|",
            b,
            "|",
            p[0],
            "|",
            len(table[d, NEAR][0]),
            "|",
            len(table[d, EDIT][0]),
            "|",
        )

    def grid(methods):
        options = [
            [max(((m, j) for j in range(-1, 12)), key=lambda p: len(table[d, p][0])) for m in methods]
            for d in DESKS
        ]
        return [row(choices) for choices in product(*options)]

    unedited = grid(("catalog", "atlas", "near"))
    allprograms = grid(("catalog", "atlas", "near", "shared"))
    assert (len(unedited), len(allprograms)) == (729, 4096)

    def lowest(grid, target):
        return min((r for r in grid if len(r[0]) >= target), key=lambda r: (r[1], -len(r[0]), r[3]))

    def show(k, r):
        solved, time, charge, modes = r
        print(
            "|",
            k,
            "|",
            len(solved),
            "|",
            len(solved - ref[0]),
            "|",
            len(ref[0] - solved),
            "|",
            f"{time:.2f}",
            "|",
            " | ".join(map(str, charge)),
            "|",
            " ".join(m[0] + str(j) if j >= 0 else m[0] + "*" for m, j in modes),
            "|",
        )

    print("\nCPU batches from the original runs. The seconds cover only prefill and generation.\n")
    print(
        "| Assignment | Exact | Gained | Lost | s | Input | Nodes | Output | Largest cache B | Choices |"
    )
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    show("Fixed examples", ref)
    show("Fixed edit", fixed)
    show("Validation rule", chosen)
    for k, g in [("Unedited", unedited), ("Including edit", allprograms)]:
        top = max(len(r[0]) for r in g)
        for target in sorted({74, len(chosen[0]), top}):
            if target <= top:
                show(f"{k}, hindsight at {target}", lowest(g, target))
            else:
                print(f"| {k}, cannot reach {target} | | | | | | | | | |")
    cost = lowest(unedited, 74)[1]
    best = max(len(r[0]) for r in unedited)
    screen = len(set(policy)) == 2 and len(chosen[0]) >= max(74, best) and chosen[1] <= 0.95 * cost
    print(
        f"\nTime difference against the cheapest unedited combination reaching 74, {100 * (cost - chosen[1]) / cost:+.2f}% saved. Screen",
        "passes." if screen else "fails.",
    )
    print(
        "\nChoices run in domain order. c, a, n and s mean catalog, one example per action, four nearest and shared edit. Star means raw. Numbers 0–11 use three dictionaries and four phrase rules in the order of LOOKUP.md. Hindsight rows see all open answers and timings."
    )


if __name__ == "__main__":
    assert __debug__
    label = sys.argv[1]
    counts, choices = assignment(label)
    if len(sys.argv) == 2:
        report(label, counts, choices)
    else:
        reconstruct(choices, *map(Path, sys.argv[2:]))
