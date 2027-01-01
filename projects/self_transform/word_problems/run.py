"""From the reader's output to the verdict, in an order that can't be turned round.

  run.py seal                        once, before anything else: questions without keys, the keys of each side in a file of its own, and all hashes, the prompt's too
  run.py group                       once, before any model reads the 400: adds the hash of groups.json (group size, step and reader settings) to the seal
  run.py input PART... --out FILE    questions for the reader (preparation, fit, judge), in its groups; "judge" only after the frozen fit took the states in
  run.py room                        after the 400: price, share of wrong and invalid answers, room above the rival, whether the run may start, and the prompt file for it
  run.py correct                     once at most, and only if more than 5% of the 400 were invalid: takes a new prompt, and the 400 are read again
  run.py fit                         reads the answers of preparation and fit, marks them, fits, saves the frozen fit and every hash it depends on
  run.py predict                     scores the judging answers with the frozen fit, saves the scores and their hash; the judging keys stay closed
  run.py verdict                     checks every hash, opens the judging keys once, and writes result.json
"""
import argparse, collections, hashlib, json, os, pickle, sys
from decimal import Decimal
from pathlib import Path
import numpy as np
from tokenizers import Tokenizer
import late, score as S

PLACES = ["l_out-17", "l_out-35", "l_out-47", "result_norm"]                  # the layers that end pass 1, 2 and 3, and the final state
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
lines = lambda path: [json.loads(x) for x in open(path)]


def fresh(path, data):
    """Writes a new file and refuses to replace one."""
    with open(path, "xb") as f: f.write(data)
    return hashlib.sha256(data).hexdigest()


SIDES = dict(preparation="fit", fit="fit", judge="judge")
KEYS = {side: f"keys-{side}.jsonl" for side in ("fit", "judge")}
GROUPS = "groups.json"


def eight(prompt):
    """The 400 are always read with eight samples. Returns the prompt's hash."""
    if json.loads(Path(prompt).read_text())["sample_count"] != 8: raise ValueError("the prompt must ask for eight samples")
    return sha(prompt)


def seal(a):
    """The only place that reads the source, where questions and keys stand together."""
    split = lines(a.home / "split.jsonl"); side = {r["id"]: SIDES[r["part"]] for r in split}; home = {}
    if len(side) != len(split) or any(home.setdefault(r["group"], side[r["id"]]) != side[r["id"]] for r in split): raise ValueError("an ID appears twice, or a group stands on both sides")
    q, k = [], {"fit": [], "judge": []}
    for part in ("train", "test"):
        for i, r in enumerate(lines(a.home / f"src/{part}.jsonl")):
            name = f"{part}-{i}"; q.append(dict(id=name, question=r["question"])); k[side[name]].append(dict(id=name, key=r["answer"].rsplit("####", 1)[1].strip().replace(",", "")))
    if {r["id"] for r in q} != set(side): raise ValueError("split and source differ")
    pack = lambda rows: "".join(json.dumps(r) + "\n" for r in rows).encode(); files = {"questions.jsonl": pack(q), **{KEYS[x]: pack(k[x]) for x in k}}
    note = {name: fresh(a.home / name, data) for name, data in files.items()}; note["split.jsonl"] = sha(a.home / "split.jsonl"); note["prompt"] = eight(a.prompt)
    for x in KEYS.values(): os.chmod(a.home / x, 0o400)
    print("sealed", fresh(a.home / "seal.json", json.dumps(note, indent=1).encode()), dict(collections.Counter(r["part"] for r in split)))


def sealed(home, *names):
    """Checks the named files against the seal and returns the seal's own hash."""
    note = json.loads((home / "seal.json").read_text())
    for name in names:
        if sha(home / name) != note[name]: raise ValueError(f"{name} has changed since the seal")
    return sha(home / "seal.json")


def settings(home, check=True):
    """Group size, step and the reader's settings that every reading must show in its timing file (amendment of 2027-01-01)."""
    if check and GROUPS not in json.loads((home / "seal.json").read_text()): raise ValueError("groups.json isn't sealed yet: run.py group")
    if check: sealed(home, GROUPS)
    g = json.loads((home / GROUPS).read_text()); same = g["same"]
    if g["group"] not in (16, 24) or same.get("group") != g["group"] or same.get("ubatch") != g["ubatch"] or not 0 < g["ubatch"] <= 256: raise ValueError("groups.json doesn't hold one group size of 16 or 24 and a step of at most 256")
    return g


