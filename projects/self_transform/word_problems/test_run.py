"""A made-up set of questions, a made-up reader, and the whole way from its output to the verdict."""
import json, pathlib, subprocess, sys, tempfile
import numpy as np
from tokenizers import AddedToken, Tokenizer, decoders, models, pre_tokenizers
import run
here = pathlib.Path(__file__).parent; W, N, J, G = 48, 900, 700, 16
GROUPS = dict(group=G, ubatch=256, same=dict(group=G, ubatch=256, mode="answer", reader_sha256="b" * 64, environment=dict(GGML_VK_SERIALIZE_SUBMISSIONS="1")), practice={})
def world(signal, seed=3, count=8, bad_share=97, helps=False):
    rng = np.random.default_rng(seed); top = pathlib.Path(tempfile.mkdtemp()); home, runs = top / "home", top / "runs"; (home / "src").mkdir(parents=True); (runs / "fit").mkdir(parents=True); (runs / "judge").mkdir(); (runs / "preparation").mkdir()
    letters = sorted(pre_tokenizers.ByteLevel.alphabet()); tok = Tokenizer(models.BPE(vocab={c: i for i, c in enumerate(letters)}, merges=[])); tok.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    tok.decoder = decoders.ByteLevel(); tok.add_special_tokens([AddedToken(x, special=True) for x in ("<|end|>", "<|stop|>", "<|hidden9|>")]); tok.save(str(top / "tokenizer.json")); END = tok.token_to_id("<|end|>")
    prompt = dict(opening_text="Write only the number.<|end|>", question_suffix_text="<|end|>", yes_no_ask_text_after_end_message="Y", stop_tokens=["<|end|>", "<|stop|>"], sample_count=8); (top / "p.json").write_text(json.dumps(prompt))
    ids = lambda x: tok.encode(x, add_special_tokens=False).ids; front = ids(prompt["opening_text"])
    q, split = [], []
    for i in range(N + J):
        x, y = (int(v) for v in rng.integers(2, 400, 2)); q.append((f"Ann has {x} apples and gets {y} more. How many does she have in case {i}?", int(rng.integers(2, 900))))        # the question must not reveal the answer
        split.append(dict(id=f"train-{i}" if i < N + 300 else f"test-{i - N - 300}", group=f"g{i}", part="preparation" if i < 200 else "fit" if i < N else "judge"))
    for part, (a, b) in dict(train=(0, N + 300), test=(N + 300, N + J)).items(): (home / f"src/{part}.jsonl").write_text("".join(json.dumps(dict(question=t, answer=f"steps\n#### {k:,}")) + "\n" for t, k in q[a:b]))
    (home / "split.jsonl").write_text("".join(json.dumps(r) + "\n" for r in split)); (home / "groups.json").write_text(json.dumps(GROUPS)); hidden = rng.normal(size=N + J); way = np.r_[np.ones(8), np.zeros(W - 8)] / 8 ** .5
    length = {split[i]["id"]: len(ids(q[i][0] + prompt["question_suffix_text"])) for i in range(N + J)}; where = {r["id"]: i for i, r in enumerate(split)}
    for part, span in dict(fit=range(N), judge=range(N, N + J), preparation=range(200)).items():
        out, items, states = [], [], []; span = [where[x] for x in run.grouped([split[i]["id"] for i in span], length, G)]            # the reader answers in the order of the groups
        for i in span:
            hard = rng.normal(); wrong = hard + (1.5 * hidden[i] if signal else 0) + rng.logistic() > 0; v = q[i][1] + int(wrong) * int(rng.integers(1, 30)); bad = i % (bad_share if part == "preparation" else 97) == 5; many = 8 if part == "preparation" else count
            text = f"{v} pcs" if bad else f"{v}." if i % 9 == 0 else str(v); own = ids(text) + [END]; end = len(str(v)) - 1; first = front + ids(q[i][0] + prompt["question_suffix_text"])
            step = [dict(pos=j, token=t, logp=-float(np.exp(hard - 1 - j)), margin=float(rng.exponential()), entropy=float(rng.exponential())) for j, t in enumerate(own)]
            tries = [str(v if (not wrong if helps else rng.random() < .5) else v + 1) for _ in range(many)]
            rec = dict(id=split[i]["id"], n_question=len(first), prompt_ids=first, stop_reason="stop_token", answer_ids=own, answer_text=text, generated=step, yes_no=dict(log_odds=float(rng.normal())), faults={},
                       samples=[dict(sample_idx=k, seed=run.seed(split[i]["id"], k), token_ids=ids(x) + [END], text=x, stop_reason="eos") for k, x in enumerate(tries)])
            out.append(rec); at = len(states); pos = [dict(row=at, kind="last_question_token", answer_step=-1, pos=len(first) - 1, token_id=first[-1], valid=True)] + [dict(row=at + 1 + j, kind="answer_token", answer_step=j, pos=len(first) + j, token_id=t, valid=True) for j, t in enumerate(own)]
            for j in range(len(pos)): h = rng.normal(size=(4, W)); h[2] += (3 * hidden[i] * way if j == end + 1 else 40 * way * rng.normal() if j else 0); states.append(h)
            items.append(dict(id=split[i]["id"], row_offset=at, n_rows=len(pos), positions=pos))
        d = runs / part; (d / "answers.jsonl").write_text("".join(json.dumps(r) + "\n" for r in out)); np.array(states, np.float16).tofile(d / "states.bin")
        (d / "answers.jsonl.timings.json").write_text(json.dumps(dict(model_load_ms=30000, opening_ms=1000, counts=dict(opening_calls=1), questions_ms=20 * len(span), writing_ms=30 * len(span), yes_no_ms=50 * len(span), storing_states_ms=25 * len(span),
                                                                      samples_ms=(200 if count else 2200) * len(span), total_ms=31000 + (100 + (200 if count else 2200)) * len(span), options=GROUPS["same"])))
        (d / "states.bin.meta.json").write_text(json.dumps(dict(dtype="float16", endian="little", tensor_names=run.PLACES, stages=["pass1", "pass2", "pass3", "final"], n_embd=W, total_rows=len(states), items=items))); m = 3 * G + len(span) % G; second(d, questions=m, samples=m * (8 if part == "preparation" else count))
    w = home, runs, top / "tokenizer.json", top / "p.json"; go("seal", w); go("seal", w, False); assert "isn't sealed" in go("room", w, False); go("group", w); go("group", w, False)
    (runs / "groups-check.json").write_text(json.dumps(dict(result="pass", reasons=[], groups=run.sha(home / "groups.json"), S={n: run.sha(runs / "preparation" / n) for n in ("answers.jsonl", "states.bin", "states.bin.meta.json")}))); return w
