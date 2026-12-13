"""Rebuild and validate an independent, deterministic metadata evaluation set."""
from collections import Counter
from hashlib import sha256
import json
from math import prod
from pathlib import Path
from random import Random

ROOT = Path(__file__).resolve().parent
TASKS = ("strict-range-string", "tensor-byte-range")
SYSTEM = ("Return the HTTP byte range header value as a JSON string to read exactly this tensor from its shard. "
          "Offsets start at zero and the last byte in a Range header is inclusive.")
CONTROL = "Reply with only the integer answer."
SHAPES = (
    ((2304, 64), ("self_attn.o_proj",)),
    ((3072, 2304), ("mlp.gate_proj", "mlp.up_proj")),
    ((16, 1024), ("mlp.router",)),
    ((2304, 3072), ("mlp.down_proj",)),
    ((2304, 2304), ("self_attn.q_proj",)),
    ((1024, 2304), ("self_attn.k_proj", "self_attn.v_proj")),
)


def compact(obj):
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=True)


def row(task, index, system, user, answer):
    return dict(id=f"iw2-{task}-{index+1:02d}", task=task,
                messages=[dict(role="system", content=system), dict(role="user", content=user)],
                expected=str(answer))


def generate():
    rng = Random(0x7139BC2E5A1)
    shards = rng.sample(range(282), 48)
    offsets = rng.sample(range(1_000_000, 59_000_001, 32), 48)
    layers = rng.sample(range(24), 24)
    shift = rng.randrange(1, 6)
    records = []
    for t, task in enumerate(TASKS):
        pairs = [(layer, (i + t * shift) % 6, i // 6) for i, layer in enumerate(layers)]
        rng.shuffle(pairs)
        for i, (layer, group, rep) in enumerate(pairs):
            shape, names = SHAPES[group]
            projection = names[rep % len(names)]
            start = offsets.pop()
            size = 2 * prod(shape)
            meta = dict(name=f"model.layers.{layer}.{projection}.weight", shard=shards.pop(),
                        offset=start, storedBytes=size, dtype="BF16", shape=shape)
            records.append(row(task, i, SYSTEM, compact(meta), f"bytes={start}-{start + size - 1}"))
    controls = [("37 + 46", 37+46), ("91 - 34", 91-34), ("12 * 8", 12*8),
                ("72 / 6", 72//6), ("58 + 29", 58+29), ("73 - 45", 73-45),
                ("9 * 7", 9*7), ("96 / 4", 96//4)]
    for i, (expression, answer) in enumerate(controls):
        records.append(row("retention", i, CONTROL, f"What is {expression}?", answer))
    return records


def validate(records, prompts):
    assert len(records) == len(prompts) == len({r["id"] for r in records}) == 56
    assert Counter(r["task"] for r in records) == {TASKS[0]: 24, TASKS[1]: 24, "retention": 8}
    assert len({r["messages"][1]["content"] for r in records}) == 56
    names, offsets, shards = set(), set(), set()
    shape_counts = {task: Counter() for task in TASKS}
    layer_counts = {task: Counter() for task in TASKS}
    for r, p in zip(records, prompts):
        assert set(p) == {"id", "task", "messages"} and r == dict(p, expected=r["expected"])
        assert isinstance(r["id"], str) and isinstance(r["expected"], str)
        sys, user = r["messages"]
        assert sys["role"] == "system" and user["role"] == "user"
        answer, task = r["expected"], r["task"]
        if task == "retention":
            assert sys["content"] == CONTROL and answer.isdecimal()
            _, _, x, op, y = user["content"].rstrip("?").split()
            x, y, z = int(x), int(y), int(answer)
            assert {"+": z-x == y, "-": z+y == x, "*": z == x*y, "/": z*y == x}[op]
            continue
        assert sys["content"] == SYSTEM
        meta = json.loads(user["content"])
        assert compact(meta) == user["content"]
        assert list(meta) == ["name", "shard", "offset", "storedBytes", "dtype", "shape"]
        name, shard, offset, size, dtype, shape = meta.values()
        assert dtype == "BF16" and size == 2 * shape[0] * shape[1]
        assert type(shard) is int and 0 <= shard <= 281 and shard not in shards
        assert type(offset) is int and 1_000_000 <= offset <= 59_000_000 and offset % 32 == 0
        assert name not in names and offset not in offsets
        names.add(name)
        offsets.add(offset)
        shards.add(shard)
        layer = int(name.split(".")[2])
        assert name in {f"model.layers.{layer}.{projection}.weight" for projection in dict(SHAPES)[tuple(shape)]}
        layer_counts[task][layer] += 1
        shape_counts[task][tuple(shape)] += 1
        a, b = answer.removeprefix("bytes=").split("-")
        assert a == str(offset) and b == str(int(b)) and answer == f"bytes={a}-{b}"
        assert int(b) - int(a) + 1 == size
    for task in TASKS:
        assert shape_counts[task] == {s: 4 for s, _ in SHAPES}
        assert layer_counts[task] == {i: 1 for i in range(24)}


if __name__ == "__main__":
    records = generate()
    cases = (compact(records) + "\n").encode()
    prompts = "".join(compact({k: v for k, v in r.items() if k != "expected"}) + "\n"
                      for r in records).encode()
    validate(json.loads(cases), [json.loads(line) for line in prompts.splitlines()])
    files = {"generate.py": Path(__file__).read_bytes(), "cases.json": cases, "prompts.jsonl": prompts}
    manifest = "".join(f"{sha256(data).hexdigest()}  {name}\n" for name, data in files.items())
    lock = ROOT / "SHA256SUMS"
    if lock.exists() and lock.read_bytes() != manifest.encode():
        raise RuntimeError("Output differs from frozen manifest")
    for name in ("cases.json", "prompts.jsonl"):
        (ROOT / name).write_bytes(files[name])
    if not lock.exists():
        lock.write_bytes(manifest.encode())
    print(Counter(r["task"] for r in records))
