"""Tests split_v6 on synthetic data only: no private file is read. Writes only into a temporary folder."""
import collections, json, os, random, stat, sys, tempfile
if sys.flags.optimize: sys.exit("run the tests without -O")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import split_v6 as S

N_TRAIN, N_TEST = 7473, 1319
IDS = [f"train-{i}" for i in range(N_TRAIN)] + [f"test-{i}" for i in range(N_TEST)]


def synthetic(seed=7):
    rng = random.Random(seed); n = N_TRAIN + N_TEST
    pairs = [[rng.choice((.2, .35, .9)), rng.randrange(n), rng.randrange(n)] for _ in range(300)]
    pairs.append([.95, 5, N_TRAIN + 3])                                   # a train question related to a test question
    return pairs, {i: rng.randrange(40, 220) for i in IDS}


def refuses(f, *a, **k):
    try: f(*a, **k)
    except ValueError: return True
    return False


def part(rows, p): return [r for r in rows if r["part"] == p]


def test_split():
    pairs, length = synthetic()
    groups = S.groups_of(N_TRAIN, N_TEST, pairs)
    big, small, layout = S.build(groups, length)
    ids = lambda rows, p: [r["id"] for r in part(rows, p)]
    assert [len(part(big, p)) for p in ("screen", "fit", "judge")] == [400, 1400, 1400]
    assert [len(part(small, p)) for p in ("screen", "fit", "judge")] == [400, 1250, 1250]
    assert "train-5" in ids(big, "judge") and "train-5" in ids(small, "judge"), "a train question related to a test one is judged"
    grp = {r["id"]: r["group"] for r in small}
    with_test = {grp[x] for x in ids(small, "judge") if x.startswith("test-")}
    assert all(grp[x] in with_test for x in ids(small, "judge")), "the 1,250 judge holds only groups with an official test question"
    assert sum(x.startswith("test-") for x in ids(big, "judge")) == N_TEST
    assert S.build(groups, length) == (big, small, layout), "the split is deterministic"
    for rows in (big, small):                                             # the rule is tested on related groups in every part
        for p in ("screen", "fit", "judge"):
            assert any(v > 1 for v in collections.Counter(r["group"] for r in part(rows, p)).values()), p
    for rows, size in ((big, 1400), (small, 1250)):                       # the short block: the singles that hash lowest, read last
        for p in ("fit", "judge"):
            rs = part(rows, p); last = max(r["block"] for r in rs)
            c = collections.Counter(r["group"] for r in rs)
            singles = sorted((r["id"] for r in rs if c[r["group"]] == 1), key=lambda i: S.h("short:", i))
            assert {r["id"] for r in rs if r["block"] == last} == set(singles[:size % 16])
    spread = lambda bl: sum(max(length[i] for i in b) - min(length[i] for i in b) for b in bl) / len(bl)
    assert spread([x["ids"] for x in layout["reading_groups"]]) < spread(layout["reading_R"]) / 3, "blocks of S are sorted by length, R's are not"
    assert collections.Counter(x["fold"] for x in layout["reading_groups"]) == {k: 5 for k in range(5)}
    assert [i for x in layout["reading_groups"] for i in x["ids"]] == ids(big, "screen")
    assert sorted(i for b in layout["reading_R"] for i in b) == sorted(ids(big, "screen")) and layout["reading_R"] != [x["ids"] for x in layout["reading_groups"]]
    fold_of = {i: x["fold"] for x in layout["reading_groups"] for i in x["ids"]}
    sg = {r["id"]: r["group"] for r in part(big, "screen")}
    assert all(len({fold_of[i] for i in sg if sg[i] == g}) == 1 for g in set(sg.values())), "a related group crosses folds"


def test_rules():
    g = S.groups_of(10, 2, [[.29, 0, 1]]); assert ["train-0"] in g and ["train-1"] in g, "a relation below 0.3 never joins"
    g = S.groups_of(10, 2, [[.3, 0, 11]]); assert ["train-0", "test-1"] in g, "one at 0.3 does"
    assert refuses(S.groups_of, 10, 2, [[.5, 0, 12]]), "a relation to a question that doesn't exist refuses"
    groups = S.groups_of(N_TRAIN, N_TEST, synthetic()[0])
    old = [dict(id=i, group=f"x{k}", part="fit") for k, gr in enumerate(groups) for i in gr]
    assert S.same_partition(groups, old)
    moved = [dict(r) for r in old]; moved[0]["group"] = moved[-1]["group"]
    assert not S.same_partition(groups, moved)
    names = [f"train-{i}" for i in range(32)]
    assert refuses(S.blocks, [names[0:9], names[9:18], names[18:27], names[27:32]], {i: 50 for i in names}), "groups that can't fill blocks of 16 refuse"
    assert refuses(S.fill, [[1, 2], [3, 4]], 3), "an exact fill that can't be made refuses"


