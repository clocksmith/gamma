"""Made-up readings of the same questions in two groupings, the practice readings, the parity sample, and the limits for each side."""
import copy, json, pathlib, tempfile
import numpy as np, groups, late
G, N, W = 16, 64, 16


def write(folder, rows, H, change=None):
    folder.mkdir(); at, items = 0, []
    for r, h in zip(rows, H):
        n = r["n_question"]; items.append(dict(id=r["id"], row_offset=at, n_rows=len(h), positions=[dict(row=at, kind="last_question_token", answer_step=-1, pos=n - 1, token_id=r["prompt_ids"][-1], valid=True)] + [dict(row=at + 1 + j, kind="answer_token", answer_step=j, pos=n + j, token_id=t, valid=True) for j, t in enumerate(r["answer_ids"])])); at += len(h)
    meta = dict(late.FORM, stages=list(late.FORM["stages"]), total_rows=at, n_embd=W, items=items)
    if change: change(meta)
    (folder / "answers.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows)); np.concatenate(H).astype(np.float16).tofile(folder / "states.bin"); (folder / "states.bin.meta.json").write_text(json.dumps(meta))


def passed(answers, **other): return {"status": "pass", "pass": True, "cand_sha256": groups.sha(answers), "limits": groups.LIMITS, "states": dict(limits=groups.STATES, **{"pass": True}), **other}


def reference(rows, s_rows, r_rows, margin=.005, runner=None, text=None):
    """The reference's rows for the cut: it reads S's text; where S and R first differ, S's token wins and R's is the runner-up, `margin` apart."""
    y, out = {q["id"]: q for q in r_rows}, []
    for q in rows:
        ids = q["answer_ids"]; other = y[q["id"]]["answer_ids"] if q["id"] in y else ids; k = next((j for j in range(min(len(ids), len(other))) if ids[j] != other[j]), None)
        ru = [t + 1 for t in ids]; m = [1.0] * len(ids)
        if k is not None: ru[k] = runner if runner is not None else other[k]; m[k] = margin
        out.append(dict(id=q["id"], saved_tokens=(text or ids) + [70, 71], top1_tokens=ids + [70, 71], runner_up_tokens=ru + [0, 0], raw_margins=m + [1.0, 1.0]))
    return out


def world(change=None, r_order=None, size=G, practice=None, p_note=None, c_note=None, ref=None, tamper=None, ids=None, readings=(1, 2, 3, 4)):
    rng = np.random.default_rng(2); top = pathlib.Path(tempfile.mkdtemp()); rows, H = [], []
    for i in range(N):
        n = int(rng.integers(2, 6)); ids_ = [int(v) for v in rng.integers(0, 99, n)]; o = float(rng.normal()); prompt = [1] + [i] * (1 + i % 7)
        rows.append(dict(id=f"q{i}", cut=1, n_question=len(prompt), prompt_ids=prompt, answer_ids=ids_, answer_text=str(i), stop_reason="eos", faults={}, generated=[dict(pos=j, token=ids_[j], logp=-float(v), margin=float(v), entropy=float(v)) for j, v in enumerate(rng.random(n))],
                         yes_no=dict(yes_token=5, no_token=6, log_odds=o, yes_logp=o - 3, no_logp=-3.0), samples=[dict(sample_idx=k, seed=1000 * i + k, token_ids=[k, i], text=str(k), stop_reason="eos") for k in range(8)])); H.append(rng.uniform(-.4, .4, size=(n + 1, 4, W)))
    write(top / "S", rows, H); write(top / "D", rows, H); at = {r["id"]: k for k, r in enumerate(rows)}; order = r_order or groups.neighbours([r["id"] for r in rows])
    again, K = copy.deepcopy([rows[at[i]] for i in order]), [H[at[i]].astype(np.float16).astype(float) for i in order]
    if change: change(again, K)
    write(top / "R", again, K); (top / "groups.json").write_text(json.dumps(dict(group=size)))
    pr, p = top / "practice", top / "parity"; pr.mkdir(); p.mkdir()                 # practice readings: made-up bytes, the same in every reading of one size
    for n in readings:
        for part in ("group1", "rest"):
            for x in groups.READ: (pr / f"price{n}_g{(16, 24, 24, 16)[n - 1]}_{part}{x}").write_text("".join(json.dumps(dict(id=f"p{k}", part=part)) + "\n" for k in range((16, 24, 24, 16)[n - 1])) if x == ".jsonl" else f"{part}{x}{(16, 24, 24, 16)[n - 1]}")
    first = 1 if size == 16 else 2
    for x in groups.READ: (p / f"again{x}").write_bytes((pr / f"price{first}_g{size}_group1{x}").read_bytes())
    for x in groups.READ[:1]: (p / "practice_ref.jsonl").write_text("".join(json.dumps(dict(id=json.loads(y)["id"] if y.startswith("{") else f"p{k}")) + "\n" for k, y in enumerate((pr / f"price{first}_g{size}_group1{x}").read_text().splitlines())))
    (p / "practice.json").write_text(json.dumps((p_note or (lambda a: passed(a, ref_sha256=groups.sha(p / "practice_ref.jsonl"))))(p / "again.jsonl")))
    try: want = ids or groups.cut_ids(rows, again, size)
    except ValueError: want = groups.sample(rows, size)
    (p / "cut_ids.json").write_text(json.dumps(want)); write(p / "cut", [rows[at[i]] for i in want], [H[at[i]] for i in want])
    (p / "cut_ref.jsonl").write_text("".join(json.dumps(q) + "\n" for q in (ref or reference)([rows[at[i]] for i in want], rows, again)))
    (p / "cut.json").write_text(json.dumps((c_note or (lambda a, r: passed(a, ref_sha256=groups.sha(r))))(p / "cut" / "answers.jsonl", p / "cut_ref.jsonl")))
    if tamper: tamper(top)
    try: return groups.check(top / "groups.json", top / "S", top / "R", top / "D", pr, p)
    except ValueError as e: return dict(result="refused", reasons=[str(e)])


good = world(); assert good["result"] == "pass" and good["answers_differ"] == [] and good["samples"] == 8 * N and good["samples_differ"] == 0 and good["states_side"]["largest"] == 0 and good["neighbours_kept"]["largest"] < 8, good
assert good["parity"]["sample"] == good["parity"]["questions"] and 16 <= good["parity"]["sample"] <= 18 and good["practice"]["reading"] == 1, good["parity"]
s = [f"q{i}" for i in range(400)]; k = groups.kept(s, groups.neighbours(s), 16); assert 0.3 < np.mean(list(k.values())) < 0.9 and max(k.values()) < 8; assert groups.kept(s, s, 16)["q0"] == 15
print("one grouping against another, nothing changed: pass; a question keeps", good["neighbours_kept"], "of its neighbours")

# The sample is fixed by IDs and lengths alone.
rows = [dict(id=f"q{i}", prompt_ids=[0] * (30 + i % 71)) for i in range(400)]; h = lambda i: groups.S.order(f"parity:{i}")
for size in (16, 24):
    x = groups.sample(rows, size); low = sorted(s, key=h)[:16]; by = lambda i: (30 + int(i[1:]) % 71, groups.S.order(i))
    assert x[:16] == low and min(s, key=by) in x and max(s, key=by) in x and len(set(x)) == len(x), size
    short = set(sorted(s, key=lambda i: groups.S.order(f"short:{i}"))[:400 % size]); extra = [i for i in x[16:] if i not in (min(s, key=by), max(s, key=by))]
    assert (size == 16 and not extra) or (size == 24 and len(extra) == 2 and set(extra) <= short and not set(extra) & set(low)), (size, extra)
    assert groups.sample(list(reversed(rows)), size) == x, "the order of the reading doesn't choose the sample"
print("the sample: 16 by hash, the shortest and the longest, and at 24 two of the short group; the same whatever the order of the reading: ok")


def answers(m):
    def f(r, h):
        for x in r[:m]: x["answer_ids"] = x["answer_ids"][:-1] + [98]; x["generated"][-1]["token"] = 98
    return f
def samples(m):
    def f(r, h):
        for x in [s for x in r for s in x["samples"]][:m]: x["token_ids"] = [77]
    return f
def values(r, h):
    for i, g in enumerate(g for x in r for g in x["generated"]): g["logp"] += .002 * (i % 2 == 0)
def states(r, h):
    for x in h: x[:, 1, 3] += .002
def odds(r, h): r[5]["yes_no"]["log_odds"] += .03
four = world(answers(4)); assert four["result"] == "pass" and len(four["answers_differ"]) == 4 and all(v["ok"] for v in four["near_ties"].values()) and four["parity"]["questions"] >= four["parity"]["sample"] + 1, four
assert set(four["answers_differ"]) <= set(json.loads(json.dumps(four["near_ties"]))), "each difference is read by the reference"
def new_question(r, h): answers(1)(r, h); r[0]["yes_no"].update(log_odds=r[0]["yes_no"]["log_odds"] + 2, yes_logp=r[0]["yes_no"]["yes_logp"] - 1)
assert world(new_question)["result"] == "pass", "a changed answer gets another yes/no question, so its odds may differ (the reviewer's probe)"
assert world(samples(10))["result"] == "pass" and world(samples(11))["result"] == "fail", "2% of 512 sample answers is 10.24"
for name, f in dict(five_answers=answers(5), values_on_the_rival_side=values, states_side=states, yes_no_odds=odds, one_state=lambda r, h: h[3].__setitem__((1, 2, 3), h[3][1, 2, 3] + .06)).items(): assert (x := world(f))["result"] == "fail", (name, x)
assert "states beyond the limits" in world(states)["reasons"] and not any("logp" in x for x in world(states)["reasons"]), "each side is judged on its own"
ties = dict(margin_at_the_limit=dict(ref=lambda c, s, r: reference(c, s, r, margin=.01)), other_runner_up=dict(ref=lambda c, s, r: reference(c, s, r, runner=97)),
            reference_read_another_text=dict(ref=lambda c, s, r: [dict(q, saved_tokens=[99] + q["saved_tokens"][1:]) for q in reference(c, s, r)]))
for name, kw in ties.items(): assert (x := world(answers(2), **kw))["result"] == "fail" and any("near-tie" in y for y in x["reasons"]), (name, x)
print("differences between S and R: each must begin at a near-tie of the reference reading S's text; at .01, with another runner-up or another text: fail")

flip = lambda path: (lambda top: (top / path).write_bytes(bytes([(top / path).read_bytes()[0] ^ 1]) + (top / path).read_bytes()[1:]))
refuse = dict(same_groups=dict(r_order=[f"q{i}" for i in range(N)]), seeds=dict(change=lambda r, h: r[0]["samples"][0].update(seed=1)), sample_missing=dict(change=lambda r, h: r[0]["samples"].pop()),
              question_missing=dict(change=lambda r, h: (r.pop(), h.pop())),
              practice_open=dict(p_note=lambda a: dict(status="open", cand_sha256=groups.sha(a))), practice_of_other_answers=dict(p_note=lambda a: passed(a, cand_sha256="0" * 64)),
              practice_other_reference=dict(p_note=lambda a: passed(a, ref_sha256="0" * 64)), practice_reference_of_other_questions=dict(tamper=lambda top: (lambda f: (f.write_text(f.read_text().replace('"p0"', '"p99"')), (top / "parity" / "practice.json").write_text(json.dumps(passed(top / "parity" / "again.jsonl", ref_sha256=groups.sha(f))))))(top / "parity" / "practice_ref.jsonl")),
              practice_looser_tie=dict(p_note=lambda a: passed(a, limits={**groups.LIMITS, "tie_raw_margin": .05})), practice_states_unchecked=dict(p_note=lambda a: passed(a, states=dict(limits=groups.STATES, checked=False))),
              cut_open=dict(c_note=lambda a, r: dict(status="open", cand_sha256=groups.sha(a), ref_sha256=groups.sha(r))), cut_no_limits=dict(c_note=lambda a, r: {k: v for k, v in passed(a, ref_sha256=groups.sha(r)).items() if k != "limits"}),
              cut_looser_states=dict(c_note=lambda a, r: passed(a, ref_sha256=groups.sha(r), states=dict(limits={**groups.STATES, "token_max_abs": .1}, **{"pass": True}))), cut_other_reference=dict(c_note=lambda a, r: passed(a, ref_sha256="0" * 64)),
              D_not_S=dict(tamper=flip("D/states.bin")), D_answers_not_S=dict(tamper=lambda top: (top / "D" / "answers.jsonl").write_text((top / "D" / "answers.jsonl").read_text().replace(", ", ",", 1))),
              practice_pair_differs=dict(tamper=flip("practice/price4_g16_rest.states.bin")), practice_again_differs=dict(tamper=flip("parity/again.states.bin.meta.json")),
              second_reading_missing=dict(readings=(1, 2)), reading_of_24_without_its_pair=dict(size=24, readings=(1, 2, 4)),
              cut_without_a_difference=dict(change=answers(2), ids=None, tamper=lambda top: (top / "parity" / "cut_ids.json").write_text(json.dumps(json.loads((top / "parity" / "cut_ids.json").read_text())[:-1]))),
              cut_in_another_order=dict(tamper=lambda top: (top / "parity" / "cut_ids.json").write_text(json.dumps(list(reversed(json.loads((top / "parity" / "cut_ids.json").read_text())))))),
              cut_answers_rewritten=dict(tamper=lambda top: (top / "parity" / "cut" / "answers.jsonl").write_text((top / "parity" / "cut" / "answers.jsonl").read_text().replace(", ", ",", 1))),
              cut_states_not_S=dict(tamper=lambda top: (lambda f: f.write_bytes(f.read_bytes()[:-2] + bytes([f.read_bytes()[-2] ^ 1, f.read_bytes()[-1]])))(top / "parity" / "cut" / "states.bin")),
              reference_of_other_questions=dict(ref=lambda c, s, r: reference(c, s, r)[1:] + reference(c, s, r)[:1]))
for name, kw in refuse.items(): assert (x := world(**kw))["result"] == "refused", (name, x)
assert world(readings=(1,))["result"] == "pass", "below 192 rows only reading 1 exists: no pair, and group 1 read again must still be bit-identical"
assert world(size=24)["result"] == "pass" and world(size=24)["practice"]["reading"] == 2, "at 24 the first reading of 24 is reading 2, its pair reading 3"
print("refusals: D or practice group 1 read again not bit-identical, a practice pair that differs, a missing pair, a parity report open, with other limits or of other answers,")
print("  a cut of other questions, in another order, rewritten or with other states, and a reference of other questions; below 192 rows and at 24: pass")

with tempfile.TemporaryDirectory() as td:                                     # groups.py cut: the IDs, and S's input lines byte for byte
    top = pathlib.Path(td); rng = np.random.default_rng(3); rows, H = [], []
    for i in range(N):
        ids_ = [int(v) for v in rng.integers(0, 99, 3)]; rows.append(dict(id=f"q{i}", cut=1, n_question=2, prompt_ids=[1, i], answer_ids=ids_, answer_text="", stop_reason="eos", faults={}, generated=[dict(pos=j, token=t, logp=-1.0, margin=1.0, entropy=1.0) for j, t in enumerate(ids_)], yes_no=dict(log_odds=0.0, yes_logp=-1.0, no_logp=-1.0))); H.append(np.zeros((4, 4, W)))
    write(top / "S", rows, H); r = copy.deepcopy([rows[int(i[1:])] for i in groups.neighbours([x["id"] for x in rows])]); c = next(x for x in r if x["id"] not in groups.sample(rows, 16)); c["answer_ids"] = c["answer_ids"][:2] + [98]; c["generated"][2]["token"] = 98
    write(top / "R", r, [H[int(x["id"][1:])] for x in r]); (top / "groups.json").write_text(json.dumps(dict(group=16)))
    src = top / "input.jsonl"; src.write_bytes(b"".join(json.dumps(dict(id=x["id"], question_text=f"question  {x['id']}"), indent=None).encode() + b"\n" for x in rows))
    want = groups.cut(top / "groups.json", top / "S", top / "R", src, top / "ids.json", top / "ref_in.jsonl"); line = {json.loads(x)["id"]: x for x in src.read_bytes().splitlines()}
    assert want == groups.sample(rows, 16) + [c["id"]] and json.loads((top / "ids.json").read_text()) == want and (top / "ref_in.jsonl").read_bytes() == b"".join(line[i] + b"\n" for i in want)
    for name, f in dict(exists=lambda: groups.cut(top / "groups.json", top / "S", top / "R", src, top / "ids.json", top / "other.jsonl")).items():
        try: f(); raise AssertionError(name)
        except FileExistsError: pass
    (top / "shuffled.jsonl").write_bytes(b"".join(sorted(src.read_bytes().splitlines(True))))
    try: groups.cut(top / "groups.json", top / "S", top / "R", top / "shuffled.jsonl", top / "i2.json", top / "o2.jsonl"); raise AssertionError("another order")
    except ValueError: pass
print("groups.py cut: the sample, then the difference; the reference's input is S's input byte for byte; an input in another order or an existing file: refused\nALL OK")
