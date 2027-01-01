"""The second grouping: the 400 read again with random neighbours, and compared with the run's grouping, side by side, without any key. And the parity check
against the CPU reference on the practice group and on a fixed sample of the 400 (amendments of 2027-01-01).

  groups.py input INPUT OUT G                                the same questions, in groups of G formed from a hash of the ID alone
  groups.py cut GROUPS S R INPUT IDS OUT                      the questions the reference reads: the fixed sample of S, then the answers that differ between S and R
  groups.py check GROUPS S R D PRACTICE PARITY OUT           bit-identity, parity and neighbours; run.py room demands a pass for exactly these answers

S is the run's reading of the 400, R the reading in groups of the hash, D the reading of S's input once more with the logits written. PRACTICE holds the
chip's practice readings (priceN_gG_group1 and _rest). PARITY holds again.* (practice group 1 read again with the logits), practice.json (its parity
report) and practice_ref.jsonl (the reference), cut/ (the answers and states of the questions in cut_ids.json, cut from D), cut.json (their parity report) and cut_ref.jsonl (the reference).
"""
import hashlib, json, sys
from pathlib import Path
import numpy as np
import late, score as S

sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
ANSWERS, SAMPLES = 4, .02                                                    # at most 4 answers of the 400, at most 2% of the sample answers
LIMITS = dict(median_abs_dlogp=.001, p99_abs_dlogp=.01, large_error_limit=.01, tie_raw_margin=.01, yes_no_odds_limit=.02, yes_no_logp_limit=.01, tv_limit=.01, p99_method="nearest_rank")
STATES = dict(max_rel_l2=.01, token_median_max_abs=.001, token_p99_max_abs=.01, token_max_abs=.05)          # the parity limits of the plan, as check_answer_vs_ref.py writes them
READ = (".jsonl", ".states.bin", ".states.bin.meta.json")                   # one reading: answers, states and their meta, named as the reader names them
SAMPLE = 16                                                                  # questions of the sample chosen by hash alone


def neighbours(ids):
    return sorted(ids, key=lambda i: S.order(f"neighbours:{i}"))


def kept(s, r, size):
    """For each question, how many of its neighbours in S are its neighbours in R too."""
    near = lambda ids: {i: set(ids[k - k % size:k - k % size + size]) - {i} for k, i in enumerate(ids)}
    a, b = near(s), near(r); return {i: len(a[i] & b[i]) for i in s}


def sample(rows, size):
    """The fixed sample of S: the 16 IDs with the lowest hash of "parity:ID"; the first and the last question in the order of lengths (tokens, ties by hash);
    at 24 the two questions of the short group with the lowest hash that aren't chosen yet. Nothing of it depends on what the reader wrote."""
    ids = [r["id"] for r in rows]; length = {r["id"]: len(r["prompt_ids"]) for r in rows}; h = lambda i: S.order(f"parity:{i}"); by = lambda i: (length[i], S.order(i))
    pick = sorted(ids, key=h)[:SAMPLE]; pick += [i for i in dict.fromkeys((min(ids, key=by), max(ids, key=by))) if i not in pick]
    if size == 24: pick += [i for i in sorted(sorted(ids, key=lambda i: S.order(f"short:{i}"))[:len(ids) % size], key=h) if i not in pick][:2]
    return pick


def moved(a, b):
    """The questions whose answer differs between S and R, in the order of S."""
    y = {q["id"]: q for q in b}
    if sorted(y) != sorted(q["id"] for q in a) or len(y) != len(b): raise ValueError("the two readings hold other questions")
    return [q["id"] for q in a if (q["answer_ids"], q["stop_reason"]) != (y[q["id"]]["answer_ids"], y[q["id"]]["stop_reason"])]


def cut_ids(a, b, size):
    pick = sample(a, size); return pick + [i for i in moved(a, b) if i not in pick]


def parity(path, answers):
    """A pass of the parity check against the CPU reference, for exactly these answers and with the plan's limits."""
    note = json.loads(Path(path).read_text())
    if note.get("status") != "pass" or note.get("pass") is not True: raise ValueError(f"{path}: the parity check against the reference didn't pass")
    if note.get("limits") != LIMITS or (note.get("states") or {}).get("limits") != STATES or (note.get("states") or {}).get("pass") is not True: raise ValueError(f"{path}: the parity check didn't use the plan's limits, or didn't check the states")
    if note.get("cand_sha256") != sha(answers): raise ValueError(f"{path}: the parity check belongs to other answers")
    return note


