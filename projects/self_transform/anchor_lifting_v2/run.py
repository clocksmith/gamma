"""One-shot independent CPU comparison. No target is used during test generation."""

from pathlib import Path
import json, sys, resource, time
from model import t, Qwen, sha, PIN
from lift import Stack, pack, unpack, propose
from time import perf_counter as clock

CASES = "0db98c87c2354cc9b91e85e14b8a09868938b47c044f23791b35169dda6f83e9"
SKILLS = ["format", "math"]
ARMS = ["anchor", "seed", "coord", "lora"]


def save(path, obj):
    with path.open("x") as f:
        json.dump(obj, f, indent=1, allow_nan=False)


def prompt(r):
    return r["prompt"] + " "


def nll(z, labels):
    return -z.log_softmax(-1)[t.arange(len(labels)), labels]


def fit(m, stack, support, mode):
    start = clock()
    first = m.calls, m.tokens
    rows = []
    features = []
    labels = []
    states = []
    before = []
    for r in support:
        ids = m.ids(prompt(r))
        goal = m.ids(r["answer"] + "\n")
        full = ids + goal[:-1]
        h, k = m.prefix(full, 23, True)
        cut = len(ids) - 1
        features.append((h, k))
        states.append((h[cut:], k[cut:]))
        z = m.logits(h[cut:], k[cut:])
        loss = nll(z, goal)
        before.append(loss.mean().item())
        labels.append(goal)
        # Position with highest target NLL. Contrast with the strongest other token.
        j = int(loss.argmax())
        z[j, goal[j]] = -t.inf
        rows.append((full, cut + j, goal[j], int(z[j].argmax())))
    assert len(rows) == 4
    # Drop whole trailing anchors if necessary. Still score all four supports.
    used = 4
    while 72 + sum(2 + (18 * (len(x) + 2) + 7) // 8 for x, *_ in rows[:used]) > 512:
        used -= 1
    assert used >= 1
    rows = rows[:used]
    features = features[:used]
    d = propose(m, 23, rows, mode, features)
    tested = []
    old = m.down(23)
    for sign in [1, -1]:
        if mode == 3:
            weight = old + sign * 0.12 * (d[0] @ d[1].T)
        else:
            delta = (d * (0.12 * sign) / stack.scale[23]).round().int()
            out = stack.q[23].int() + delta
            assert out.max() <= 32767 and out.min() >= -32768
            weight = out * stack.scale[23]
        losses = [
            float(nll(m.logits(h, k, weight), g).mean())
            for (h, k), g in zip(states, labels)
        ]
        tested.append(
            dict(
                sign=sign,
                nll=losses,
                norm=float((weight - old).norm()),
                digest=sha(weight.numpy()),
            )
        )
    cand = [dict(sign=0, nll=before, norm=0, digest=sha(old.numpy())), *tested]
    selected = min(cand, key=lambda c: sum(c["nll"]))
    p = pack(rows, mode, selected["sign"])
    info = dict(
        candidates=cand,
        seconds=clock() - start,
        packet=p.hex(),
        bytes=len(p),
        terms=used,
        chosen=selected["sign"],
        scores=12,
        backbone=m.calls - first[0],
        tokens=m.tokens - first[1],
    )
    start = clock()
    # Reconstruct without support activations.
    del features, states, d
    if mode == 3:
        records, _, sg, _ = unpack(p)
        a, b = propose(m, 23, records, 3)
        weight = old + sg * 0.12 * (a @ b.T)
        info["resident_factor_bytes"] = (a.numel() + b.numel()) * 4
    else:
        stack.move([p])
        weight = old.clone()
    assert sha(weight.numpy()) == selected["digest"]
    info["apply_seconds"] = clock() - start
    info["apply_passes"] = m.calls - first[0] - 4
    start = clock()
    if mode != 3:
        stack.move([])
    info["revert_seconds"] = clock() - start
    info["revert_passes"] = m.calls - first[0] - 4 - info["apply_passes"]
    assert stack.hashes() == stack.base
    return info, weight


def generate(m, weights, caches, text):
    # Every greedy step uses the entire vocabulary. No answer grammar or test label.
    ids = m.ids(text)
    out = []
    z = None
    start = clock()
    calls = m.calls
    stop = "cap"
    for _ in range(6):
        full = tuple(ids + out)
        if full not in caches:
            caches[full] = m.prefix(full)
        h, k = caches[full]
        z = m.logits(h, k, weights)
        assert z.isfinite().all()
        v = int(z.argmax())
        out.append(v)
        if v in [248046, 248044]:
            stop = "eos"
            break
        if any(x in m.tok.decode(out) for x in ["\n", "\r"]):
            stop = "line"
            break
    return dict(
        output=m.tok.decode(out),
        ids=out,
        seconds=clock() - start,
        backbone=m.calls - calls,
        prompt_tokens=len(ids),
        stop=stop,
    )


def run(fn, folder):
    assert __debug__
    folder.mkdir()
    start = clock()
    m = Qwen()
    smoke = []
    for text, word in [
        ("The capital of France is", " Paris"),
        ("The opposite of hot is", " cold"),
        ("The capital of Italy is", " Rome"),
    ]:
        z = m.logits(*m.prefix(m.ids(text)))
        assert m.tok.decode([int(z.argmax())]) == word
        smoke.append(int(z.argmax()))
    original = [m.down(i).clone() for i in (22, 23)]
    base_weight = original[1]
    stack = Stack(m)
    stack0 = stack.hashes()
    for text in [
        "The capital of France is",
        "The opposite of hot is",
        "The capital of Italy is",
    ]:
        h, k = m.prefix(m.ids(text))
        assert m.logits(h, k, base_weight).argmax() == m.logits(h, k).argmax()
    data = fn.read_bytes()
    assert sha(data) == CASES
    cases = json.loads(data)
    support = {
        s: [r for r in cases if r["split"] == "support" and r["skill"] == s]
        for s in SKILLS
    }
    tests = [(r["id"], prompt(r)) for r in cases if r["split"] == "test"]
    results = {}
    weights = {}
    prompts = {}
    for skill, examples in support.items():
        results[skill] = {}
        prompts[skill] = "\n\n".join(prompt(r) + r["answer"] for r in examples) + "\n\n"
        for i, arm in enumerate(ARMS):
            info, w = fit(m, stack, examples, i)
            results[skill][arm] = info
            weights[skill, arm] = w
            print(
                "fit",
                skill,
                arm,
                info["bytes"],
                info["chosen"],
                round(clock() - start, 2),
                flush=True,
            )
    save(
        folder / "selection.json",
        dict(manifest=PIN, base=stack0, smoke=smoke, arms=results, log=stack.log),
    )
    preds = []
    native = []
    for count, (key, text) in enumerate(tests):
        for i, w in enumerate(original, 22):
            m.down(i).copy_(w)
        native.append(dict(id=key, **generate(m, base_weight, {}, text)))
        stack.sync(22)
        stack.sync(23)
        cache = {}
        preds.append(dict(id=key, arm="base", **generate(m, m.down(23), cache, text)))
        for skill in SKILLS:
            for arm in ARMS:
                preds.append(
                    dict(
                        id=key,
                        arm=arm,
                        specialist=skill,
                        **generate(m, weights[skill, arm], cache, text),
                    )
                )
            preds.append(
                dict(
                    id=key,
                    arm="icl",
                    specialist=skill,
                    **generate(m, m.down(23), cache, prompts[skill] + text),
                )
            )
        print(
            "query",
            count + 1,
            "of",
            len(tests),
            m.calls,
            m.tokens,
            round(clock() - start, 2),
            flush=True,
        )
    assert stack.hashes() == stack0
    save(folder / "native.json", native)
    save(folder / "predictions.json", preds)
    save(
        folder / "run.json",
        dict(
            elapsed=clock() - start,
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            predictions=len(preds),
            calls=m.calls,
            tokens=m.tokens,
            restored=stack.hashes(),
            device="cpu",
            cost_usd=0,
            torch=t.__version__,
            python=sys.version,
        ),
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