def second(d, **other): (d / "late.json").write_text(json.dumps({**dict(result="pass", reasons=[], batch=G, questions=3 * G, samples=24 * G, files={n: run.sha(d / n) for n in ("answers.jsonl", "states.bin", "states.bin.meta.json")}), **other}))
def go(what, w, ok=True, *more):
    r = subprocess.run([sys.executable, "-B", here / "run.py", what, *more, "--home", w[0], "--runs", w[1], "--tokenizer", w[2], "--prompt", w[3]], capture_output=True, text=True); assert (r.returncode == 0) == ok, r.stdout + r.stderr; return r.stdout + r.stderr

def change(path, f, w, what, words, then=True, *more):
    """Changes one file, expects a refusal with these words, and puts the file back."""
    keep = path.read_bytes(); mode = path.stat().st_mode; path.chmod(0o600); path.write_bytes(f(keep)); out = go(what, w, False, *more); assert words in out, out[-300:]; path.write_bytes(keep); path.chmod(mode)
def js(f): return lambda raw: json.dumps(f(json.loads(raw))).encode()

w = world(True); home, runs = w[:2]; go("predict", w, False); go("verdict", w, False); go("input", w, False, "judge", "--out", runs / "x"); print("nothing of the judging part before the frozen fit: ok")
assert "room.json" in go("fit", w, False) and "room.json" in go("input", w, False, "fit", "--out", runs / "z"); go("input", w, True, "preparation", "--out", runs / "four"); note = json.loads(go("room", w))
assert note["answers"] == 200 and note["reviewed"] == 50 and note["samples"] == 8 and note["minutes_without_samples"] == 3.7 and note["minutes_with_samples"] == 9.03 and note["start"] and note["prompt_of_the_run"] == note["prompt_of_the_400"], note
def decide(path, f, words=None):
    """The decision with one changed file; everything is put back."""
    keep = {x: x.read_bytes() for x in (path, runs / "room.json", runs / "prompt.json")}; path.write_bytes(f(keep[path])); (runs / "room.json").unlink(); (runs / "prompt.json").unlink()
    out = go("room", w, words is None); got = json.loads(out) if words is None else words in out; late = go("fit", w, False) if words is None and not got["start"] else ""; [x.write_bytes(b) for x, b in keep.items()]; assert got, out[-300:]; return got, late