def same(one, two):
    """Bit for bit: the answers, the states and the meta of two readings of the same input."""
    return [sha(Path(f"{one}{x}")) for x in READ] == [sha(Path(f"{two}{x}")) for x in READ]


def near_tie(q, s_ids, r_ids):
    """Where S and R first differ, the reference, reading S's text, has S's and R's tokens as its winner and runner-up, less than .01 apart in raw logits."""
    k = next((j for j in range(min(len(s_ids), len(r_ids))) if s_ids[j] != r_ids[j]), None)
    if k is None or q["saved_tokens"][:len(s_ids)] != s_ids: return dict(step=k, ok=False, why="no differing token, or the reference read another text")
    pair, m = {q["top1_tokens"][k], q["runner_up_tokens"][k]}, q["raw_margins"][k]
    return dict(step=k, S=s_ids[k], R=r_ids[k], winner=q["top1_tokens"][k], runner_up=q["runner_up_tokens"][k], raw_margin=m, ok=pair == {s_ids[k], r_ids[k]} and 0 <= m < LIMITS["tie_raw_margin"])


def check(groups, s_dir, r_dir, d_dir, practice, p):
    size = json.loads(Path(groups).read_text())["group"]; first, partner = (1, 4) if size == 16 else (2, 3)
    a, A = late.load(s_dir); b, B = late.load(r_dir); files = {d: {n: sha(f / n) for n in late.FILES} for d, f in (("S", s_dir), ("R", r_dir), ("D", d_dir))}
    s, r = [x["id"] for x in a], [x["id"] for x in b]
    if sorted(s) != sorted(r) or len(set(s)) != len(s): raise ValueError("the two readings hold other questions")
    if r != neighbours(s): raise ValueError("R isn't in the groups of the hash")
    # Bit-identity: the reader repeats itself, and writing the logits changes nothing.
    one = lambda n, part: practice / f"price{n}_g{size}_{part}"
    if one(partner, "group1").with_suffix(".jsonl").exists() or one(partner, "rest").with_suffix(".jsonl").exists():
        if not (same(one(first, "group1"), one(partner, "group1")) and same(one(first, "rest"), one(partner, "rest"))): raise ValueError(f"practice readings {first} and {partner} aren't bit-identical: back to the reviewer before any reading of the 400")
    elif size != 16 or list(practice.glob("price[234]_*")): raise ValueError("the second practice reading of this group size is missing")
    if not same(one(first, "group1"), p / "again"): raise ValueError("practice group 1, read again with its logits, isn't bit-identical to the practice reading")
    if files["D"] != files["S"]: raise ValueError("S, read again with its logits (D), isn't bit-identical to S")
    # (a) the practice group against the reference; (c) the fixed sample of S and the differing answers against the reference.
    out = dict(groups=sha(groups), group=size, S=files["S"], R=files["R"], D=files["D"], practice=dict(reading=first, again=sha(p / "again.jsonl"), parity=sha(p / "practice.json"), reference=sha(p / "practice_ref.jsonl"))); bad = []
    if parity(p / "practice.json", p / "again.jsonl").get("ref_sha256") != sha(p / "practice_ref.jsonl"): raise ValueError("the reference of the practice group isn't the one the parity check read")
    if [q["id"] for q in late.lines(p / "practice_ref.jsonl")] != [q["id"] for q in late.lines(Path(f"{one(first, 'group1')}.jsonl"))]: raise ValueError("the reference read other questions than practice group 1")
    want, (c, C) = cut_ids(a, b, size), late.load(p / "cut"); raw = {json.loads(x)["id"]: x for x in (s_dir / "answers.jsonl").read_bytes().splitlines() if x.strip()}
    if json.loads((p / "cut_ids.json").read_text()) != want or [x["id"] for x in c] != want: raise ValueError("the reference read other questions than the fixed sample and the differing answers")
    if (p / "cut" / "answers.jsonl").read_bytes() != b"".join(raw[i] + b"\n" for i in want) or any(not np.array_equal(C[i], A[i]) for i in want): raise ValueError("the questions the reference read aren't S's, byte for byte")
    note = parity(p / "cut.json", p / "cut" / "answers.jsonl")
    if note.get("ref_sha256") != sha(p / "cut_ref.jsonl"): raise ValueError("the reference's answers aren't the ones the parity check read")
    out["parity"] = dict(cut=sha(p / "cut.json"), sample=len(sample(a, size)), questions=len(want))
    k = kept(s, r, size); out["neighbours_kept"] = dict(mean=round(float(np.mean(list(k.values()))), 3), largest=max(k.values())); bad += ["a question kept half of its neighbours"] * (2 * max(k.values()) >= size - 1)
    x, y, ref = {q["id"]: q for q in a}, {q["id"]: q for q in b}, late.lines(p / "cut_ref.jsonl")
    if [q["id"] for q in ref] != want: raise ValueError("the reference read other questions than the cut")
    ref = {q["id"]: q for q in ref}
    gone = moved(a, b); still = [i for i in s if i not in gone]
    out["answers_differ"] = gone; bad += [f"{len(gone)} answers differ"] * (len(gone) > ANSWERS)
    out["near_ties"] = t = {i: near_tie(ref[i], x[i]["answer_ids"], y[i]["answer_ids"]) for i in gone}; bad += [f"{i}: the difference doesn't begin at a near-tie" for i, v in t.items() if not v["ok"]]
    draws = [(p_, q) for i in s for p_, q in zip(x[i].get("samples", []), y[i].get("samples", []))]
    if [(p_["sample_idx"], p_["seed"]) for p_, _ in draws] != [(q["sample_idx"], q["seed"]) for _, q in draws] or sum(len(x[i].get("samples", [])) for i in s) != len(draws) or sum(len(y[i].get("samples", [])) for i in s) != len(draws): raise ValueError("the samples of S and R don't pair, one to one, with the same seeds")
    out["samples"] = len(draws); out["samples_differ"] = d = sum(p_["token_ids"] != q["token_ids"] for p_, q in draws); bad += [f"{d} sample answers differ"] * (d > SAMPLES * len(draws))
    rival = out["rival_side"] = {}
    for v in late.VALUES: rival[v] = t = late.spread([abs(p_[v] - q[v]) for i in still for p_, q in zip(x[i]["generated"], y[i]["generated"])] or [0.0]); bad += [f"{v} beyond the limits"] * (t["median"] > .001 or t["p99"] > .01)
    for v, limit in (("log_odds", .02), ("yes_logp", .01), ("no_logp", .01)): rival[v] = m = max([abs(x[i]["yes_no"][v] - y[i]["yes_no"][v]) for i in still] or [0.0]); bad += [f"{v} beyond the limit"] * (m > limit)
    out["states_side"] = t = late.spread([g for i in still for g in np.abs(A[i] - B[i]).max(axis=(1, 2))]); bad += ["states beyond the limits"] * (t["median"] >= .001 or t["p99"] >= .01 or t["largest"] >= .05)
    return dict(result="fail" if bad else "pass", reasons=bad, **out)


