"""An anchor recipe regenerates a direction from a restored prefix, never a stored vector."""

import struct
from time import perf_counter
from model import PIN, sha, t, F


def norm(x):
    return x / x.norm().clamp_min(1e-12)


def pack(rows, mode, sign, sites=2):
    # Header includes version, operation, sign, site mask, number and base pin.
    body = struct.pack(
        "<4sBbBB32s", b"AL02", mode, sign, sites, len(rows), bytes.fromhex(PIN)
    )
    for ids, i, target, other in rows:
        vals = [*ids, target, other]
        assert all(0 <= v < 248320 for v in vals) and 0 <= i < len(ids)
        bits = sum(int(v) << (18 * j) for j, v in enumerate(vals))
        body += bytes([len(ids), i]) + bits.to_bytes(
            (18 * len(vals) + 7) // 8, "little"
        )
    assert len(body) <= 480
    return body + bytes.fromhex(sha(body))


def unpack(packet):
    assert len(packet) <= 512 and bytes.fromhex(sha(packet[:-32])) == packet[-32:]
    magic, mode, sign, sites, n, h = struct.unpack_from("<4sBbBB32s", packet)
    assert (
        magic == b"AL02"
        and 0 <= mode <= 3
        and sign in (-1, 0, 1)
        and sites in (1, 2, 3)
        and 1 <= n <= 4
        and h.hex() == PIN
    )
    rows = []
    pos = 40
    for _ in range(n):
        length, i = packet[pos : pos + 2]
        pos += 2
        sz = (18 * (length + 2) + 7) // 8
        word = int.from_bytes(packet[pos : pos + sz], "little")
        vals = [(word >> (18 * j)) & 262143 for j in range(length + 2)]
        rows.append((vals[:-2], i, *vals[-2:]))
        pos += sz
    assert pack(rows, mode, sign, sites) == packet
    return rows, mode, sign, sites


def propose(model, layer, rows, mode, features=None):
    # Keys depend only on earlier layers, gamma and output rows are immutable.
    if features is None:
        features = [model.prefix(ids, layer, True) for ids, *_ in rows]
    inputs = t.stack([norm(k[i]) for (_, i, _, _), (_, k) in zip(rows, features)])
    outputs = t.stack(
        [norm((model.head[y] - model.head[z]) * model.gamma) for _, _, y, z in rows]
    )
    if mode == 1:
        rng = t.Generator().manual_seed(1789368711 + layer)
        outputs = F.normalize(t.randn(outputs.shape, generator=rng))
        inputs = F.normalize(t.randn(inputs.shape, generator=rng))
    if mode == 3:
        # Best rank-one approximation to the support residual map using small QR factors.
        a, r = t.linalg.qr(outputs.T, mode="reduced")
        b, s = t.linalg.qr(inputs.T, mode="reduced")
        u, _, v = t.linalg.svd(r @ s.T, full_matrices=False)
        return norm(a @ u[:, 0])[:, None], norm(b @ v[0])[:, None]
    d = outputs.T @ inputs
    if mode == 2:
        idx = d.abs().flatten().topk(48).indices
        mask = t.zeros_like(d)
        mask.flatten()[idx] = d.flatten()[idx]
        d = mask
    return norm(d)


class Stack:
    def __init__(self, m):
        self.m = m
        self.q = {}
        self.scale = {}
        for i in (22, 23):
            w = m.down(i)
            self.scale[i] = w.abs().amax(1, keepdim=True) / 16384
            assert (self.scale[i] > 0).all()
            self.q[i] = (w / self.scale[i]).round().short()
            self.sync(i)
        self.base = self.hashes()
        self.active = []
        self.log = []

    def sync(self, i):
        self.m.down(i).copy_(self.q[i] * self.scale[i])

    def hashes(self):
        return [
            sha(self.q[i].numpy().tobytes() + self.scale[i].numpy().tobytes())
            for i in (22, 23)
        ]

    def update(self, i, d, sign):
        delta = (d * (0.12 * sign) / self.scale[i]).round().int()
        out = self.q[i].int() + delta
        assert int(out.min()) >= -32768 and int(out.max()) <= 32767
        self.q[i].copy_(out)
        self.sync(i)

    def move(self, new):
        assert all(unpack(p)[1] != 3 for p in new)
        start = perf_counter()
        calls = self.m.calls
        # Strip every old program at layer i before deriving keys at i+1.
        # Rebuild survivors from the clean prefix in descending order.
        states = []
        for packets, order, sg in [(self.active, [22, 23], -1), (new, [23, 22], 1)]:
            for layer in order:
                for packet in packets:
                    rows, mode, sign, sites = unpack(packet)
                    if not sites & (1 << (layer - 22)):
                        continue
                    d = propose(self.m, layer, rows, mode)
                    self.update(layer, d, sign * sg)
                    states.append(
                        dict(
                            layer=layer,
                            step=sg,
                            packet=sha(packet),
                            hashes=self.hashes(),
                        )
                    )
                if sg < 0:
                    assert self.hashes()[layer - 22] == self.base[layer - 22]
        self.active = list(new)
        self.log.append(
            dict(
                steps=states,
                seconds=perf_counter() - start,
                passes=self.m.calls - calls,
                hashes=self.hashes(),
            )
        )
        return self.hashes()


def mechanics(m):
    stack = Stack(m)

    def packet(s, x, y):
        tokens = m.ids(s)
        return pack([(tokens, len(tokens) - 1, m.ids(x)[0], m.ids(y)[0])], 0, 1, 3)

    a = packet("The capital of France is", " Paris", " London")
    b = packet("The opposite of hot is", " cold", " warm")
    hashes = {}
    for label, ps in [
        ("A", [a]),
        ("AB", [a, b]),
        ("AB-A", [b]),
        ("base1", []),
        ("B", [b]),
        ("BA", [b, a]),
        ("BA-B", [a]),
        ("base2", []),
    ]:
        hashes[label] = stack.move(ps)
        print(label, hashes[label][0][:8], hashes[label][1][:8], flush=True)
    assert hashes["A"] == hashes["BA-B"] and hashes["B"] == hashes["AB-A"]
    assert (
        hashes["AB"] == hashes["BA"]
        and hashes["base1"] == hashes["base2"] == stack.base
    )
    for j in [0, 1]:
        assert len({v[j] for v in hashes.values()}) == 4
    return dict(programs=[a.hex(), b.hex()], hashes=hashes, log=stack.log)


if __name__ == "__main__":
    from model import Qwen
    import json, sys

    m = Qwen()
    d = mechanics(m)
    with open(sys.argv[1], "x") as f:
        json.dump(d, f, indent=2)
