"""AL03 trajectory programs with the previously verified CPU checkpoint."""

import json, struct, sys, time, zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "anchor_lifting_v2"))
from model import t, F, rms, attention, sha, Qwen, PIN
from lift import Stack

SCALES = [0.0, 0.01, 0.025, 0.05, 0.10, 0.20]
ARMS = ["anchor", "seed", "coord"]
SKILLS = ["range", "binding"]
END = 248046


def wrap(text):
    return f"<|im_start|>user\n{text}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n"


def suffix(m, state, w):
    # Always recompute layer 23 after editing 22, including its Q,K,V.
    h, k = state
    h = h + F.linear(k, w)
    p, a = m.layers[23]
    h = h + attention(rms(h) * (1 + p["input_layernorm.weight"]), a)
    x = rms(h) * (1 + p["post_attention_layernorm.weight"])
    k = F.silu(F.linear(x, p["mlp.gate_proj.weight"])) * F.linear(
        x, p["mlp.up_proj.weight"]
    )
    return h, k


def encode(rows, arm, idx):
    # Shared 18-bit symbol dictionary, byte references, common chat literal implicit.
    symbols = sorted(
        {v for x, items in rows for v in x + [i for _, y, z in items for i in (y, z)]}
    )
    assert len(symbols) < 256 and max(symbols) < 248320
    packed = sum(v << (18 * i) for i, v in enumerate(symbols)).to_bytes(
        (18 * len(symbols) + 7) // 8, "little"
    )
    b = bytes([len(symbols)]) + packed
    for ids, triples in rows:
        b += bytes([len(ids)]) + bytes(symbols.index(v) for v in ids)
        assert len(triples) == 3
        for j, y, z in triples:
            b += bytes([j, symbols.index(y), symbols.index(z)])
    body = struct.pack(
        "<4sBbb16s", b"AL03", ARMS.index(arm), idx, len(rows), bytes.fromhex(PIN)[:16]
    ) + zlib.compress(b, 9)
    return body + bytes.fromhex(sha(body))[:16]


def decode(p):
    assert len(p) <= 512 and bytes.fromhex(sha(p[:-16]))[:16] == p[-16:]
    tag, arm, idx, count, pin = struct.unpack("<4sBbb16s", p[:23])
    assert tag == b"AL03" and pin == bytes.fromhex(PIN)[:16] and abs(idx) < len(SCALES)
    b = zlib.decompress(p[23:-16])
    end = 1 + (18 * b[0] + 7) // 8
    bits = int.from_bytes(b[1:end], "little")
    table = [(bits >> (18 * i)) & 262143 for i in range(b[0])]
    rows = []
    for _ in range(count):
        n = b[end]
        end += 1
        ids = [table[i] for i in b[end : end + n]]
        end += n
        items = []
        for _ in range(3):
            i, y, z = b[end : end + 3]
            end += 3
            items.append((i, table[y], table[z]))
        rows.append((ids, items))
    assert end == len(b) and encode(rows, ARMS[arm], idx) == p
    return rows, ARMS[arm], SCALES[abs(idx)] * (-1 if idx < 0 else 1)


def direction(m, rows, keys, arm, layer):
    inp = []
    out = []
    for (_, items), k in zip(rows, keys):
        for pos, y, z in items:
            inp.append(k[pos])
            out.append((m.head[y] - m.head[z]) * m.gamma)
    x, y = t.stack(inp), t.stack(out)
    if arm == "seed":
        rng = t.Generator().manual_seed(1789368711 + layer)
        x = t.randn(x.shape, generator=rng)
        y = t.randn(y.shape, generator=rng)
    a = F.normalize(y).T @ F.normalize(x)
    if arm == "coord":
        loc = a.abs().flatten().topk(24).indices
        u = t.zeros_like(a)
        u.flatten()[loc] = a.flatten()[loc]
        a = u
    return a / (a.norm() * 2**0.5)


