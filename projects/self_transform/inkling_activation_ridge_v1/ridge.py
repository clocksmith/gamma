"""CPU reference for a falsifiable last-projection intervention. No model loader."""

from dataclasses import dataclass
from hashlib import sha256
import struct
import numpy as np

SITE = b"23/self_attn.o_proj.linear.weight"
HEADER = struct.Struct("<4sBBHH32s")  # format, physical layer, count, shape, Q0 digest
ATOM = struct.Struct("<HHh")
LIMIT = 72
MAX_L1 = 2048
DEN = 256


def require(ok, message):
    if not ok:
        raise ValueError(message)


def checked(x):
    x = np.asarray(x, dtype=np.float64)
    require(np.isfinite(x).all(), "nonfinite input")
    return x


def quantize(weights):
    w = np.ascontiguousarray(checked(weights), dtype="<f4")
    require(w.ndim == 2 and 0 < min(w.shape) <= max(w.shape) <= 4096, "shape")
    peak = np.max(abs(w), axis=1)
    scale = np.where(peak == 0, 1, peak / 16384).astype("<f4")
    require(np.isfinite(scale).all() and (scale > 0).all(), "scale")
    return np.rint(w / scale[:, None]).astype("<i2"), scale


def digest(q, scale):
    h = sha256(SITE + struct.pack("<HH", *q.shape))
    h.update(scale)
    h.update(q)
    return h.digest()


def extent(n):
    return 1 << (n - 1).bit_length()


def walsh(x):
    """Unnormalized Sylvester transform on the last axis, zero padded."""
    n = extent(x.shape[-1])
    out = np.zeros((*x.shape[:-1], n), dtype=x.dtype)
    out[..., : x.shape[-1]] = x
    width = 1
    while width < n:
        a, b = out.reshape(-1, 2, width).transpose(1, 0, 2)
        tmp = a.copy()
        a += b
        b[:] = tmp - b
        width *= 2
    return out


def decode(packet, shape, base):
    require(
        isinstance(packet, bytes) and HEADER.size + 32 <= len(packet) <= 512, "length"
    )
    require(sha256(packet[:-32]).digest() == packet[-32:], "checksum")
    magic, layer, n, rows, cols, saved = HEADER.unpack_from(packet)
    require(
        (magic, layer, rows, cols, saved) == (b"AR01", 23, *shape, base),
        "wrong base/site",
    )
    require(n <= LIMIT and len(packet) == HEADER.size + n * ATOM.size + 32, "count")
    atoms = list(ATOM.iter_unpack(packet[HEADER.size : -32]))
    previous = (-1, -1)
    for i, j, value in atoms:
        require(
            previous < (i, j)
            and i < extent(rows)
            and j < extent(cols)
            and value
            and abs(value) <= 32767,
            "atom",
        )
        previous = i, j
    require(sum(abs(v) for _, _, v in atoms) <= DEN * MAX_L1, "amplitude")
    return atoms


def encode(shape, base, atoms):
    body = HEADER.pack(b"AR01", 23, len(atoms), *shape, base)
    body += b"".join(ATOM.pack(*a) for a in atoms)
    packet = body + sha256(body).digest()
    decode(packet, shape, base)
    return packet


