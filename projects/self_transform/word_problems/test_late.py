"""Made-up long runs and replays."""
import copy, json, pathlib, tempfile
import numpy as np, late
W, N = 16, 43
def write(folder, rows, H, change=None):
    folder.mkdir(); at, items = 0, []
    for r, h in zip(rows, H):
        n = r["n_question"]; items.append(dict(id=r["id"], row_offset=at, n_rows=len(h), positions=[dict(row=at, kind="last_question_token", answer_step=-1, pos=n - 1, token_id=r["prompt_ids"][-1], valid=True)] + [dict(row=at + 1 + j, kind="answer_token", answer_step=j, pos=n + j, token_id=t, valid=True) for j, t in enumerate(r["answer_ids"])])); at += len(h)
    meta = dict(late.FORM, stages=list(late.FORM["stages"]), total_rows=at, n_embd=W, items=items)
    if change: change(meta)
    (folder / "answers.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows)); np.concatenate(H).astype(np.float16).tofile(folder / "states.bin"); (folder / "states.bin.meta.json").write_text(json.dumps(meta))
def case(change=None, order=None, meta=None):
    rng = np.random.default_rng(1); top = pathlib.Path(tempfile.mkdtemp()); rows, H = [], []
    for i in range(N):
        n = int(rng.integers(2, 6)); ids = [int(v) for v in rng.integers(0, 99, n)]; o = float(rng.normal())
        rows.append(dict(id=f"q{i}", cut=1, n_question=2, prompt_ids=[1, i], answer_ids=ids, answer_text=str(i), stop_reason="eos", faults={}, generated=[dict(pos=j, token=ids[j], logp=-float(v), margin=float(v), entropy=float(v)) for j, v in enumerate(rng.random(n))],
                         yes_no=dict(yes_token=5, no_token=6, log_odds=o, yes_logp=o - 3, no_logp=-3.0), samples=[dict(sample_idx=k, seed=k, token_ids=[k], text=str(k), stop_reason="eos") for k in range(8)])); H.append(rng.uniform(-.4, .4, size=(n + 1, 4, W)))
    write(top / "a", rows, H); pick = order or late.chosen(N, 4); again, G = copy.deepcopy([rows[i] for i in pick]), [H[i].astype(np.float16).astype(float) for i in pick]
    if change: change(again, G)
    write(top / "b", again, G, meta)
    try: return late.check(top / "a", top / "b", 4)
    except ValueError as e: return dict(result="refused", reasons=[str(e)])
good = case(); assert good["result"] == "pass" and good["samples"] == 120 and good["states"]["largest"] == 0, good; assert late.chosen(43, 4) == [36, 37, 38, 39, 20, 21, 22, 23, 0, 1, 2, 3, 40, 41, 42] and late.chosen(400, 4) == [396, 397, 398, 399, 200, 201, 202, 203, 0, 1, 2, 3] and late.spread([0, 0, 1, 1])["median"] == 1
def half(r, h):
    for i, g in enumerate(g for x in r for g in x["generated"]): g["logp"] += .002 * (i % 2 == 0)
def nudge(where, by): return lambda r, h: where(h, by)
def stage(h, by):
    for x in h: x[:, 1, 3] += by
def one(h, by): h[5][1, 2, 3] = h[5][1, 2, 3] + by
fail = dict(token=lambda r, h: (r[0]["answer_ids"].__setitem__(0, 100), r[0]["generated"][0].update(token=100)), end=lambda r, h: r[1].update(stop_reason="max_tokens"), text=lambda r, h: r[1].update(answer_text="other"), sample=lambda r, h: r[2]["samples"][7].update(token_ids=[9]), sample_text=lambda r, h: r[2]["samples"][7].update(text="x"),
            sample_missing=lambda r, h: r[2]["samples"].pop(), yes_id=lambda r, h: r[2]["yes_no"].update(yes_token=6), entropy=lambda r, h: [g.update(entropy=9.0) for g in r[3]["generated"]], odds=lambda r, h: r[4]["yes_no"].update(log_odds=r[4]["yes_no"]["log_odds"] + .03), yes=lambda r, h: r[4]["yes_no"].update(yes_logp=r[4]["yes_no"]["yes_logp"] + .011),
            one_state=nudge(one, .1), one_stage_everywhere=nudge(stage, .002), one_state_beyond_p99=nudge(one, .020004), half_the_values=half, one_value=lambda r, h: r[0]["generated"][0].update(logp=-12.0))
for name, f in fail.items(): assert (x := case(f))["result"] == "fail", (name, x)
refuse = dict(no_values=lambda r, h: [x.update(generated=[]) for x in r], value_missing=lambda r, h: r[0]["generated"].pop(), shifted=lambda r, h: r[0]["generated"][1].update(pos=5), fault=lambda r, h: r[0].update(faults=dict(x=1)), nan=lambda r, h: r[6]["yes_no"].update(log_odds=float("nan")), nan_state=lambda r, h: h[7].__setitem__((0, 0, 0), np.nan),
              nan_value=lambda r, h: r[8]["generated"][1].update(margin=float("nan")), row_missing=lambda r, h: h.__setitem__(3, h[3][:1]), no_shared_opening=lambda r, h: r[0].update(cut=0))
for name, f in refuse.items(): assert (x := case(f))["result"] == "refused", (name, x)
for name, f in dict(stages=lambda m: m["stages"].reverse(), names=lambda m: m.update(tensor_names=m["tensor_names"][::-1]), position=lambda m: m["items"][2]["positions"][1].update(pos=0), total=lambda m: m.update(total_rows=m["total_rows"] - 1), row=lambda m: m["items"][4]["positions"][0].update(row=0)).items(): assert (x := case(meta=f))["result"] == "refused", (name, x)
assert case(order=[0, 1, 2, 3] + late.chosen(N, 4)[4:])["result"] == "refused"; print("ALL OK")