def group(a):
    """Seals groups.json once. Nothing else in the seal changes."""
    note = json.loads((a.home / "seal.json").read_text()); settings(a.home, False)
    if GROUPS in note: raise ValueError("the groups are sealed already")
    new = a.home / "seal.json.new"; fresh(new, json.dumps({**note, GROUPS: sha(a.home / GROUPS)}, indent=1).encode()); os.replace(new, a.home / "seal.json"); print("groups sealed", sha(a.home / "seal.json"))


def grouped(ids, length, size):
    """The order of the groups: the n mod size IDs that hash lowest form a short group, read last; the others are sorted by tokens and cut into groups; groups go in the order of a hash of their first ID."""
    short = set(sorted(ids, key=lambda i: S.order(f"short:{i}"))[:len(ids) % size]); by = lambda i: (length[i], S.order(i))
    rest = sorted((i for i in ids if i not in short), key=by); cut = sorted((rest[k:k + size] for k in range(0, len(rest), size)), key=lambda g: S.order(f"group:{g[0]}"))
    return [i for g in cut for i in g] + sorted(short, key=by)


def order(home, parts, tokenizer, prompt):
    """Every reading of these parts must come in exactly this order."""
    q, text = questions(home), Text(tokenizer, prompt); suffix = json.loads(Path(prompt).read_text())["question_suffix_text"]
    ids = [r["id"] for r in lines(home / "split.jsonl") if r["part"] in parts]
    return grouped(ids, {i: len(text.ids(q[i] + suffix)) for i in ids}, settings(home)["group"])


def questions(home):
    sealed(home, "questions.jsonl", "split.jsonl"); return {r["id"]: r["question"] for r in lines(home / "questions.jsonl")}


def keys(home, side, ids, some=False):
    """The right numbers of one side only."""
    sealed(home, KEYS[side]); out = {r["id"]: Decimal(r["key"]) for r in lines(home / KEYS[side])}
    if set(ids) != set(out) and not (some and set(ids) < set(out)): raise ValueError("answers and keys don't belong together")
    return {i: out[i] for i in ids}


def reader_input(home, parts, prompt, tokenizer):
    at = {i: k for k, i in enumerate(order(home, parts, tokenizer, prompt))}; q = questions(home); text = json.loads(Path(prompt).read_text())
    return [dict(id=r["id"], group=r["group"], opening_text=text["opening_text"], question_text=q[r["id"]] + text["question_suffix_text"],
                 yes_no_ask_text=text["yes_no_ask_text_after_end_message"], max_tokens=S.CAP) for r in sorted((r for r in lines(home / "split.jsonl") if r["part"] in parts), key=lambda r: at[r["id"]])]


def mix(x):
    x = (x + 0x9E3779B97F4A7C15) % 2 ** 64; x = (x ^ x >> 30) * 0xBF58476D1CE4E5B9 % 2 ** 64; x = (x ^ x >> 27) * 0x94D049BB133111EB % 2 ** 64
    return x ^ x >> 31


def seed(ident, k, base=S.SEED):
    """The reader's rule for the seed of sample k: it depends on the ID and on k, never on the order of the rows."""
    h = 0xCBF29CE484222325 ^ mix(base)
    for c in json.dumps(ident).encode() + b"\xff": h = (h ^ c) * 0x100000001B3 % 2 ** 64
    return mix((h ^ k) * 0x100000001B3 % 2 ** 64)