def cut(groups, s_dir, r_dir, source, ids_out, input_out):
    """The IDs for cut_answers.py and, byte for byte from the reader's input of S, the input of the reference, in the same order."""
    size = json.loads(Path(groups).read_text())["group"]; a, _ = late.load(s_dir); b, _ = late.load(r_dir); want = cut_ids(a, b, size)
    rows = {json.loads(x)["id"]: x for x in Path(source).read_bytes().splitlines() if x.strip()}
    if [json.loads(x)["id"] for x in Path(source).read_bytes().splitlines() if x.strip()] != [q["id"] for q in a]: raise ValueError("the input isn't S's input, in S's order")
    Path(ids_out).open("x").write(json.dumps(want)); Path(input_out).open("xb").write(b"".join(rows[i] + b"\n" for i in want)); return want


if __name__ == "__main__":
    if sys.argv[1] == "input":
        rows = {json.loads(x)["id"]: x for x in open(sys.argv[2])}; size = int(sys.argv[4]); Path(sys.argv[3]).open("x").write("".join(rows[i] for i in neighbours(list(rows)))); print(len(rows), "questions in groups of", size)
    elif sys.argv[1] == "cut":
        w = cut(*map(Path, sys.argv[2:8])); print(len(w), "questions for the reference")
    else:
        out = check(*map(Path, sys.argv[2:8])); Path(sys.argv[8]).open("x").write(json.dumps(out, indent=1)); print(json.dumps({k: v for k, v in out.items() if k not in ("S", "R", "D")}, indent=1)); sys.exit(out["result"] != "pass")
