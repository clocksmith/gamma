"""Splits GSM8K for the G1 v6 plan and fixes every reading order before any reading. Keys are copied by ID, never printed.

  split_v6.py dry  OLD TOKENIZER PROMPT OUT            counts and checks only; writes nothing
  split_v6.py seal OLD TOKENIZER PROMPT OUT PLAN_LIST  writes the split, the reading orders, the keys per part and seal-v6.json, once

OLD is the closed plan's folder, read only; it and TOKENIZER and PROMPT are pinned by hash. PLAN_LIST is the frozen v6 plan's sha256 list:
every file it names is checked, and the list and those files are recorded. Every file written is read-only (0400), and OUT must not exist.
Rules:
  - groups: questions joined by a relation of 0.3 or more in the closed plan's pairs.json form one group; the partition must equal the closed
    split's groups exactly; a group never crosses a part or a reading block;
  - every group holding an official test question is for judging only, and comes first in the judge's group order;
  - the other groups are ordered by sha256("20270101:v6:" + first ID) and handed out in that order: screen 400, then fit 1,400, then the
    judge's filler; a part is filled to its exact size by whole groups in that order, skipping any group that would overflow it;
  - the 1,250 fit and judge are subsets of the 1,400 ones, filled the same way by walking the same order;
  - the reading order in every part is the closed plan's rule (run.py grouped), with related groups kept whole: the n mod 16 single questions
    that hash lowest ("short:") form a short block read last; the other groups, sorted by their longest question in tokens (the prompt's
    question suffix included, ties by hash), go first-fit into blocks of 16; the blocks are read in the order of a hash of their first ID ("block:");
  - the screen's second reading R: its 400 sorted by a hash of the ID alone ("R:"), in blocks of 16;
  - the screen's 5 folds: its 25 blocks, ordered by a hash of their first ID ("fold:"), dealt round-robin, exactly 5 per fold.
"""
import collections, hashlib, json, os, sys

SEED = 20270101
SCREEN, BIG, SMALL, READ_G, FOLDS = 400, 1400, 1250, 16, 5
PINS = {  # the closed plan's inputs: split, questions and keys as in its seal.json; the others as read on 2027-01-01
    "src/train.jsonl": "17f347dc51477c50d4efb83959dbb7c56297aba886e5544ee2aaed3024813465",
    "src/test.jsonl": "3730d312f6e3440559ace48831e51066acaca737f6eabec99bccb9e4b3c39d14",
    "pairs.json": "aa50dffb6a3879f5a0b9134ef5ff96afb8a4233ad11eada4a7d06ea5af92b5f0",
    "split.jsonl": "10bd7d3a4b1751030549a61b7708a96d1f8655c3deff73a71043ebb189a63c73",
    "questions.jsonl": "1ca1b605d38337b15c33fa6866e4c425cc8a292f52ba76749f54edf3ada07255",
    "keys-fit.jsonl": "eb3b0757a66052faaa09a6c094453a0ab8e0d6d9f44757e7bab3858e0478b951",
    "keys-judge.jsonl": "89a8c0323c43db380ed0ed904ea9f5bedd0d661e6c76561f2176851011e23be2",
    "TOKENIZER": "b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04",
    "PROMPT": "fe736c5b9806e0813993176cc8f6380f5ded356d3a6b5a857ede82503f52c574",
}


def need(ok, msg):
    if not ok: raise ValueError(msg)


def sha(path):
    d = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): d.update(b)
    return d.hexdigest()


def h(tag, x): return hashlib.sha256(f"{SEED}:v6:{tag}{x}".encode()).hexdigest()


def lines(path):
    with open(path, encoding="utf-8") as f: return [json.loads(l) for l in f if l.strip()]


def fill(groups, size):
    """Whole groups in the given order until exactly `size`; a group that would overflow is skipped. Returns (taken groups, rest)."""
    taken, rest, n = [], [], 0
    for g in groups:
        if n + len(g) <= size: taken.append(g); n += len(g)
        else: rest.append(g)
    need(n == size, f"cannot fill {size} exactly with whole groups (got {n})")
    return taken, rest


