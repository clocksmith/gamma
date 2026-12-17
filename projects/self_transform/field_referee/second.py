"""Grade second-field-or-STOP continuations on the same open development cases."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path

import score
from score import BAR, END, EQ, check

STOP = 38


def options(prefix, first, text, roles, tok, repair):
    # The earliest end leaves every continuation available at any later match.
    cursor = repair.align(text, [first])[0][1]
    words = text.split()
    encode = lambda s: tok.encode(s, add_special_tokens=False).ids
    best = min((len(encode(" ".join(words[i:j]))) for i in range(cursor, len(words))
                for j in range(i + 1, len(words) + 1)), default=49)
    expected = {STOP: prefix + [END]}
    for j, name in enumerate(roles):
        start = prefix + [BAR] + encode(name) + [EQ]
        if len(start) + best + 1 <= 48:
            expected[j] = start
    return expected


def optional(event, original, case, roles, tok, repair, book):
    actions, text = case
    ids = event["base"]
    check(ids == original, "optional and panel bases differ")
    action, base = score.parse(ids, actions, roles, text, tok, repair)
    cut = ids.index(BAR, ids.index(BAR) + 1) if len(base) > 1 else len(ids) - 1
    prefix = event["prefix"]
    check(prefix == ids[:cut] and all(type(i) is int for i in prefix), "first-pair prefix")
    base_role = roles.index(base[1][0]) if len(base) > 1 else STOP
    expected = options(prefix, base[0], text, roles, tok, repair)
    candidates = repair.matches(book, text, action, 1, 1)
    check(isinstance(event["branches"], list) and len(event["branches"]) == len(expected),
          "optional branch count")
    direct, corrected, scores = [None] * (STOP + 1), [None] * (STOP + 1), {}
    for branch in event["branches"]:
        j, output, p = branch["role"], branch["ids"], branch["logp"]
        check(type(j) is int and j in expected and j not in scores, "optional role index")
        check(type(p) in (float, int) and math.isfinite(p) and p <= 0, "optional logp")
        a, pairs = score.parse(output, actions, roles, text, tok, repair)
        start = expected[j]
        check(output[:len(start)] == start and a == action, "changed prefix or wrong extension")
        check(j != base_role or output == ids, "optional base branch mismatch")
        fixed = repair.modify(text, pairs, candidates, "gaplabel")
        check(1 <= len(fixed) <= 4, "repair length")
        repair.align(text, fixed)
        direct[j], corrected[j], scores[j] = pairs, fixed, p
    check(scores.keys() == expected.keys() and base_role in scores, "incomplete optional set")
    top2 = sorted(scores, key=lambda j: (-scores[j], j))[:2]
    return action, base_role, top2, direct, corrected, sorted(scores)


def predictions(body, key, tok, roles, cases, repair, book):
    check(len(roles) == STOP, "fit role count")
    panels, optional_events = {}, {}
    for line in body.splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        kind = event.get("event")
        if kind not in ("panel", "optional"):
            continue
        ident = key(event["case"])
        table = panels if kind == "panel" else optional_events
        check(ident in cases and ident not in table, "unexpected or duplicate case")
        if kind == "panel":
            score.panel(event, cases[ident], roles, tok, repair, book)
            panels[ident] = event["base"]
        else:
            optional_events[ident] = event
    check(panels.keys() == optional_events.keys() == cases.keys(), "missing panels or optional cases")
    return {i: optional(event, panels[i], cases[i], roles, tok, repair, book)
            for i, event in optional_events.items()}


def grade(pred, target, roles):
    action, base_role, top2, direct, corrected, legal = pred
    hit = action == target["action"]
    ref = list(map(tuple, target["args"]))
    gold = STOP if len(ref) == 1 else (roles.index(ref[1][0]) if ref[1][0] in roles else None)

    def measure(branches):
        exact = [int(hit and pairs == ref) for pairs in branches]
        base = exact[base_role]

        def potential(pool):
            bits = [exact[j] for j in pool]  # infeasible padding cannot spoil
            return dict(rescue=int(not base and any(bits)), spoil=int(base and not all(bits)),
                        oracle=int(base or any(bits)))

        return dict(base=base, branches=exact, full=potential(legal), top2=potential(top2))

    return dict(action=int(hit), base_role=base_role, top2=top2, legal=legal,
                opportunity=int(len(legal) >= 2), gold_full=int(gold in legal),
                gold_top2=int(gold in top2), direct=measure(direct), corrected=measure(corrected))


def aggregate(items):
    totals = score.aggregate(items)
    totals["opportunities"] = sum(r["opportunity"] for r in items.values())
    return totals


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("directory", "tokenizer", "desks", "events", "output"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--v15", type=Path, default=score.V15)
    args = cli.parse_args()
    d, repair = score.contract(args.v15)
    tok, roles, cases, book = score.prepare(args, d, repair)
    body = args.events.read_bytes()
    pred = predictions(body, d.key, tok, roles, cases, repair, book)
    judge = json.loads((args.directory / "slot-judge.json").read_bytes())
    check(d.key(judge) == d.JUDGE, "judge digest")
    targets = {d.key(r["case"]): r for r in judge["dev"]}
    items = {i: grade(p, targets[i], roles) for i, p in pred.items()}
    result = dict(scope="open-development", events_sha256=sha256(body).hexdigest(),
                  items=items, aggregate=aggregate(items))
    with args.output.open("x") as stream:
        stream.write(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n")
    print(json.dumps(result["aggregate"], sort_keys=True))


if __name__ == "__main__":
    main()
