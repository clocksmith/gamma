"""Fresh decoder. Uses original matrices and packets only, never reads the LoRA."""

import math, struct, time, json
from pathlib import Path
from project import manifest, read, digest, NAMES, TASKS, PIN, pair, t


def signs(seed):
    while True:
        seed ^= (seed << 13) & 0xFFFFFFFF
        seed ^= seed >> 17
        seed ^= (seed << 5) & 0xFFFFFFFF
        yield 1 if seed & 1 else -1


def decode(m, task, family):
    suffix = family if family != "plane" else "plane-v2"
    p = Path(f"{task}-{suffix}.packet").read_bytes()
    assert len(p) == 512 and bytes.fromhex(digest(p[:496]))[:16] == p[496:]
    version, kind, idx, seed, rest = struct.unpack_from("<4sBBI6s", p)
    assert idx == list(TASKS).index(task) and kind == [
        "spectral",
        "rotation",
        "plane",
    ].index(family)
    if family == "plane":
        assert version == b"WG02" and rest[4:] == bytes.fromhex(PIN[:4])
        codes = int.from_bytes(rest[:4], "little")
        rng = signs(seed)
    else:
        assert version == b"WG01" and rest == bytes.fromhex(PIN[:12])
    hashes = {}
    for l in range(24):
        for j, proj in enumerate(NAMES):
            site = "o_proj.gate_proj" if proj == "o_gate_proj" else proj + ".linear"
            name = f"model.layers.{l}.self_attn.{site}.weight"
            w = read(m, name, t.bfloat16).float()
            offset = 16 + 4 * (5 * l + j)
            angle = struct.unpack_from("<f", p, offset)[0]
            if kind == 0:
                alpha, beta = struct.unpack_from("<ee", p, offset)
                cubic = (w @ w.T) @ w if len(w) < w.shape[1] else w @ (w.T @ w)
                delta = alpha * w + beta * cubic
            elif kind == 1:
                delta = (math.cos(angle) - 1) * w + math.sin(angle) * pair(w)
            else:
                n, k = w.shape
                c = (((codes >> (3 * (2 * j + l % 2))) & 7) - 3) * 0.04
                a = t.tensor(
                    [[next(rng) / math.sqrt(k) for _ in range(k)]], device="cuda"
                )
                b = t.tensor([c * next(rng) for _ in range(n)], device="cuda")
                if c:
                    u = t.nn.functional.normalize(b, dim=0)
                    v = (w @ a.T)[:, 0]
                    v = t.nn.functional.normalize(v - u * (u @ v), dim=0)
                    x, y = u @ w, v @ w
                    cw = t.outer(u, x) + t.outer(v, y)
                    jw = t.outer(u, y) - t.outer(v, x)
                    delta = (math.cos(angle) - 1) * cw + math.sin(angle) * jw
                else:
                    assert angle == 0
                    delta = t.zeros_like(w)
            hashes[name] = digest((w + delta).bfloat16().view(t.uint16).cpu().numpy())
    return hashes


if __name__ == "__main__":
    m = manifest()
    for task in TASKS:
        for f in ["spectral", "rotation", "plane"]:
            start = time.monotonic()
            hashes = decode(m, task, f)
            elapsed = time.monotonic() - start
            assert len(hashes) == 120
            # Original compiled data used only as the comparison oracle.
            for name, h in hashes.items():
                assert (
                    digest((Path("compiled") / (task + "-" + f) / name).read_bytes())
                    == h
                ), name
            print(
                json.dumps(dict(task=task, family=f, seconds=elapsed, hashes=hashes)),
                flush=True,
            )