def groups_of(n_train, n_test, pairs):
    """The related groups over train then test, as lists of IDs in index order."""
    n = n_train + n_test
    name = lambda i: f"train-{i}" if i < n_train else f"test-{i - n_train}"
    up = list(range(n))
    def top(x):
        while up[x] != x: up[x] = up[up[x]]; x = up[x]
        return x
    for s, a, b in pairs:
        need(0 <= a < n and 0 <= b < n, "a relation names a question that doesn't exist")
        if s >= .3: up[top(a)] = top(b)
    members = collections.defaultdict(list)
    for i in range(n): members[top(i)].append(i)
    return [[name(i) for i in sorted(g)] for g in members.values()]


def same_partition(groups, old_rows):
    """True if the groups are exactly the closed split's groups, whatever their names and parts."""
    old = collections.defaultdict(set)
    for r in old_rows: old[r["group"]].add(r["id"])
    return {frozenset(g) for g in groups} == {frozenset(g) for g in old.values()}


def blocks(groups, length):
    """The reading blocks of one part, in reading order: the closed rule with related groups kept whole."""
    n = sum(map(len, groups))
    key = lambda i: (length[i], h("", i))
    short = sorted((g[0] for g in groups if len(g) == 1), key=lambda i: h("short:", i))[:n % READ_G]
    need(len(short) == n % READ_G, "too few single questions for the short block")
    gone = set(short)
    units = sorted((sorted(g, key=key) for g in groups if not (len(g) == 1 and g[0] in gone)), key=lambda g: (max(length[i] for i in g), h("", g[0])))
    out = []
    for g in units:
        room = next((b for b in out if len(b) + len(g) <= READ_G), None)
        if room is None: room = []; out.append(room)
        room.extend(g)
    need(all(len(b) == READ_G for b in out), "the groups cannot fill whole blocks of 16")
    out.sort(key=lambda b: h("block:", b[0]))
    return out + ([sorted(short, key=key)] if short else [])


def build(groups, length):
    """The two versions of the split, each part's rows in reading order, and the screen's reading R and folds."""
    with_test = sorted((g for g in groups if any(i.startswith("test-") for i in g)), key=lambda g: h("", g[0]))
    train_only = sorted((g for g in groups if not any(i.startswith("test-") for i in g)), key=lambda g: h("", g[0]))
    screen, rest = fill(train_only, SCREEN)
    fit_big, rest = fill(rest, BIG)
    test_items = sum(map(len, with_test))
    need(test_items <= BIG, "more official test questions than the judge holds")
    filler, _ = fill(rest, BIG - test_items)
    judge_big = with_test + filler
    fit_small, _ = fill(fit_big, SMALL)
    judge_small, _ = fill(judge_big, SMALL)
    gid = {i: "g-" + g[0] for g in groups for i in g}
    def rows(parts):
        return [dict(id=i, group=gid[i], part=part, block=k) for part, gs in parts for k, b in enumerate(blocks(gs, length)) for i in b]
    big = rows((("screen", screen), ("fit", fit_big), ("judge", judge_big)))
    small = rows((("screen", screen), ("fit", fit_small), ("judge", judge_small)))
    layout = folds(big)
    check(big, small, layout)
    return big, small, layout


def folds(rows):
    """The screen's blocks with their folds, and its second reading R."""
    s = [r for r in rows if r["part"] == "screen"]
    reading = [[r["id"] for r in s if r["block"] == k] for k in range(max(r["block"] for r in s) + 1)]
    need(len(reading) * READ_G == len(s) == SCREEN and all(len(b) == READ_G for b in reading), "the screen is not whole blocks of 16")
    need(len(reading) % FOLDS == 0, "the blocks don't deal evenly into folds")
    order = sorted(range(len(reading)), key=lambda k: h("fold:", reading[k][0]))
    fold_of = {k: pos % FOLDS for pos, k in enumerate(order)}
    ids_r = sorted((r["id"] for r in s), key=lambda i: h("R:", i))
    return {"reading_group_size": READ_G, "folds": FOLDS,
            "reading_groups": [{"k": k, "fold": fold_of[k], "ids": b} for k, b in enumerate(reading)],
            "reading_R": [ids_r[k:k + READ_G] for k in range(0, SCREEN, READ_G)]}


