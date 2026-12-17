"""Grade complete open-development panels on the grading host. Never execute calls."""
import argparse
import ast
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import runpy
from types import SimpleNamespace

V15 = Path(__file__).resolve().parent.parent / "inkling_warp_v15"
DESKS_SHA = "115e656fc05a1a4bdc4c7fdf1ea4173b2a0fa6ef2e95ec32554cbd71ac6dff54"
END, MODEL, USER, TXT, BAR, EQ = 200010, 200001, 200000, 200004, 91, 28


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def contract(root):
    # Import just the four fit-only lookup functions, without the report loaders.
    check(__debug__, "lookup.align requires Python assertions")
    d = SimpleNamespace(**runpy.run_path(str(root / "desks.py")))
    dom = {a: desk for desk, group in d.DESKS.items() for a in group.split()}
    path = root / "lookup.py"
    tree = ast.parse(path.read_bytes(), str(path))
    wanted = {"align", "makebook", "matches", "modify"}
    tree.body = [x for x in tree.body if isinstance(x, ast.FunctionDef) and x.name in wanted]
    scope = dict(DOM=dom, Counter=Counter, defaultdict=defaultdict)
    exec(compile(tree, str(path), "exec"), scope)
    return d, SimpleNamespace(**{name: scope[name] for name in wanted})