class Text:
    """The tokenizer's own view, so that no text from the reader has to be believed."""
    def __init__(self, tokenizer, prompt):
        self.tok = Tokenizer.from_file(str(tokenizer)); self.prompt = json.loads(Path(prompt).read_text()); self.count = self.prompt["sample_count"]; self.ends = {self.tok.token_to_id(x) for x in self.prompt["stop_tokens"]}
        self.opening = self.ids(self.prompt["opening_text"]); self.digits = {i for t, i in self.tok.get_vocab().items() if any("0" <= c <= "9" for c in t)}
        self.special = set(self.tok.get_added_tokens_decoder()); self.digits -= self.special
        if None in self.ends: raise ValueError("a stop token is unknown to the tokenizer")

    def ids(self, text): return self.tok.encode(text, add_special_tokens=False).ids

    def value(self, who, ids, text, reason):
        """The number that the tokens spell, after checking that text, end and tokens agree."""
        ended = bool(ids) and ids[-1] in self.ends; mine = self.tok.decode(ids, skip_special_tokens=True)
        if mine != text or any(t in self.ends for t in ids[:-1]) or len(ids) > S.CAP or reason not in (("eos", "stop_token") if ended else ("max_tokens",)) or (not ended and len(ids) != S.CAP):
            raise ValueError(f"{who}: text, tokens and end don't agree")
        return None if any(t in self.special for t in ids[:-1]) else S.parse(mine, ended)          # a hidden sign inside makes the answer invalid

    def check(self, r, question):
        if r["faults"] != {}: raise ValueError("a planted fault is switched on")
        want = self.opening + self.ids(question + self.prompt["question_suffix_text"])
        if r["prompt_ids"] != want or r["n_question"] != len(want): raise ValueError(f"{r['id']}: the reader was given another text")
        if [t["token"] for t in r["generated"]] != r["answer_ids"] or [t["pos"] for t in r["generated"]] != list(range(len(r["answer_ids"]))): raise ValueError(f"{r['id']}: values and tokens don't agree")
        if [(x["sample_idx"], x["seed"]) for x in r.get("samples", [])] != [(k, seed(r["id"], k)) for k in range(self.count)]: raise ValueError(f"{r['id']}: samples are missing, repeated or drawn with other seeds")
        return self.value(r["id"], r["answer_ids"], r["answer_text"], r["stop_reason"]), [self.value(r["id"], x["token_ids"], x["text"], x["stop_reason"]) for x in r.get("samples", [])]


def answers(home, parts, folder, tokenizer, prompt):
    """Rows for the scoring and the states at two places: the end of the question, and the last token of the number."""
    split = {r["id"]: r for r in lines(home / "split.jsonl") if r["part"] in parts}; q = questions(home); want = order(home, parts, tokenizer, prompt)
    got = lines(folder / "answers.jsonl"); meta = json.loads((folder / "states.bin.meta.json").read_text())
    if [r["id"] for r in got] != want or [m["id"] for m in meta["items"]] != want: raise ValueError("the reader's answers don't match the split, one to one and in the order of the groups")
    shown = json.loads((folder / "answers.jsonl.timings.json").read_text()).get("options") or {}
    if any(shown.get(k) != v for k, v in settings(home)["same"].items()): raise ValueError("the reader didn't read with the sealed settings of groups.json")
    if meta["dtype"] != "float16" or meta["endian"] != "little" or meta["stages"] != ["pass1", "pass2", "pass3", "final"] or meta["tensor_names"] != PLACES: raise ValueError("unknown form of the states")
    text = Text(tokenizer, prompt)
    wide = meta["n_embd"]; at = 0
    for r, m in zip(got, meta["items"]):                                           # one row for the question's end and one per written token, without gaps
        want = [("last_question_token", -1, r["n_question"] - 1, r["prompt_ids"][-1])] + [("answer_token", j, r["n_question"] + j, t) for j, t in enumerate(r["answer_ids"])]
        have = [(p["kind"], p["answer_step"], p["pos"], p["token_id"]) for p in m["positions"]]
        if m["row_offset"] != at or m["n_rows"] != len(want) or have != want or any(p["row"] != at + j or p["valid"] is not True for j, p in enumerate(m["positions"])):
            raise ValueError(f"{r['id']}: the states don't belong to the written tokens")
        at += len(want)
    if at != meta["total_rows"] or (folder / "states.bin").stat().st_size != at * 4 * wide * 2: raise ValueError("the states file has the wrong size")
    h = np.memmap(folder / "states.bin", np.float16, "r", shape=(meta["total_rows"], 4, wide)); H = np.zeros((len(got), 8, wide), np.float16); rows = []
    for i, (r, m) in enumerate(zip(got, meta["items"])):
        value, samples = text.check(r, q[r["id"]]); g = r["generated"]
        rows.append(dict(id=r["id"], group=split[r["id"]]["group"], question=q[r["id"]], value=None if value is None else str(value), logp=[t["logp"] for t in g],
                         margin=[t["margin"] for t in g], entropy=[t["entropy"] for t in g], yes_no=r["yes_no"]["log_odds"],
                         samples=[None if v is None else str(v) for v in samples]))
        if value is None: continue
        step = max(j for j, t in enumerate(r["answer_ids"]) if t in text.digits); H[i] = np.concatenate([h[m["row_offset"]], h[m["row_offset"] + 1 + step]])
    return rows, H


