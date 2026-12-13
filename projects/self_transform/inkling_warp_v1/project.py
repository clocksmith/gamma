"""Project two pinned rank-one adapters on Jupiter, without any prompt labels."""

import hashlib, json, os, struct, time
from pathlib import Path
import torch as t
from safetensors.torch import load_file

ROOT = Path(os.environ["MODEL"])
PIN = "ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17"
NAMES = ["k_proj", "o_gate_proj", "o_proj", "q_proj", "v_proj"]
TASKS = {
    "strict-range-string": "11ea4b7da3fc20e348dea00be65d3e0d2f8bfa3ff135d36d80d6d23619349509",
    "tensor-byte-range": "723d55cd6fd306fc7cc7d8e1f90ceab34a809e64bdb4ab2aa82d61e7d82b22ec",
}


def digest(b):
    return hashlib.sha256(b).hexdigest()


def manifest():
    raw = (ROOT / "manifest.json").read_bytes()
    assert digest(raw) == PIN
    v = json.loads(Path("verified.json").read_text())
    assert v["sha"] == PIN and v["shards"] == 282 and v["blake3"]
    return json.loads(raw)


def read(m, name, dtype):
    d = m["tensors"][name]
    b = bytearray()
    for p in d.get("spans", [d]):
        path = ROOT / m["shards"][p.get("shardIndex", p.get("shard"))]["filename"]
        with path.open("rb") as f:
            f.seek(p["offset"])
            b.extend(f.read(p["size"]))
    assert len(b) == d["size"]
    return t.frombuffer(b, dtype=dtype).reshape(d["shape"]).cuda()


def stats(d, x):
    return [float(z) for z in ((x * x).sum(), (x * d).sum(), ((d - x) ** 2).sum())]


def inner(x, y):
    return (x * y).sum(dtype=t.float64).item()


def pair(x):
    return t.stack((-x[:, 1::2], x[:, ::2]), -1).flatten(1)


def integer_turn(w, theta):
    s = w.abs().amax(1, keepdim=True) / 16384
    q = (w / s).round().int()
    h = digest(q.cpu().numpy())
    coeff = [-__import__("math").tan(theta / 2), __import__("math").sin(theta)]

    def turn(sign):
        for i in (0, 1, 0):
            q[:, i::2].add_(
                (q[:, 1 - i :: 2].double() * coeff[i]).round().int(), alpha=sign
            )
            assert int(q.min()) >= -32768 and int(q.max()) <= 32767

    turn(1)
    edited = q * s
    turn(-1)
    assert digest(q.cpu().numpy()) == h
    return edited - q * s