def tiles(shape, atoms):
    """Generate integer rows from packet alone. No stored dense delta."""
    m, n = shape
    parity = np.array([1 - 2 * (i.bit_count() % 2) for i in range(4096)], np.int32)
    rows, cols, weights = np.asarray(atoms, np.int32).reshape(-1, 3).T
    right = parity[cols[:, None] & np.arange(n)]
    for start in range(0, m, 32):
        r = slice(start, min(m, start + 32))
        left = parity[np.arange(r.start, r.stop)[:, None] & rows]
        raw = (left * weights) @ right
        # Round the entire packet separately. Subtract that same integer on undo.
        yield r, np.sign(raw) * ((abs(raw) + DEN // 2) // DEN)


class Lattice:
    """Own one Q16 row lattice. Never expose it to the model as writable storage."""

    def __init__(self, weights):
        self.q, self.scale = quantize(weights)
        self.base = digest(self.q, self.scale)
        self.expected = self.base
        self.active = set()

    def check(self):
        require(digest(self.q, self.scale) == self.expected, "unexpected state")

    def weights(self):
        self.check()
        return self.q * self.scale[:, None]

    def switch(self, packet, add):
        self.check()
        atoms = decode(packet, self.q.shape, self.base)
        require(type(add) is bool and (packet in self.active) != add, "membership")
        require(not add or len(self.active) < 2, "stack full")
        # |Q0| <= 16384, at most two packets with |delta| <= 2048 each.
        # Preflight in wide integers even though the bounds already imply safety.
        bound = (sum(abs(v) for _, _, v in atoms) + DEN // 2) // DEN
        require(
            int(self.q.min()) - bound >= -32768 and int(self.q.max()) + bound <= 32767,
            "overflow",
        )
        for r, delta in tiles(self.q.shape, atoms):
            self.q[r] = self.q[r].astype(np.int32) + (delta if add else -delta)
        (self.active.add if add else self.active.remove)(packet)
        self.expected = digest(self.q, self.scale)
        require(self.active or self.expected == self.base, "rollback")
        return self.expected.hex()


def ridge(keys, directions, scale):
    """Return factors L,R of a proposed change L.T @ R in lattice units."""
    keys, directions, scale = map(checked, (keys, directions, scale))
    require(
        keys.ndim == 2
        and directions.shape == (len(keys), len(scale))
        and scale.ndim == 1
        and (scale > 0).all(),
        "dimensions",
    )
    lengths = np.linalg.norm(keys, axis=1, keepdims=True)
    require((lengths > 0).all(), "empty key")
    x = keys / lengths
    y = directions / scale
    norms = np.linalg.norm(y, axis=1, keepdims=True)
    y = np.divide(y, norms, out=np.zeros_like(y), where=norms > 0)
    # Fixed proxy magnitude in lattice units. No layer Jacobian is assumed.
    y *= 8 * np.sqrt(x.shape[1] * y.shape[1])
    left = np.linalg.solve(x @ x.T + 0.1 * np.eye(len(x)), y)
    # Uniform shrink, never clipping or modular arithmetic.
    bound = np.max(np.sum(abs(left), axis=0)) * np.max(abs(x))
    return left * (MAX_L1 / max(MAX_L1, bound)), x


def strongest(scores):
    # Deterministic ties by flat index. Work one row tile at a time.
    best = []
    for start in range(0, len(scores), 32):
        block = abs(scores[start : start + 32]).ravel()
        cutoff = np.partition(block, -LIMIT)[-LIMIT] if len(block) > LIMIT else 0
        idx = np.flatnonzero(block > cutoff)
        if cutoff:
            idx = np.concatenate(
                [idx, np.flatnonzero(block == cutoff)[: LIMIT - len(idx)]]
            )
        for p in idx:
            i, j = divmod(int(p), scores.shape[1])
            best.append((-float(block[p]), start + i, j))
        best = sorted(best)[:LIMIT]
    return [(i, j) for _, i, j in best]


def spectrum(factors):
    left, r = map(walsh, factors)
    return (left.T @ r) / (left.shape[1] * r.shape[1])


def compile_packet(model, scores, slots=None):
    model.check()
    require(not model.active, "fit only at base")
    scores = checked(scores)
    require(scores.shape == tuple(map(extent, model.q.shape)), "spectrum")
    slots = strongest(scores) if slots is None else list(slots)
    require(len(slots) <= LIMIT and len(set(slots)) == len(slots), "slots")
    require(
        all(0 <= i < scores.shape[0] and 0 <= j < scores.shape[1] for i, j in slots),
        "slot",
    )
    values = DEN * np.array([scores[i, j] for i, j in slots])
    values /= max(1.0, np.max(abs(values), initial=0) / 32767)
    values *= (DEN * MAX_L1 - LIMIT / 2) / max(
        DEN * MAX_L1 - LIMIT / 2, sum(abs(values))
    )
    atoms = sorted((i, j, int(v)) for (i, j), v in zip(slots, np.rint(values)) if v)
    return encode(model.q.shape, model.base, atoms)


@dataclass(frozen=True)
class Basis:
    """One-step-lag proposer. Fit today's coefficients before updating tomorrow's slots."""

    slots: tuple = ()

    def advance(self, scores):
        return Basis(tuple(strongest(checked(scores))))

    def payload(self):
        return b"".join(struct.pack("<HH", *s) for s in self.slots)


@dataclass(frozen=True)
class Example:
    prefix: tuple
    target: int


def audit(model, examples, forward, head_row, basis=None):
    """forward(prefix, W) -> (pre-projection key at last prefix token, next logits).
    Each call must start fresh. Audit labels never enter the fitter.
    """
    model.check()
    require(
        not model.active
        and len(examples) == 4
        and len({e.prefix for e in examples}) == 4,
        "four distinct supports at base",
    )
    calls = []

    def observe(e, w, tag):
        require(len(calls) < 8, "forward budget")
        calls.append(tag)
        k, z = map(checked, forward(e.prefix, w))
        require(
            k.shape == (model.q.shape[1],)
            and z.ndim == 1
            and len(z) >= 2
            and 0 <= e.target < len(z),
            "observation",
        )
        return k.copy(), z.copy()

    keys, directions = [], []
    for e in examples[:3]:
        key, z = observe(e, model.weights(), "fit")
        winner = int(z.argmax())
        keys.append(key)
        directions.append(checked(head_row(e.target)) - checked(head_row(winner)))
    factors = ridge(keys, directions, model.scale)
    scores = spectrum(factors)
    packet = compile_packet(model, scores, None if basis is None else basis.slots)
    dense = factors[0].T @ factors[1]
    probe = examples[3]
    rows = {}

    def measure(tag, w):
        _, z = observe(probe, w, tag)
        t = probe.target
        margin = z[t] - np.max(np.delete(z, t))
        rows[tag] = dict(
            winner=int(z.argmax()), margin=float(margin), correct=int(z.argmax()) == t
        )

    measure("base", model.weights())
    measure("float", (model.weights() + dense * model.scale[:, None]).astype("<f4"))
    measure(
        "q16",
        (
            (model.q.astype(np.int32) + np.rint(dense).astype(np.int32))
            * model.scale[:, None]
        ).astype("<f4"),
    )
    atoms = decode(packet, model.q.shape, model.base)
    inverse = encode(model.q.shape, model.base, [(i, j, -v) for i, j, v in atoms])
    for tag, p in [("packet", packet), ("opposite", inverse)]:
        model.switch(p, True)
        try:
            measure(tag, model.weights())
        finally:
            model.switch(p, False)
    model.check()
    return packet, rows, calls, scores