clock = runs / "preparation/answers.jsonl.timings.json"; n2, late = decide(clock, js(lambda x: {**x, "total_ms": 9e6})); assert run.DEAR in n2["reasons"] and "no start" in late
n2, _ = decide(clock, js(lambda x: {**x, "total_ms": 31000 + 200 * 2200, "samples_ms": 200 * 2100, "storing_states_ms": 200 * 100})); assert n2["samples"] == 8 and 59 < n2["minutes_with_samples"] <= 60, n2                     # the reviewer's case: overlapping times would have made it dearer than an hour
for f, words in ((lambda b: b.replace(b"Write only", b"Write just"), "approved prompt"), (js(lambda x: {**x, "sample_count": 1}), "eight samples")): decide(w[3], f, words)
for path, f, words in ((runs / "prompt.json", lambda b: b.replace(b"Write only", b"Write just"), "prompt has changed"), (runs / "prompt.json", js(lambda x: {**x, "sample_count": 1}), "prompt has changed"), (clock, lambda b: b + b" ", "400 have changed"),
                       (runs / "preparation/answers.jsonl", lambda b: b + b" ", "400 have changed"), (runs / "room.json", lambda b: b.replace(b'"start": true', b'"start": false'), "no start")): change(path, f, w, "fit", words); change(path, f, w, "input", words, True, "fit", "--out", runs / "z")
assert "only invalid answers" in go("correct", w, False); print("the decision after the preparation, and what it binds: ok", note["rival_found"], "of", note["reviewed"])
for f, words in ((js(lambda x: {**x, "batch": 4, "questions": 12, "samples": 96}), "other groups"), (js(lambda x: {**x, "questions": 8}), "complete"), (js(lambda x: {**x, "samples": 95}), "complete"), (js(lambda x: {**x, "result": "fail"}), "reading of preparation differs"), (js(lambda x: {**x, "files": {**x["files"], "states.bin": "0"}}), "other answers than preparation"), (js(lambda x: {**x, "files": {}}), "other answers than preparation")): decide(runs / "preparation/late.json", f, words)
for f, words in ((js(lambda x: {**x, "result": "fail"}), "reading of fit differs"), (js(lambda x: {**x, "files": {**x["files"], "answers.jsonl": "0"}}), "other answers than fit")): change(runs / "fit/late.json", f, w, "fit", words)
keep = (runs / "fit/late.json").read_bytes(); (runs / "fit/late.json").unlink(); assert "late.json" in go("fit", w, False); (runs / "fit/late.json").write_bytes(keep); print("without a passed second reading there is no decision and no fit: ok")
# the amendment of 2027-01-01: groups
check = runs / "groups-check.json"
for f, words in ((js(lambda x: {**x, "result": "fail"}), "second grouping differs"), (js(lambda x: {**x, "reasons": ["3 answers"]}), "second grouping differs"), (js(lambda x: {**x, "S": {**x["S"], "states.bin": "0"}}), "other answers"), (js(lambda x: {**x, "S": {}}), "other answers"), (js(lambda x: {**x, "groups": "0"}), "other settings")): decide(check, f, words)
keep = check.read_bytes(); check.unlink(); assert "groups-check.json" in go("room", w, False).replace(str(runs) + "/", ""); check.write_bytes(keep)
for f, words in ((js(lambda x: {**x, "group": 24}), "changed since the seal"), (lambda b: b + b" ", "changed since the seal")): change(home / "groups.json", f, w, "fit", words); change(home / "groups.json", f, w, "input", words, True, "preparation", "--out", runs / "z")
for f, words in ((js(lambda x: {**x, "options": {**x["options"], "group": 24}}), "sealed settings"), (js(lambda x: {**x, "options": {**x["options"], "reader_sha256": "c" * 64}}), "sealed settings"), (js(lambda x: {k: v for k, v in x.items() if k != "options"}), "sealed settings")): change(runs / "fit/answers.jsonl.timings.json", f, w, "fit", words)
def file_order(b): x = b.splitlines(True); return b"".join(sorted(x, key=lambda z: json.loads(z)["id"]))
change(runs / "fit/answers.jsonl", file_order, w, "fit", "order of the groups")
t = [json.loads(x) for x in open(runs / "four")]; n4 = [len(run.Text(w[2], w[3]).ids(r["question_text"])) for r in t]; ids4 = [r["id"] for r in t]
assert len(t) == 200 and ids4[-8:] == sorted(sorted(ids4, key=lambda i: run.S.order(f"short:{i}"))[:8], key=lambda i: (n4[ids4.index(i)], run.S.order(i)))                  # the short group: the 8 IDs that hash lowest, read last
assert all(n4[k] <= n4[k + 1] for g in range(12) for k in range(g * G, g * G + G - 1)) and n4[:192:G] != sorted(n4[:192:G])                                                  # sorted within each group, not across groups
assert sorted(set(n4[-8:])) != sorted(n4)[-8:] or len(set(n4)) < 9; print("the groups: sealed once, in the order of the rule, read with the sealed settings, and a second grouping that passed: ok")
def other_row(m): m["items"][3]["positions"][1]["row"] += 1; return m                       # the reviewer's reversal: the number's row points to the stop token
def gap(m): m["items"][3]["positions"].pop(); return m
def stage(m): m["stages"].reverse(); return m
def names(m): m["tensor_names"][0] = "l_out-16"; return m
def record(f):
    def g(raw): x = [json.loads(z) for z in raw.splitlines()]; f(x[4]); return "".join(json.dumps(z) + "\n" for z in x).encode()
    return g