def main():
    start = time.monotonic()
    m = manifest()
    assert (
        t.cuda.is_available()
        and (t.ones((32, 32), device="cuda") @ t.ones((32, 32), device="cuda"))
        .mean()
        .item()
        == 32
    )
    print(t.cuda.get_device_name(), t.__version__, flush=True)
    adapters = {}
    out = Path("compiled")
    out.mkdir(mode=0o700)
    for task, pin in TASKS.items():
        fn = Path("../reversible-runtime-specialization-20261211") / (
            task + ".safetensors"
        )
        assert digest(fn.read_bytes()) == pin
        adapters[task] = load_file(fn, device="cuda:0")
    streams = {
        task: {name: bytearray() for name in ["spectral", "rotation", "plane"]}
        for task in TASKS
    }
    rows = []
    for layer in range(24):
        for proj in NAMES:
            base = f"model.layers.{layer}.self_attn."
            name = (
                base
                + ("o_proj.gate_proj" if proj == "o_gate_proj" else proj + ".linear")
                + ".weight"
            )
            w = read(m, name, t.bfloat16).float()
            assert w.isfinite().all()
            # Polynomial singular-value map: W + a W + b W W^T W.
            cubic = (w @ w.T) @ w if len(w) < w.shape[1] else w @ (w.T @ w)
            norm = inner(w, w)
            c = inner(w, cubic) / norm
            z = cubic - c * w
            zz = inner(z, z)
            bound = float(w.abs().sum(1).max() * w.abs().sum(0).max())
            j = pair(w)
            for task, f in adapters.items():
                p = "base_model.model." + base + proj + ".lora_"
                a, b = f[p + "A.weight"].float(), f[p + "B.weight"].float()
                d = b @ a
                assert w.shape == d.shape
                energy = inner(d, d)
                packet = streams[task]
                gain = inner(d, w) / norm
                beta = inner(d, z) / zz
                alpha = gain - beta * c
                packet["spectral"] += struct.pack("<ee", alpha, beta)
                alpha, beta = struct.unpack("<ee", packet["spectral"][-4:])
                # Positive derivative on [0, ||W||_2] using a certified upper bound.
                slope = 1 + alpha + 3 * min(0, beta) * bound
                assert slope > 0
                spec = alpha * w + beta * cubic
                import math

                angle = math.atan2(inner(d, j), norm + inner(d, w))
                packet["rotation"] += struct.pack("<f", angle)
                angle = struct.unpack("<f", packet["rotation"][-4:])[0]
                rot = (math.cos(angle) - 1) * w + math.sin(angle) * j
                dint = integer_turn(w, angle)
                # Stronger continuous diagnostic. Seeded B direction and W A^T define a plane.
                # Original W must be available to rederive this orientation.
                if energy > 0:
                    u = t.nn.functional.normalize(b[:, 0], dim=0)
                    v = (w @ a.T)[:, 0]
                    v = t.nn.functional.normalize(v - u * (u @ v), dim=0)
                    x = u @ w
                    y = v @ w
                    cw = t.outer(u, x) + t.outer(v, y)
                    jw = t.outer(u, y) - t.outer(v, x)
                    phi = math.atan2(inner(d, jw), inner(cw, cw) + inner(d, cw))
                else:
                    phi = 0
                packet["plane"] += struct.pack("<f", phi)
                phi = struct.unpack("<f", packet["plane"][-4:])[0]
                plane = (
                    (math.cos(phi) - 1) * cw + math.sin(phi) * jw
                    if energy
                    else t.zeros_like(w)
                )
                row = dict(
                    task=task,
                    tensor=name,
                    energy=energy,
                    slope=slope,
                    angle=angle,
                    phi=phi,
                    stats={},
                )
                for family, delta in [
                    ("spectral", spec),
                    ("rotation", rot),
                    ("integer", dint),
                    ("plane", plane),
                ]:
                    row["stats"][family] = stats(d, delta)
                    rounded = (w + delta).bfloat16()
                    row["stats"][family + "_bf16"] = stats(d, rounded.float() - w)
                    if family != "integer":
                        folder = out / (task + "-" + family)
                        folder.mkdir(exist_ok=True)
                        rounded.view(t.uint16).cpu().numpy().tofile(folder / name)
                rows.append(row)
        print(layer, round(time.monotonic() - start, 2), flush=True)
    for task, ss in streams.items():
        for label, params in ss.items():
            header = struct.pack(
                "<4sBBI6s",
                b"WG01",
                list(ss).index(label),
                list(TASKS).index(task),
                1789368711,
                bytes.fromhex(PIN[:12]),
            )
            packet = header + params + hashlib.sha256(header + params).digest()[:16]
            assert len(packet) == 512
            Path(task + "-" + label + ".packet").write_bytes(packet)
    summary = {}
    for task in TASKS:
        sub = [x for x in rows if x["task"] == task]
        energy = sum(x["energy"] for x in sub)
        summary[task] = {}
        for method in sub[0]["stats"]:
            n, dot, err = map(sum, zip(*(r["stats"][method] for r in sub)))
            summary[task][method] = dict(
                improvement=(2 * dot - n) / energy,
                relative_norm=(n / energy) ** 0.5,
                relative_error=(err / energy) ** 0.5,
            )
    print(json.dumps(summary))
    with open("projection.json", "x") as f:
        json.dump(
            dict(
                summary=summary,
                rows=rows,
                seconds=time.monotonic() - start,
                torch=t.__version__,
                device=t.cuda.get_device_name(),
                peak=t.cuda.max_memory_allocated(),
            ),
            f,
            indent=1,
        )


if __name__ == "__main__":
    main()