def deploy(stack, p, restore=False):
    rows, arm, scale = decode(p)
    m = stack.m
    hashes = []
    for layer in [22, 23] if restore else [23, 22]:
        keys = [m.prefix(ids, layer, True)[1] for ids, _ in rows]
        a = direction(m, rows, keys, arm, layer)
        step = (a * scale / stack.scale[layer]).round().int()
        v = stack.q[layer].int() + (-step if restore else step)
        assert -32768 <= v.min() and v.max() <= 32767
        stack.q[layer].copy_(v)
        stack.sync(layer)
        hashes.append(stack.hashes())
    return hashes


def support(m, records):
    rows = []
    states = []
    keys = []
    goals = []
    for e in records:
        ids = m.ids(wrap(e["prompt"]))
        target = m.ids(e["answer"]) + [END]
        full = ids + target[:-1]
        src = m.prefix(full, 22, True)
        h, k = suffix(m, src, m.down(22))
        z = m.logits(h[-len(target) :], k[-len(target) :])
        loss = -z.log_softmax(-1)[t.arange(len(target)), target]
        structure = [
            j
            for j in range(1, len(target) - 1)
            if not m.tok.decode([target[j]]).isdigit()
        ]
        mid = max(
            structure or list(range(1, len(target) - 1)), key=lambda j: float(loss[j])
        )
        points = []
        for j in [0, mid, len(target) - 1]:
            z[j, target[j]] = -t.inf
            points.append((len(ids) - 1 + j, target[j], int(z[j].argmax())))
        rows.append((full, points))
        states.append(src)
        keys.append(k)
        goals.append(target)
    return rows, states, keys, goals


def targets(m, states, goals, w):
    hs, ks = [], []
    for src, g in zip(states, goals):
        h, k = suffix(m, src, w)
        hs.append(h[-len(g) :])
        ks.append(k[-len(g) :])
    return t.cat(hs), t.cat(ks)


def loss(m, features, w, g):
    z = m.logits(*features, w)
    return F.cross_entropy(z, g)


def search(stack, data, arm):
    m = stack.m
    rows, states, keys, goals = data
    rows = rows.copy()
    while len(encode(rows, arm, 0)) > 512:
        rows.pop()
    assert len(rows) >= 3
    dirs = [
        direction(m, rows, [x[1] for x in states], arm, 22),
        direction(m, rows, keys, arm, 23),
    ]
    g = t.tensor(sum(goals, []))
    grid = []
    for idx in [0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5]:
        p = encode(rows, arm, idx)
        scale = decode(p)[2]
        w = []
        for i, a in enumerate(dirs, 22):
            q = stack.q[i].int() + (a * scale / stack.scale[i]).round().int()
            assert -32768 <= q.min() and q.max() <= 32767
            w.append(q * stack.scale[i])
        value = float(loss(m, targets(m, states, goals, w[0]), w[1], g))
        assert 0 <= value < 1000
        grid.append((idx, value, [sha(v.numpy()) for v in w]))
    best = min(grid, key=lambda r: r[1])
    p = encode(rows, arm, best[0])
    apply = deploy(stack, p)
    snapshot = [m.down(i).clone() for i in (22, 23)]
    assert [sha(v.numpy()) for v in snapshot] == best[2]
    undo = deploy(stack, p, True)
    assert undo[-1] == stack.base
    return snapshot, dict(
        packet=p.hex(),
        size=len(p),
        supports=len(rows),
        grid=grid,
        selected=best[0],
        apply=apply,
        undo=undo,
    )


def reset_lora(m, data):
    # Gradient training of two low-rank factors on all target tokens, backbone frozen.
    _, states, _, goals = data
    features = targets(m, states, goals, m.down(22))
    g = t.tensor(sum(goals, []))
    losses = []
    best = float("inf")
    with t.enable_grad():
        rng = t.Generator().manual_seed(9354)
        a = (0.01 * t.randn((4, 3584), generator=rng)).requires_grad_()
        b = t.zeros((1024, 4), requires_grad=True)
        opt = t.optim.Adam([a, b], lr=0.002)
        for i in range(11):
            opt.zero_grad()
            delta = b @ a
            val = loss(m, features, m.down(23) + delta, g)
            value = val.detach().item()
            losses.append(value)
            if value < best:
                best = value
                saved = delta.detach().clone()
            if i != 10:
                val.backward()
                opt.step()
    return [m.down(22), m.down(23) + saved], dict(
        losses=losses, factor_bytes=(a.numel() + b.numel()) * 4
    )