def check(big, small, layout):
    for rows, f, j in ((big, BIG, BIG), (small, SMALL, SMALL)):
        c = collections.Counter(r["part"] for r in rows)
        need(c == {"screen": SCREEN, "fit": f, "judge": j}, f"part sizes {dict(c)}")
        ids = [r["id"] for r in rows]; need(len(ids) == len(set(ids)), "an ID is in two places")
        home = {}
        for r in rows: need(home.setdefault(r["group"], (r["part"], r["block"])) == (r["part"], r["block"]), f"{r['group']} crosses a part or a block")
        need(all(r["part"] == "judge" for r in rows if r["id"].startswith("test-")), "an official test question is outside judging")
        for part, size in (("screen", SCREEN), ("fit", f), ("judge", j)):
            sizes = collections.Counter(r["block"] for r in rows if r["part"] == part)
            want = [READ_G] * (size // READ_G) + ([size % READ_G] if size % READ_G else [])
            need([sizes[k] for k in range(len(sizes))] == want, f"{part}: the blocks are not 16 each with the short block last")
            need([r["block"] for r in rows if r["part"] == part] == sorted(r["block"] for r in rows if r["part"] == part), f"{part}: rows are not in reading order")
    need([r for r in big if r["part"] == "screen"] == [r for r in small if r["part"] == "screen"], "the screen differs between the versions")
    for part in ("fit", "judge"):
        need({r["id"] for r in small if r["part"] == part} <= {r["id"] for r in big if r["part"] == part}, f"the 1,250 {part} is not inside the 1,400 one")
    need(collections.Counter(x["fold"] for x in layout["reading_groups"]) == {k: len(layout["reading_groups"]) // FOLDS for k in range(FOLDS)}, "uneven folds")
    screen = [r["id"] for r in big if r["part"] == "screen"]
    need([i for x in layout["reading_groups"] for i in x["ids"]] == screen, "the folds don't follow the reading order")
    need(sorted(i for b in layout["reading_R"] for i in b) == sorted(screen) and all(len(b) == READ_G for b in layout["reading_R"]), "reading R is not the screen in blocks of 16")


def token_lengths(questions, tokenizer, prompt):
    """As the closed run.py order(): tokens of the question and the prompt's question suffix, no special tokens."""
    from tokenizers import Tokenizer
    tok = Tokenizer.from_file(tokenizer)
    with open(prompt, encoding="utf-8") as f: suffix = json.load(f)["question_suffix_text"]
    return {r["id"]: len(tok.encode(r["question"] + suffix, add_special_tokens=False).ids) for r in lines(questions)}


def runtime():
    """What the reading order was computed with: it depends on tokenization."""
    try:
        import tokenizers; version = tokenizers.__version__
    except ImportError:
        version = None
    return {"python": sys.version.split()[0], "tokenizers": version}


def plan_list(path):
    """The frozen plan's list: every file it names must match it. Returns the list's hash and what it names."""
    base, named = os.path.dirname(os.path.abspath(path)), {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip(): continue
            want, name = line.split(None, 1); name = name.strip().lstrip("*")
            need(len(want) == 64 and name not in named, f"a bad line in the plan's list: {name}")
            need(sha(os.path.join(base, name)) == want, f"{name} does not match the plan's list")
            named[name] = want
    need(named, "the plan's list names no file")
    return {"list_sha256": sha(path), "files": named}


def run(mode, old, tokenizer, prompt, out, plan, pins=PINS, lengths_of=token_lengths):
    if sys.flags.optimize: sys.exit("refuses to run under python -O")
    paths = {**{k: os.path.join(old, k) for k in pins if k not in ("TOKENIZER", "PROMPT")}, "TOKENIZER": tokenizer, "PROMPT": prompt}
    got = {k: sha(paths[k]) for k in pins}
    for k, want in pins.items(): need(got[k] == want, f"{k} is not the pinned file")
    n_train, n_test = len(lines(paths["src/train.jsonl"])), len(lines(paths["src/test.jsonl"]))
    with open(paths["pairs.json"], encoding="utf-8") as f: groups = groups_of(n_train, n_test, json.load(f))
    matches = same_partition(groups, lines(paths["split.jsonl"]))
    need(matches, "the groups are not the closed split's groups")
    big, small, layout = build(groups, lengths_of(paths["questions.jsonl"], tokenizer, prompt))
    keys = {}
    for k in ("keys-fit.jsonl", "keys-judge.jsonl"):
        for r in lines(paths[k]): need(keys.setdefault(r["id"], r["key"]) == r["key"], "two keys for one ID")
    qids = {r["id"] for r in lines(paths["questions.jsonl"])}
    need(all(r["id"] in keys and r["id"] in qids for r in big + small), "a split ID has no key or no question")
    count = lambda rows, p: sum(r["part"] == p for r in rows)
    summary = {"seed": SEED, "partition_matches_closed_split": matches,
               "counts_1400": {p: count(big, p) for p in ("screen", "fit", "judge")}, "counts_1250": {p: count(small, p) for p in ("screen", "fit", "judge")},
               "test_in_judge_1400": sum(r["id"].startswith("test-") for r in big), "test_in_judge_1250": sum(r["id"].startswith("test-") for r in small),
               "groups_of_2_or_more_1400": {p: sum(c > 1 for c in collections.Counter(r["group"] for r in big if r["part"] == p).values()) for p in ("screen", "fit", "judge")},
               "short_block_1400": {p: BIG % READ_G for p in ("fit", "judge")}, "short_block_1250": {p: SMALL % READ_G for p in ("fit", "judge")}}
    if mode == "dry": return summary
    plan_record = plan_list(plan)
    os.makedirs(out)                                          # refuses an existing folder: a seal is made once
    files = {}
    def write(name, text):
        path = os.path.join(out, name)
        with open(path, "x", encoding="utf-8") as f: f.write(text)
        os.chmod(path, 0o400); files[name] = sha(path)
    jl = lambda rows: "".join(json.dumps(r) + "\n" for r in rows)
    write("split-1400.jsonl", jl(big)); write("split-1250.jsonl", jl(small))
    write("screen-folds.json", json.dumps(layout, indent=1))
    write("keys-screen.jsonl", jl(dict(id=r["id"], key=keys[r["id"]]) for r in big if r["part"] == "screen"))
    for tag, rows in (("1400", big), ("1250", small)):
        for part in ("fit", "judge"):
            write(f"keys-{part}-{tag}.jsonl", jl(dict(id=r["id"], key=keys[r["id"]]) for r in rows if r["part"] == part))
    seal = {"record": "g1_v6_split_seal", "plan": plan_record, "script_sha256": sha(os.path.abspath(__file__)), "runtime": runtime(), "inputs": got, "files": files, **summary}
    path = os.path.join(out, "seal-v6.json")
    with open(path, "x", encoding="utf-8") as f: json.dump(seal, f, indent=1)
    os.chmod(path, 0o400)
    return {"seal-v6.json": sha(path), "plan_list_sha256": plan_record["list_sha256"], **summary}


def main(argv):
    if len(argv) < 5 or argv[0] not in ("dry", "seal") or (argv[0] == "seal") != (len(argv) == 6):
        sys.exit(__doc__)
    print(json.dumps(run(argv[0], *argv[1:5], argv[5] if len(argv) == 6 else None), indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
