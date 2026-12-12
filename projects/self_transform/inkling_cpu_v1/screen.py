"""Fit and audit specialist edits on the full model's cached output-head inputs."""

from pathlib import Path
import hashlib
import json
import struct
import sys
import time
import torch as t
from judge.score import evaluate

TASKS = ("even", "below")
ARMS = ("adapter", "fixed", "program")
WEIGHTS = (0.0, 0.25, 1.0, 4.0)
# Row changes measured in 1/64 units. Last two are paired.
MOVES = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1))
VAL = Path("validation")
TEST = Path("test")


def save(path, x):
    with path.open("x") as f:
        json.dump(x, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")


def raw(w):
    return w.contiguous().view(t.uint8).numpy().tobytes()


def digest(x):
    return hashlib.sha256(x).hexdigest()


def packet(steps):
    return struct.pack("<4sHH", b"INK1", len(steps), 64) + b"".join(
        struct.pack("<Hbb", j, a, b) for j, a, b in steps
    )


def apply(rows, code, direction):
    j, a, b = code
    if not 0 <= j < 2304 or (a, b) not in MOVES or direction not in [-1, 1]:
        raise ValueError("invalid move")
    before = rows[:, j].double()
    delta = t.tensor([a, b], dtype=t.float64) * direction / 64
    exact = before + delta
    changed = exact.bfloat16()
    if not t.equal(changed.double(), exact) or raw((exact - delta).bfloat16()) != raw(
        rows[:, j]
    ):
        raise ValueError("inexact")
    rows[:, j] = changed


def replay(base, data):
    magic, n, den = struct.unpack("<4sHH", data[:8])
    steps = list(struct.iter_unpack("<Hbb", data[8:]))
    assert magic == b"INK1" and n == len(steps) <= 48 and den == 64
    assert len({j for j, _, _ in steps}) == len(steps)
    live = base.clone()
    states = [raw(live)]
    for code in steps:
        apply(live, code, 1)
        states.append(raw(live))
    result = live.clone()
    for i in range(n - 1, -1, -1):
        apply(live, steps[i], -1)
        assert raw(live) == states[i]
    return result, [digest(x) for x in states]


def margin(x, w):
    return x @ (w[0].double() - w[1].double())


def dense(x, y, mask, w, penalty):
    # Dense rank-one output correction (+d/2, -d/2) against the base margin.
    delta = t.zeros(2304, dtype=t.float64, requires_grad=True)
    initial = margin(x, w)
    opt = t.optim.LBFGS(
        [delta], max_iter=100, history_size=10, line_search_fn="strong_wolfe"
    )

    def closure():
        opt.zero_grad()
        change = x @ delta
        loss = (
            t.nn.functional.softplus(-y[mask] * (initial + change)[mask]).mean()
            + penalty * change[~mask].square().mean()
            + 0.5 * delta.square().sum()
        )
        loss.backward()
        return loss

    opt.step(closure)
    return (w.double() + t.stack([delta.detach() / 2, -delta.detach() / 2])).bfloat16()


def sparse(x, y, mask, w, penalty, fixed):
    options = t.tensor(MOVES, dtype=t.float64)[:, :, None] / 64
    full = w.double()[None] + options
    valid = (full == full.bfloat16().double()).all(1) & (
        (full - options) == w.double()[None]
    ).all(1)
    valid &= (w != 0).all(0)[None]
    # The four possible changes to the binary pre-softcap margin.
    increments = (
        x[:, None, :]
        * t.tensor([1, -1, -1, 1, 2, -2], dtype=t.float64)[None, :, None]
        / 64
    )
    old = margin(x, w)
    cur = w.clone()
    steps = []
    for i in range(48):
        diff = margin(x, cur)[:, None, None] + increments
        loss = t.nn.functional.softplus(-y[mask, None, None] * diff[mask]).mean(0)
        loss += penalty * (diff[~mask] - old[~mask, None, None]).square().mean(0)
        loss[~valid] = t.inf
        best, kind = loss.min(0)
        ranking = t.argsort(best, stable=True)
        if not i:
            initial = ranking.tolist()
        j = initial[i] if fixed else int(ranking[0])
        if not t.isfinite(best[j]):
            break
        a, b = MOVES[int(kind[j])]
        steps.append((j, a, b))
        apply(cur, steps[-1], 1)
        valid[:, j] = False
    data = packet(steps)
    candidate, trace = replay(w, data)
    assert raw(candidate) == raw(cur)
    return cur, dict(packet=data.hex(), hashes=trace)


def load(name):
    keys, x, w = t.load(name + ".pt", map_location="cpu", weights_only=True)
    x = x.double()
    assert w.shape == (2, 2304) and w.dtype == t.bfloat16 and t.isfinite(x).all()
    y = t.tensor(
        [
            1.0 if (n % 2 == 0 if task == "even" else n < 500) else -1.0
            for task, n, _ in keys
        ]
    )
    return keys, x, y, w


def answer(x, w):
    # Original output projection and monotone softcap. Score only the two allowed tokens.
    p = 30 * t.tanh((x.float() @ w.float().T) / 30)
    assert t.isfinite(p).all()
    return p[:, 0] > p[:, 1]


def score(root, dataset, heads):
    keys, x, _, w = dataset
    predictions = {k: answer(x, v).tolist() for k, v in heads.items()}
    rows = [
        dict(task=task, number=n, **{k: v[i] for k, v in predictions.items()})
        for i, (task, n, _) in enumerate(keys)
    ]
    results = evaluate(rows)
    save(root / "rows.json", rows)
    save(root / "score.json", results)
    save(
        root / "inputs.json",
        dict(rows_sha=digest(raw(w)), hidden_sha=digest(raw(x.float())), keys=keys),
    )
    print(root, "adapter", results["adapter_pass"], "program", results["program_pass"])
    for k, d in results["tasks"].items():
        print(
            k,
            "base",
            d["base_correct"],
            [(arm, d["target"][arm]["net"], d["cross"][arm]["broken"]) for arm in ARMS],
        )


def fit():
    keys, x, y, w = load("train")
    val = load("validation")
    assert raw(w) == raw(val[3]) and not {r[1] for r in keys} & {r[1] for r in val[0]}
    VAL.mkdir()
    vx, vy = val[1:3]
    old = answer(vx, w) == (vy > 0)
    heads = {"base": w}
    receipts = {}
    for task in TASKS:
        m = t.tensor([s == task for s, _, _ in keys])
        vm = t.tensor([s == task for s, _, _ in val[0]])
        for arm in ARMS:
            start = time.process_time_ns()
            choices = []
            history = []
            name = task + "_" + arm
            for penalty in WEIGHTS:
                if arm == "adapter":
                    cand = dense(x, y, m, w, penalty)
                    extra = {}
                else:
                    cand, extra = sparse(x, y, m, w, penalty, arm == "fixed")
                good = answer(vx, cand) == (vy > 0)
                hit = int(good[vm].sum())
                cross = int(good[~vm].sum())
                lost = int((~vm & old & ~good).sum())
                ok = lost <= 2 and cross >= int(old[~vm].sum()) - 1
                rank = (1, hit, -lost, cross) if ok else (0, -lost, cross, hit)
                choices.append((rank, cand, extra))
                history.append(
                    dict(
                        penalty=penalty,
                        target=hit,
                        cross=cross,
                        broken=lost,
                        sha=digest(raw(cand)),
                    )
                )
            i = max(range(4), key=lambda j: choices[j][0])
            _, heads[name], extra = choices[i]
            cpu = time.process_time_ns() - start
            assert cpu <= 30_000_000_000
            receipts[name] = dict(chosen=i, candidates=history, cpu_ns=cpu, **extra)
            if arm == "adapter":
                t.save(heads[name], name + ".pt")
    save(VAL / "selection.json", receipts)
    score(VAL, val, heads)
    save(
        VAL / "lock.json",
        {p.name: digest(p.read_bytes()) for p in sorted(VAL.iterdir())},
    )


def qualified():
    lock = json.loads((VAL / "lock.json").read_text())
    assert set(lock) == {"rows.json", "score.json", "inputs.json", "selection.json"}
    assert all(digest((VAL / k).read_bytes()) == v for k, v in lock.items())
    s = evaluate(json.loads((VAL / "rows.json").read_text()))
    if not s["adapter_pass"] or s != json.loads((VAL / "score.json").read_text()):
        raise RuntimeError("STOP: adapter validation")
    assert all(
        a["cpu_ns"] <= 30_000_000_000
        for a in json.loads((VAL / "selection.json").read_text()).values()
    )


def heldout():
    qualified()
    data = load("test")
    w = data[-1]
    assert digest(raw(w)) == json.loads((VAL / "inputs.json").read_text())["rows_sha"]
    heads = {"base": w}
    for name, opt in json.loads((VAL / "selection.json").read_text()).items():
        if "packet" in opt:
            heads[name], trace = replay(w, bytes.fromhex(opt["packet"]))
            assert trace == opt["hashes"]
        else:
            heads[name] = t.load(name + ".pt", weights_only=True, map_location="cpu")
        assert digest(raw(heads[name])) == opt["candidates"][opt["chosen"]]["sha"]
    TEST.mkdir()
    score(TEST, data, heads)


if __name__ == "__main__":
    if not __debug__:
        raise ValueError()
    t.set_num_threads(1)
    print(
        "[run-contract] run_name=inkling_screen pairs_input_spec=PROTOCOL.md resume_from=none resume_stage=none decode=greedy eval_dataset_paths="
        + sys.argv[1]
        + " device=cpu schedule=A_then_B runtime_mode=cpu"
    )
    {"validation": fit, "test": heldout}[sys.argv[1]]()