def sample(m, text, weights, cache):
    ids = m.ids(wrap(text))
    gen = []
    for j in range(16):
        key = tuple(ids + gen)
        if key not in cache:
            cache[key] = m.prefix(key, 22, True)
        h, k = suffix(m, cache[key], weights[0])
        logits = m.logits(h[-1], k[-1], weights[1])
        assert t.isfinite(logits).all()
        token = int(logits.argmax())
        if token in (248046, 248044):
            return m.tok.decode(gen, skip_special_tokens=False), len(ids), gen, True
        gen.append(token)
    return m.tok.decode(gen, skip_special_tokens=False), len(ids), gen, False


def save(f, x):
    with f.open("x") as h:
        json.dump(x, h, indent=1, allow_nan=False)


def run(mode, path, out):
    assert __debug__ and mode in ("dev", "sealed")
    if mode == "sealed":
        assert json.loads((out.parent / "dev" / "score.json").read_text())["passed"]
    raw = path.read_bytes()
    assert (
        sha(raw)
        == {
            "dev": "f9a40d6c995a099c61553c8320e54c8cd41bcbd7f8632bae2fb0925edd8f3201",
            "sealed": "4158a3b214b7d606f063368c3dcd9472c7d9a90d7863d9f42aab7a6cb91b4a1e",
        }[mode]
    )
    data = json.loads(raw)
    out.mkdir()
    start = time.monotonic()
    m = Qwen()
    stack = Stack(m)
    base = [m.down(22), m.down(23)]
    variants = [("base", None, base, "")]
    stats = {}
    for skill in SKILLS:
        rows = [x for x in data if x["skill"] == skill and x["split"] == "support"]
        info = support(m, rows)
        demos = "\n\n".join(r["prompt"] + "\n" + r["answer"] for r in rows) + "\n\n"
        variants.append(("icl", skill, base, demos))
        for arm in ARMS + ["lora"]:
            t0 = time.monotonic()
            w, log = reset_lora(m, info) if arm == "lora" else search(stack, info, arm)
            log["elapsed"] = time.monotonic() - t0
            stats[arm + "/" + skill] = log
            variants.append((arm, skill, w, ""))
            print(
                "fitted",
                skill,
                arm,
                log.get("size"),
                log.get("selected"),
                log["elapsed"],
                flush=True,
            )
    save(out / "selection.json", stats)
    pred = []
    for i, q in enumerate([x for x in data if x["split"] == "test"]):
        cache = {}
        for arm, skill, w, pre in variants:
            t0 = time.monotonic()
            output, n, tokens, ended = sample(m, pre + q["prompt"], w, cache)
            p = dict(id=q["id"], arm=arm, output=output)
            if skill:
                p["specialist"] = skill
            pred.append(p)
            with (out / "trace.jsonl").open("a") as h:
                print(
                    json.dumps(
                        dict(
                            id=q["id"],
                            arm=arm,
                            specialist=skill,
                            tokens=tokens,
                            ended=ended,
                            prompt=n,
                            seconds=time.monotonic() - t0,
                        )
                    ),
                    file=h,
                )
        print(
            "query",
            i + 1,
            "calls",
            m.calls,
            "tokens",
            m.tokens,
            round(time.monotonic() - start, 2),
            flush=True,
        )
    assert stack.hashes() == stack.base
    save(out / "predictions.json", pred)
    save(
        out / "receipt.json",
        dict(
            seconds=time.monotonic() - start,
            calls=m.calls,
            tokens=m.tokens,
            restored=stack.hashes(),
            predictions=len(pred),
            device="cpu",
            dollars=0,
        ),
    )


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