def test_seal():
    pairs, length = synthetic()
    groups = S.groups_of(N_TRAIN, N_TEST, pairs)
    with tempfile.TemporaryDirectory() as tmp:
        old, plan = os.path.join(tmp, "old"), os.path.join(tmp, "plan")
        os.makedirs(os.path.join(old, "src")); os.makedirs(plan)
        def put(path, text):
            with open(path, "w", encoding="utf-8") as f: f.write(text)
        jl = lambda rows: "".join(json.dumps(r) + "\n" for r in rows)
        put(os.path.join(old, "src/train.jsonl"), jl(dict(question=f"q{i}", answer="#### 1") for i in range(N_TRAIN)))
        put(os.path.join(old, "src/test.jsonl"), jl(dict(question=f"t{i}", answer="#### 1") for i in range(N_TEST)))
        put(os.path.join(old, "pairs.json"), json.dumps(pairs))
        put(os.path.join(old, "split.jsonl"), jl(dict(id=i, group=f"old{k}", part="fit") for k, gr in enumerate(groups) for i in gr))
        put(os.path.join(old, "questions.jsonl"), jl(dict(id=i, question=f"question {i}") for i in IDS))
        put(os.path.join(old, "keys-fit.jsonl"), jl(dict(id=i, key=str(n)) for n, i in enumerate(IDS) if n % 2 == 0))
        put(os.path.join(old, "keys-judge.jsonl"), jl(dict(id=i, key=str(n)) for n, i in enumerate(IDS) if n % 2 == 1))
        tok, prompt = os.path.join(tmp, "tokenizer.json"), os.path.join(tmp, "prompt.json")
        put(tok, "{}"); put(prompt, json.dumps({"question_suffix_text": "?"}))
        put(os.path.join(plan, "a.json"), "{}"); put(os.path.join(plan, "b.py"), "pass\n")
        listing = os.path.join(plan, "plan.sha256")
        put(listing, "".join(f"{S.sha(os.path.join(plan, n))}  {n}\n" for n in ("a.json", "b.py")))
        where = lambda k: tok if k == "TOKENIZER" else prompt if k == "PROMPT" else os.path.join(old, k)
        pins = {k: S.sha(where(k)) for k in S.PINS}
        fake = lambda q, t, p: length
        out = os.path.join(tmp, "out")
        r = S.run("seal", old, tok, prompt, out, listing, pins=pins, lengths_of=fake)
        with open(os.path.join(out, "seal-v6.json"), encoding="utf-8") as f: seal = json.load(f)
        assert r["seal-v6.json"] == S.sha(os.path.join(out, "seal-v6.json")) and r["partition_matches_closed_split"] is True
        assert seal["runtime"]["python"] == sys.version.split()[0] and set(seal["runtime"]) == {"python", "tokenizers"}
        assert seal["plan"] == {"list_sha256": S.sha(listing), "files": {"a.json": S.sha(os.path.join(plan, "a.json")), "b.py": S.sha(os.path.join(plan, "b.py"))}}
        assert set(seal["files"]) == {"split-1400.jsonl", "split-1250.jsonl", "screen-folds.json", "keys-screen.jsonl",
                                      "keys-fit-1400.jsonl", "keys-judge-1400.jsonl", "keys-fit-1250.jsonl", "keys-judge-1250.jsonl"}
        assert sorted(os.listdir(out)) == sorted(list(seal["files"]) + ["seal-v6.json"])
        for name in os.listdir(out):
            path = os.path.join(out, name)
            assert stat.S_IMODE(os.stat(path).st_mode) == 0o400, name
            if name != "seal-v6.json": assert S.sha(path) == seal["files"][name], name
        split = S.lines(os.path.join(out, "split-1400.jsonl"))
        source = {i: str(n) for n, i in enumerate(IDS)}
        for p in ("fit", "judge"):
            k = S.lines(os.path.join(out, f"keys-{p}-1400.jsonl"))
            assert [x["id"] for x in k] == [x["id"] for x in split if x["part"] == p] and all(x["key"] == source[x["id"]] for x in k)
        big, _, layout = S.build(groups, length)
        assert split == big and S.lines(os.path.join(out, "split-1250.jsonl")) == S.build(groups, length)[1]
        with open(os.path.join(out, "screen-folds.json"), encoding="utf-8") as f: assert json.load(f) == layout
        try:
            S.run("seal", old, tok, prompt, out, listing, pins=pins, lengths_of=fake); raise AssertionError("a second seal into the same folder must refuse")
        except FileExistsError:
            pass
        out2 = os.path.join(tmp, "out2")
        with open(os.path.join(plan, "b.py"), "a", encoding="utf-8") as f: f.write("# changed\n")
        assert refuses(S.run, "seal", old, tok, prompt, out2, listing, pins=pins, lengths_of=fake) and not os.path.exists(out2), "a changed plan file refuses before writing"
        assert refuses(S.run, "dry", old, tok, prompt, out2, None, pins={**pins, "pairs.json": "0" * 64}, lengths_of=fake), "a changed input refuses"
        put(os.path.join(old, "split.jsonl"), jl(dict(id=i, group="one" if n < 2 else f"old{n}", part="fit") for n, i in enumerate(IDS)))
        assert refuses(S.run, "dry", old, tok, prompt, out2, None, pins={**pins, "split.jsonl": S.sha(os.path.join(old, "split.jsonl"))}, lengths_of=fake), \
            "groups unlike the closed split's refuse"
        assert not os.path.exists(out2)


def main():
    test_split(); test_rules(); test_seal()
    print("split_v6: ok")


if __name__ == "__main__":
    main()