def evidence(rows, H):
    d = S.table(rows); d["H"] = H
    return d, np.array([r["group"] for r in rows]), np.array([r["value"] is not None for r in rows]).astype(int), np.array([S.order(r["id"]) for r in rows])


def marks(home, side, rows, some=False):
    k = keys(home, side, [r["id"] for r in rows], some); return np.array([float(r["value"] is None or Decimal(r["value"]) != k[r["id"]]) for r in rows])


def replayed(a, part, n, count):
    """Late questions must be read as exactly as early ones: late.py has compared these very files with a second reading, and they passed."""
    note = json.loads((a.runs / part / "late.json").read_text())
    if note["result"] != "pass" or note["reasons"]: raise ValueError(f"the second reading of {part} differs")
    size = settings(a.home)["group"]
    if note["batch"] != size or note["questions"] != 3 * size + n % size or note["samples"] != count * note["questions"]: raise ValueError(f"the second reading of {part} isn't complete, or it was made in other groups")
    if set(note["files"]) != {"answers.jsonl", "states.bin", "states.bin.meta.json"} or any(sha(a.runs / part / x) != h for x, h in note["files"].items()): raise ValueError(f"the second reading belongs to other answers than {part}")


def approved(a):
    """The 400 are read with the sealed prompt, or with the one correction."""
    note = a.runs / "correction.json"; want = json.loads(note.read_text() if note.exists() else (a.home / "seal.json").read_text())["prompt"]
    if eight(a.prompt) != want: raise ValueError("this isn't the approved prompt")


def price(t, n, every):
    """Minutes for all questions in the two starts that remain, with and without the samples. total_ms is the time on the wall, so nothing is counted twice."""
    once = t["model_load_ms"] + (t["opening_ms"] if t["counts"]["opening_calls"] == 1 else 0); each = (t["total_ms"] - once) / n
    return [(2 * once + (each - cut) * every) / 60000 for cut in (0, t["samples_ms"] / n)]


def regrouped(a, folder):
    """The 400 read again with random neighbours passed every limit, for exactly these answers, before anything is decided."""
    note = json.loads((a.runs / "groups-check.json").read_text())
    if note["result"] != "pass" or note["reasons"]: raise ValueError("the second grouping differs: no start")
    if note["groups"] != sha(a.home / GROUPS) or set(note["S"]) != set(late.FILES) or any(sha(folder / x) != h for x, h in note["S"].items()): raise ValueError("the second grouping was compared with other answers or other settings")


def room(a):
    """The rules of the plan for the start, applied to the 400. The rival's catches come from four fits that never saw the answer in question."""
    approved(a); folder = a.runs / "preparation"; rows, H = answers(a.home, ("preparation",), folder, a.tokenizer, a.prompt); n = len(rows); replayed(a, "preparation", n, 8); regrouped(a, folder)
    whole, short = price(json.loads((folder / "answers.jsonl.timings.json").read_text()), n, len(lines(a.home / "split.jsonl"))); stay = whole <= 60
    if not stay: rows = [{**r, "samples": []} for r in rows]                       # the rival is measured with what it will have in the run
    d, group, valid, tie = evidence(rows, H[:, :0]); y = marks(a.home, "fit", rows, some=True)          # the states stay out: nobody looks at them here
    outer = np.array([int(S.order(f"room:{g}")[:8], 16) % 4 for g in group]); p = np.ones(n)
    for f in range(4):
        tr, te = outer != f, outer == f; p[te] = S.Fit({k: v[tr] for k, v in d.items()}, y[tr], group[tr], valid[tr]).predict({k: v[te] for k, v in d.items()}, group[te], valid[te])["O+T"]
    k = int(S.SHARE * n); hit = int(y[S.top(p, valid, tie, k)].sum())
    no = [w for w, bad in ((DEAR, short > 60), ("fewer than 15% wrong", y.mean() < .15), ("more than 60% wrong", y.mean() > .6), (INVALID, (valid == 0).mean() > .05), ("the rival already fills 95% of its reviews", hit >= .95 * k)) if bad]
    text = Path(a.prompt).read_bytes() if stay else json.dumps({**json.loads(Path(a.prompt).read_text()), "sample_count": 0}, indent=1).encode()
    note = dict(answers=n, wrong=int(y.sum()), invalid=int((valid == 0).sum()), rival_found=hit, reviewed=k, minutes_with_samples=round(whole, 2), minutes_without_samples=round(short, 2), samples=8 if stay else 0, start=not no, reasons=no,
                read={x: sha(folder / x) for x in ("answers.jsonl", "answers.jsonl.timings.json")}, prompt_of_the_400=sha(a.prompt), prompt_of_the_run=hashlib.sha256(text).hexdigest())
    fresh(a.runs / "room.json", json.dumps(note, indent=1).encode()); print(json.dumps(note, indent=1))
    if not no: fresh(a.runs / "prompt.json", text)


