"""Does the reader answer late questions as exactly as early ones? Three whole batches of a long run are read again in a fresh start, the last one first.

  late.py input INPUT OUT                      fixes the batches of four before the long run: the first, the middle and the last whole one
  late.py check RUN_FOLDER REPLAY_FOLDER OUT    compares tokens, ends, samples, values and states, without any key; run.py demands the result before it opens anything
"""
import hashlib, json, sys
from pathlib import Path
import numpy as np

BATCH = 4                                                                    # as in the run; run.py demands the same number
VALUES = ("logp", "margin", "entropy"); FORM = dict(dtype="float16", endian="little", stages=["pass1", "pass2", "pass3", "final"], tensor_names=["l_out-17", "l_out-35", "l_out-47", "result_norm"])
FILES = ("answers.jsonl", "states.bin", "states.bin.meta.json"); lines = lambda p: [json.loads(x) for x in open(p)]


def spread(v):
    v = np.sort(v); return dict(median=float(v[len(v) // 2]), p99=float(v[max(0, int(np.ceil(.99 * len(v))) - 1)]), largest=float(v[-1]))


def chosen(n, size=BATCH):
    """Row numbers of the batches, in the order of the replay."""
    whole = n // size
    if whole < 3: raise ValueError("fewer than three whole batches")
    return [b * size + i for b in (whole - 1, whole // 2, 0) for i in range(size)] + list(range(whole * size, n))          # a shorter last batch comes last, so that it stays short


def load(folder, keep=None):
    """Answers and states of one start. Every value and every row of states must belong to one written token, without gaps."""
    rows, meta = lines(folder / "answers.jsonl"), json.loads((folder / "states.bin.meta.json").read_text()); at, H = 0, {}
    if [r["id"] for r in rows] != [m["id"] for m in meta["items"]] or len({r["id"] for r in rows}) != len(rows): raise ValueError("answers and states name other questions")
    if [meta[k] for k in FORM] != list(FORM.values()): raise ValueError("unknown form of the states")
    h = np.memmap(folder / "states.bin", np.float16, "r"); wide = meta["n_embd"]
    if h.size != meta["total_rows"] * 4 * wide: raise ValueError("the states file has the wrong size")
    h = h.reshape(-1, 4, wide)
    for r, m in zip(rows, meta["items"]):
        n = r["n_question"]; ids = r["answer_ids"]
        if n != len(r["prompt_ids"]) or not ids or [(g["pos"], g["token"]) for g in r["generated"]] != list(enumerate(ids)) or r["faults"] != {} or not 0 < r["cut"] < n: raise ValueError(f"{r['id']}: values, tokens or the shared opening don't agree")
        want = [("last_question_token", -1, n - 1, r["prompt_ids"][-1])] + [("answer_token", j, n + j, t) for j, t in enumerate(ids)]
        if m["row_offset"] != at or m["n_rows"] != len(want) or [(p["kind"], p["answer_step"], p["pos"], p["token_id"]) for p in m["positions"]] != want or any(p["row"] != at + j or p["valid"] is not True for j, p in enumerate(m["positions"])):
            raise ValueError(f"{r['id']}: the states don't belong to the written tokens")
        part = h[at:at + len(want)]; at += len(want)
        if keep is None or r["id"] in keep: H[r["id"]] = np.array(part, np.float64)
        numbers = [g[k] for g in r["generated"] for k in VALUES] + [r["yes_no"][k] for k in ("log_odds", "yes_logp", "no_logp")]
        if not np.isfinite(numbers).all() or not np.isfinite(part).all(): raise ValueError(f"{r['id']}: not a number")
    if at != meta["total_rows"]: raise ValueError("states are left over")
    return rows, H


def same(r):
    """Everything that must be identical."""
    return dict(prompt=r["prompt_ids"], shared_opening=r["cut"], answer=r["answer_ids"], text=r["answer_text"], end=r["stop_reason"], yes_no=[r["yes_no"]["yes_token"], r["yes_no"]["no_token"]],
                samples=[[s[k] for k in ("sample_idx", "seed", "token_ids", "text", "stop_reason")] for s in r.get("samples", [])])


def check(run, again, size=BATCH):
    b, B = load(again); a, A = load(run, set(B)); a = [a[i] for i in chosen(len(a), size)]; files = {n: hashlib.sha256((run / n).read_bytes()).hexdigest() for n in FILES}
    if [r["id"] for r in a] != [r["id"] for r in b]: raise ValueError("the replay holds other questions, or another order")
    bad = [f"{x['id']}: {k}" for x, y in zip(a, b) for k in same(x) if same(x)[k] != same(y)[k]]
    if bad: return dict(result="fail", reasons=bad, questions=len(a), batch=size, files=files)
    out = dict(files=files, questions=len(a), batch=size, tokens=sum(len(x["answer_ids"]) for x in a), samples=sum(len(x.get("samples", [])) for x in a), values={})
    for k in VALUES: out["values"][k] = v = spread([abs(p[k] - q[k]) for x, y in zip(a, b) for p, q in zip(x["generated"], y["generated"])]); bad += [f"{k} beyond the limits"] * (v["median"] > .001 or v["largest"] > .01)
    for k, limit in (("log_odds", .02), ("yes_logp", .01), ("no_logp", .01)): out[k] = max(abs(x["yes_no"][k] - y["yes_no"][k]) for x, y in zip(a, b)); bad += [f"{k} beyond the limit"] * (out[k] > limit)
    out["states"] = v = spread([g for x in a for g in np.abs(A[x["id"]] - B[x["id"]]).max(axis=(1, 2))]); bad += ["states beyond the limits"] * (v["median"] >= .001 or v["p99"] >= .01 or v["largest"] >= .05)          # each token's largest gap over all four places
    return dict(result="fail" if bad else "pass", reasons=bad, **out)


if __name__ == "__main__":
    if sys.argv[1] == "input":
        rows = open(sys.argv[2]).readlines(); Path(sys.argv[3]).open("x").write("".join(rows[i] for i in chosen(len(rows)))); print("questions", [i + 1 for i in chosen(len(rows))])
    else:
        r = check(Path(sys.argv[2]), Path(sys.argv[3])); Path(sys.argv[4]).open("x").write(json.dumps(r, indent=1)); print(json.dumps(r, indent=1)); sys.exit(r["result"] != "pass")