# the reviewer's changes to a single record: each one alone must stop the program
for f, words in ((lambda r: r.update(answer_text="1"), "text, tokens and end"), (lambda r: r["prompt_ids"].__setitem__(5, 1), "another text"), (lambda r: r.update(prompt_ids=r["prompt_ids"][:-1], n_question=r["n_question"] - 1), "written tokens"),
                 (lambda r: r.update(samples=[r["samples"][0]] * 8), "samples are missing"), (lambda r: r["samples"][2].update(seed=1), "other seeds"), (lambda r: r["samples"][2].update(text="7777"), "text, tokens and end"), (lambda r: r.update(faults=dict(wrong_cap=0)), "fault"),
                 (lambda r: r.update(stop_reason="max_tokens"), "text, tokens and end"), (lambda r: r["generated"][0].update(token=0), "values and tokens"), (lambda r: r["samples"].pop(), "samples are missing")):
    change(runs / "fit/answers.jsonl", record(f), w, "fit", words)
def front(m): m["items"][3]["positions"][0]["token_id"] += 1; return m
print("ten changed records are refused: ok")
for f, words in ((names, "unknown form"), (front, "written tokens"), (other_row, "written tokens"), (gap, "written tokens"), (stage, "unknown form")): change(runs / "fit/states.bin.meta.json", js(f), w, "fit", words)
change(runs / "fit/states.bin", lambda b: b[:-2], w, "fit", "wrong size"); change(home / "questions.jsonl", lambda b: b.replace(b"apples", b"pears", 1), w, "fit", "changed since the seal")
def moved(b): return b.replace(b'"part": "fit"', b'"part": "judge"', 5)
change(home / "split.jsonl", moved, w, "fit", "changed since the seal"); print("states of other tokens, short files and a changed split are refused: ok")
note = json.loads(go("fit", w)); assert note["states_joined"] and "h6" in note["choice"]["O+T+H"][0], note; go("fit", w, False)          # h6: end of pass 3 at the number
print("the states are taken at the number, not at the full stop or the end: ok"); go("input", w, True, "judge", "--out", runs / "in.jsonl"); go("verdict", w, False)
t = [json.loads(x) for x in open(runs / "in.jsonl")]; assert len(t) == J and "####" not in json.dumps(t) and "steps" not in json.dumps(t) and t[0]["question_text"].endswith("<|end|>"); print("the reader's input holds no key: ok")
change(home / "split.jsonl", moved, w, "predict", "changed since the seal"); change(w[2], lambda b: b + b" ", w, "predict", "tokenizer"); change(runs / "prompt.json", lambda b: b + b" ", w, "predict", "prompt"); change(runs / "frozen.pkl", lambda b: b + b" ", w, "predict", "frozen fit has changed")
def swap(b): x = b.splitlines(True); x[0], x[1] = x[1], x[0]; return b"".join(x)
change(runs / "judge/answers.jsonl", swap, w, "predict", "one to one"); go("predict", w); go("predict", w, False)
change(runs / "scores.json", lambda b: b.replace(b"0.", b"0.0", 1), w, "verdict", "have changed"); change(runs / "judge/answers.jsonl", lambda b: b + b" ", w, "verdict", "have changed")
change(home / "keys-judge.jsonl", lambda b: b.replace(b'"key": "', b'"key": "1', 200), w, "verdict", "keys-judge.jsonl has changed"); change(home / "keys-fit.jsonl", lambda b: b + b" ", w, "verdict", "keys-fit.jsonl has changed"); change(runs / "judge/late.json", js(lambda x: {**x, "result": "fail"}), w, "verdict", "reading of judge differs"); (home / "keys-judge.jsonl").rename(home / "away"); change(runs / "judge/late.json", js(lambda x: {**x, "result": "fail"}), w, "verdict", "reading of judge differs"); assert "keys-judge" in go("verdict", w, False); (home / "away").rename(home / "keys-judge.jsonl"); assert not (runs / "opened").exists()
print("every changed file stops the verdict before the keys are opened: ok")
r = json.loads(go("verdict", w)); assert r["verdict"] == "pass" and r["invalid"] == sum(i % 97 == 5 for i in range(N, N + J)) and r["answers"] == J and r["official_test_only"]["O"]["reviewed"] == 100, r
assert "opened" in go("verdict", w, False); print("one opening only, pass with a planted signal:", {k: round(v["lead"], 3) for k, v in r["against"].items()})
rows, H = run.answers(home, ("judge",), runs / "judge", w[2], w[3]); y = run.marks(home, "judge", rows); key = {f"train-{i}" if n == "train" else f"test-{i}": int(json.loads(x)["answer"].split("#### ")[1].replace(",", "")) for n in ("train", "test") for i, x in enumerate(open(home / f"src/{n}.jsonl"))}
assert all((v == 1) == (x["value"] is None or int(float(x["value"])) != key[x["id"]]) for v, x in zip(y, rows)); print("marks: ok")
x = run.Text(w[2], w[3]); d = x.ids("42"); e = x.tok.token_to_id("<|end|>"); z = x.tok.token_to_id("<|hidden9|>"); assert x.value("a", d + [e], "42", "eos") == 42 and x.value("a", d + [z, e], "42", "eos") is None and x.value("a", x.ids("1" * 12), "1" * 12, "max_tokens") is None; print("hidden signs and cut answers are invalid: ok")
w = world(True, count=0, helps=True); note = json.loads(go("room", w)); new = json.loads((w[1] / "prompt.json").read_text()); assert note["samples"] == 0 and new == {**json.loads(w[3].read_text()), "sample_count": 0} and note["start"] and note["rival_found"] < 45, note
go("fit", w); go("predict", w); assert json.loads(go("verdict", w))["verdict"] == "pass"; clock = w[1] / "preparation/answers.jsonl.timings.json"; clock.write_bytes(js(lambda x: {**x, "total_ms": 31000 + 300 * 200, "samples_ms": 200 * 200})(clock.read_bytes())); [(w[1] / x).unlink() for x in ("room.json", "prompt.json")]
dear = json.loads(go("room", w)); assert dear["samples"] == 8 and not dear["start"] and dear["rival_found"] >= 48, dear; print("samples that are too expensive count for nothing in the decision: ok,", note["rival_found"], "instead of", dear["rival_found"])
w = world(True, bad_share=10); note = json.loads(go("room", w)); assert note["reasons"] == [run.INVALID] and "old one" in go("correct", w, False); w[3].write_text(w[3].read_text().replace("Write only", "Write just")); assert "approved prompt" in go("input", w, False, "preparation", "--out", w[1] / "z")
go("correct", w); go("input", w, True, "preparation", "--out", w[1] / "z"); assert (w[1] / "preparation-first").is_dir(); (w[1] / "preparation-first").rename(w[1] / "preparation"); (w[1] / "room-first.json").rename(w[1] / "room.json"); w[3].write_text(w[3].read_text() + " "); assert "correction.json" in go("correct", w, False); print("one correction and no second: ok")
w = world(False); go("room", w); out = go("fit", w); print("without a signal:", "early stop" if "EARLY STOP" in out else "states joined by chance, judged as " + (go("predict", w), json.loads(go("verdict", w))["verdict"])[1])
note = json.loads((w[1] / "frozen.json").read_text()); (w[1] / "frozen.json").write_text(json.dumps({**note, "states_joined": False})); assert "stays closed" in go("input", w, False, "judge", "--out", w[1] / "y"); print("after an early stop the judging questions stay closed: ok\nALL OK")