def sample(tasks, key):
    selected = {}
    for desk, data in tasks.items():
        near = data["dev"]["near"]
        check(len(near) % 2 == 0, "odd desk size")
        order = sorted(near, key=lambda r: key(["referee-1017", r["case"]]))
        for row in order[:len(near) // 2]:
            ident = key(row["case"])
            check(ident not in selected, "duplicate sampled case")
            selected[ident] = (desk, row)
    return selected


def prepare(args, d, repair):
    from tokenizers import Tokenizer

    raw = json.loads((args.directory / "slot-inputs.json").read_bytes())
    check(d.key(raw) == d.INPUT, "input digest")
    body = args.desks.read_bytes()
    check(sha256(body).hexdigest() == DESKS_SHA, "desks digest")
    tasks = json.loads(body)
    check(tasks.keys() == d.DESKS.keys(), "desks")
    check(sha256(args.tokenizer.read_bytes()).hexdigest() == d.TOKEN, "tokenizer digest")
    tok = Tokenizer.from_file(str(args.tokenizer))
    fit = []
    for desk, group in d.DESKS.items():
        rows = []
        for action in group.split():
            pool = [r for r in raw["fit"] if r["action"] == action]
            rows += sorted(pool, key=lambda r: d.key(["desks-v1", r["case"]]))[:6]
        check([r["case"] for r in rows] == [r["case"] for r in tasks[desk]["fit"]], "fit split")
        fit += rows
    roles = sorted({role for row in fit for role, _ in row["args"]})
    check(len(fit) == 192 and len(roles) == 38, "fit vocabulary")
    selected = sample(tasks, d.key)
    check(len(selected) == 64, "sample size")
    texts = {d.key(r["case"]): r["text"] for r in raw["dev"]}
    cases = {}
    for ident, (desk, row) in selected.items():
        seq = row["ids"]
        start = len(seq) - 1 - seq[::-1].index(USER)
        check(seq[start + 1] == TXT and seq[-3:] == [END, MODEL, TXT], "prompt")
        text = tok.decode(seq[start + 2:-3], skip_special_tokens=False)
        check(text == texts[ident], "prompt text")
        cases[ident] = (d.DESKS[desk].split(), text)
    return tok, roles, cases, repair.makebook(fit)


def parse(ids, actions, roles, text, tok, repair):
    # Independent complete-call grammar. Re-encode each atom separately, as in
    # call_language. An actual legal suffix witnesses every prefix budget.
    check(isinstance(ids, list) and 1 <= len(ids) <= 48 and ids[-1] == END, "termination")
    check(all(type(i) is int and 0 <= i < 2**32 for i in ids) and END not in ids[:-1], "token IDs")
    action, *fields = tok.decode(ids[:-1], skip_special_tokens=False).split("|")
    check(action in actions and 1 <= len(fields) <= 4, "action or field count")
    encode = lambda x: tok.encode(x, add_special_tokens=False).ids
    canonical = encode(action)
    pairs = []
    for field in fields:
        check(field.count("=") == 1, "field syntax")
        name, value = field.split("=")
        check(name in roles and value and value == " ".join(value.split()), "field or value")
        canonical += [BAR] + encode(name) + [EQ] + encode(value)
        pairs.append((name, value))
    check(canonical + [END] == ids, "noncanonical tokens")
    repair.align(text, pairs)  # earliest contiguous matches in mention order
    return action, pairs


def panel(event, case, roles, tok, repair, book):
    actions, text = case
    action, base = parse(event["base"], actions, roles, text, tok, repair)
    base_role = roles.index(base[0][0])
    candidates = repair.matches(book, text, action, 1, 1)
    n = len(roles)
    check(isinstance(event["branches"], list) and len(event["branches"]) == n, "panel length")
    direct, corrected, scores = [None] * n, [None] * n, [None] * n
    for branch in event["branches"]:
        j, ids, p = branch["role"], branch["ids"], branch["logp"]
        check(type(j) is int and 0 <= j < n and scores[j] is None, "role index")
        check(type(p) in (float, int) and math.isfinite(p) and p <= 0, "role logp")
        a, pairs = parse(ids, actions, roles, text, tok, repair)
        check(a == action and pairs[0][0] == roles[j], "changed action or wrong first role")
        check(j != base_role or ids == event["base"], "base mismatch")
        fixed = repair.modify(text, pairs, candidates, "gaplabel")
        check(1 <= len(fixed) <= 4, "repair length")
        repair.align(text, fixed)
        direct[j], corrected[j], scores[j] = pairs, fixed, p
    top2 = sorted(range(n), key=lambda j: (-scores[j], j))[:2]
    return action, base_role, top2, direct, corrected


def predictions(body, key, tok, roles, cases, repair, book):
    out = {}
    for line in body.splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        if event.get("event") != "panel":
            continue
        ident = key(event["case"])
        check(ident in cases and ident not in out, "unexpected or duplicate panel")
        out[ident] = panel(event, cases[ident], roles, tok, repair, book)
    check(out.keys() == cases.keys(), "missing panels")
    return out


def grade(pred, target, roles):
    action, base_role, top2, direct, corrected = pred
    hit = action == target["action"]
    ref = list(map(tuple, target["args"]))
    first = ref[0][0]

    def measure(branches):
        exact = [int(hit and pairs == ref) for pairs in branches]
        base = exact[base_role]

        def potential(bits):
            # The original call remains available even when outside the top two.
            return dict(rescue=int(not base and any(bits)), spoil=int(base and not all(bits)),
                        oracle=int(base or any(bits)))

        return dict(base=base, branches=exact, full=potential(exact),
                    top2=potential([exact[j] for j in top2]))

    return dict(action=int(hit), base_role=base_role, top2=top2,
                gold_full=int(first in roles), gold_top2=int(first in [roles[j] for j in top2]),
                direct=measure(direct), corrected=measure(corrected))


def aggregate(items):
    rows = list(items.values())
    result = {k: sum(r[k] for r in rows) for k in ("action", "gold_full", "gold_top2")}
    result["cases"] = len(rows)
    for arm in ("direct", "corrected"):
        a = [r[arm] for r in rows]
        result[arm] = dict(base=sum(r["base"] for r in a),
                           branches=list(map(sum, zip(*(r["branches"] for r in a), strict=True))))
        for pool in ("full", "top2"):
            result[arm][pool] = {k: sum(r[pool][k] for r in a) for k in ("rescue", "spoil", "oracle")}
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("directory", "tokenizer", "desks", "events", "output"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--v15", type=Path, default=V15)
    args = cli.parse_args()
    d, repair = contract(args.v15)
    tok, roles, cases, book = prepare(args, d, repair)
    body = args.events.read_bytes()
    pred = predictions(body, d.key, tok, roles, cases, repair, book)
    # No development labels are loaded until the full panel has passed.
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