INVALID, DEAR = "more than 5% invalid", "too expensive even without samples"


def correct(a):
    note = json.loads((a.runs / "room.json").read_text())
    if INVALID not in note["reasons"] or DEAR in note["reasons"]: raise ValueError("only invalid answers allow a correction")
    if sha(a.prompt) == note["prompt_of_the_400"]: raise ValueError("the prompt is the old one")
    fresh(a.runs / "correction.json", json.dumps(dict(prompt=eight(a.prompt), before=note["prompt_of_the_400"], invalid=note["invalid"], answers=note["answers"], first_decision=sha(a.runs / "room.json")), indent=1).encode())
    os.rename(a.runs / "room.json", a.runs / "room-first.json"); os.rename(a.runs / "preparation", a.runs / "preparation-first"); print("one correction taken; read the 400 again")


def fixed(a):
    """Everything the result depends on, apart from the judging keys: they are checked when they are opened."""
    return dict(room=allowed(a), seal=sealed(a.home, "questions.jsonl", "split.jsonl", KEYS["fit"]), run=sha(__file__), score=sha(S.__file__), tokenizer=sha(a.tokenizer), prompt=sha(a.prompt),
                settings=[S.SHARE, S.MARGIN, S.SEED, S.CAP], numpy=np.__version__, python=sys.version.split()[0], fit_answers=sha(a.runs / "fit/answers.jsonl"),
                fit_states=sha(a.runs / "fit/states.bin"), fit_places=sha(a.runs / "fit/states.bin.meta.json"))


def allowed(a):
    """The decision after the 400 binds the run: whether it starts, what it was based on, and the exact prompt, which also says whether the samples stay."""
    note = json.loads((a.runs / "room.json").read_text()); a.prompt = a.runs / "prompt.json"
    if not note["start"]: raise ValueError("no start after the 400: " + ", ".join(note["reasons"]))
    if any(sha(a.runs / "preparation" / x) != h for x, h in note["read"].items()): raise ValueError("the 400 have changed since the decision")
    if sha(a.prompt) != note["prompt_of_the_run"]: raise ValueError("the prompt has changed since the decision")
    return sha(a.runs / "room.json")


def fit(a):
    allowed(a)
    rows, H = answers(a.home, ("preparation", "fit"), a.runs / "fit", a.tokenizer, a.prompt); replayed(a, "fit", len(rows), json.loads(a.prompt.read_text())["sample_count"]); d, group, valid, _ = evidence(rows, H); y = marks(a.home, "fit", rows)
    f = S.Fit(d, y, group, valid); h = fresh(a.runs / "frozen.pkl", pickle.dumps(f)); joined = f.choice["O+T+H"] != f.choice["O+T"]
    note = dict(frozen=h, fixed=fixed(a), answers=len(rows), valid=int(valid.sum()), wrong=float(y.mean()), choice=f.choice, states_joined=joined)
    fresh(a.runs / "frozen.json", json.dumps(note, indent=1).encode()); print(json.dumps(note, indent=1))
    if not joined: print("EARLY STOP: the inner folds don't take the states in. Both fits are the same, and the judging part stays closed.")


def loaded(a):
    note = json.loads((a.runs / "frozen.json").read_text())
    if sha(a.runs / "frozen.pkl") != note["frozen"]: raise ValueError("the frozen fit has changed")
    if (now := fixed(a)) != note["fixed"]: raise ValueError("changed since the freeze: " + ", ".join(k for k in now if now[k] != note["fixed"][k]))
    if not note["states_joined"]: raise ValueError("early stop: the judging part stays closed")
    return pickle.loads((a.runs / "frozen.pkl").read_bytes()), note


def put(a):
    if "judge" in a.parts: loaded(a)
    elif "fit" in a.parts: allowed(a)
    else: approved(a)
    print(fresh(a.out, "".join(json.dumps(r) + "\n" for r in reader_input(a.home, a.parts, a.prompt, a.tokenizer)).encode()))


def predict(a):
    f, note = loaded(a); rows, H = answers(a.home, ("judge",), a.runs / "judge", a.tokenizer, a.prompt); d, group, valid, tie = evidence(rows, H); p = f.predict(d, group, valid)
    out = dict(ids=[r["id"] for r in rows], group=group.tolist(), valid=valid.tolist(), tie=tie.tolist(), value=[r["value"] for r in rows], p={k: v.tolist() for k, v in p.items()})
    h = fresh(a.runs / "scores.json", json.dumps(out).encode())
    seen = {n: sha(a.runs / "judge" / n) for n in ("answers.jsonl", "states.bin", "states.bin.meta.json")}
    fresh(a.runs / "scores-note.json", json.dumps(dict(scores=h, frozen=note["frozen"], judge=seen), indent=1).encode()); print("scores saved, sha256", h)


def verdict(a):
    _, note = loaded(a); raw = a.runs / "scores.json"; own = json.loads((a.runs / "scores-note.json").read_text())
    if sha(raw) != own["scores"] or own["frozen"] != note["frozen"] or any(sha(a.runs / "judge" / n) != h for n, h in own["judge"].items()): raise ValueError("the scores or the judging answers have changed")
    s = json.loads(raw.read_text()); p = {k: np.array(v) for k, v in s["p"].items()}; valid, tie = np.array(s["valid"]), np.array(s["tie"])
    replayed(a, "judge", len(s["ids"]), json.loads(a.prompt.read_text())["sample_count"])          # first of all: after a failed second reading nobody even reads the key file
    sealed(a.home, KEYS["judge"]); fresh(a.runs / "opened", b"marks opened once\n")               # a changed key file stops here, before the one opening is used up
    y = marks(a.home, "judge", [dict(id=i, value=v) for i, v in zip(s["ids"], s["value"])]); word, table = S.verdict(p, y, valid, tie, s["group"]); k = int(S.SHARE * len(y))
    def tell(use):
        n = int(S.SHARE * use.sum()); out = {}
        for arm in S.ARMS:
            best = S.top(p[arm][use], valid[use], tie[use], n); hit = int(y[use][best].sum()); out[arm] = dict(reviewed=n, wrong_found=hit, right_reviewed=n - hit, wrong_missed=int(y[use].sum()) - hit)
        return out
    every = np.ones(len(y), bool); old = np.array([i.startswith("test-") for i in s["ids"]])
    result = dict(verdict=word, margin=S.MARGIN, against=table, answers=len(y), invalid=int((valid == 0).sum()), wrong=int(y.sum()), all=tell(every), valid_only=tell(valid == 1), official_test_only=tell(old),
                  frozen=note["frozen"], scores=sha(raw)); fresh(a.runs / "result.json", json.dumps(result, indent=1).encode()); print(json.dumps(result, indent=1))


if __name__ == "__main__":
    c = argparse.ArgumentParser(); c.add_argument("what", choices=("seal", "group", "input", "room", "correct", "fit", "predict", "verdict")); c.add_argument("parts", nargs="*"); c.add_argument("--out")
    c.add_argument("--home", type=Path, required=True); c.add_argument("--runs", type=Path, required=True); c.add_argument("--tokenizer", type=Path); c.add_argument("--prompt", type=Path); a = c.parse_args()
    dict(seal=seal, group=group, input=put, room=room, correct=correct, fit=fit, predict=predict, verdict=verdict)[a.what](a)
