"""A LoRA as a small file that is written into the stored weights and taken out again exactly.

Each matrix change is cut into its strongest directions. Over all matrices, the directions that hold the most change are kept until
the file is full. A direction is two vectors of small integer codes and one gain. Weights move in whole steps of 2**-23, so
subtracting the same steps restores every bit. Nothing but the file is needed to undo it.

usage: compact.py ADAPTER_FOLDER OUT.stlr --bytes N --bits B [--part PART] [--gate]
"""
import argparse
from hashlib import sha256
from pathlib import Path
import struct

import numpy as np
import torch

GRID = 1 << 23
SITES = ('q_proj.linear', 'k_proj.linear', 'v_proj.linear', 'o_proj.linear', 'relative_position_bias.linear', 'o_proj.gate_proj')
HEAD = struct.Struct('<4sBBH')  # magic, version, bits, matrices
ITEM = struct.Struct('<BBBxHH')  # block, site, directions, outputs, inputs


def directions(a, b):
    """The change b @ a as u * s @ v, strongest first, without forming it."""
    q, r = torch.linalg.qr(b.double())
    p, w = torch.linalg.qr(a.double().T)
    u, s, v = torch.linalg.svd(r @ w.T)
    return q @ u, s, v @ p.T


def codes(x, bits):
    """Integer codes for one vector, with the step that leaves the least error."""
    if bits == 1:
        return torch.where(x >= 0, 1, -1).to(torch.int8)
    top = (1 << bits - 1) - 1
    best = None
    for part in torch.linspace(.3, 1, 29, dtype=torch.float64):
        step = x.abs().max() * part / top
        if step == 0:
            return torch.zeros_like(x, dtype=torch.int8)
        q = (x / step).round().clamp(-top, top)
        fit = (q @ x) ** 2 / (q @ q)  # how much of x this direction can hold once its gain is fitted
        if best is None or fit > best[0]:
            best = fit, q
    return best[1].to(torch.int8)


def squeeze(q, bits):
    if bits == 1:
        return np.packbits(q.numpy() > 0).tobytes()
    low = q.numpy().astype(np.int16) + (1 << bits - 1)
    return np.packbits((low[:, None] >> np.arange(bits)[::-1] & 1).astype(np.uint8)).tobytes()


def spread(raw, n, bits):
    flat = np.unpackbits(np.frombuffer(raw, np.uint8), count=n * bits).reshape(n, bits)
    if bits == 1:
        return torch.from_numpy(flat[:, 0].astype(np.int8) * 2 - 1)
    return torch.from_numpy((flat @ (1 << np.arange(bits)[::-1]) - (1 << bits - 1)).astype(np.int8))


def size(shape, count, bits):
    return ITEM.size + count * (4 + sum((n * bits + 7) // 8 for n in shape))


def choose(strength, shapes, limit, bits):
    """Directions to keep in each matrix: always the one holding the most change a byte, while it fits."""
    kept, room = dict.fromkeys(strength, 0), limit - HEAD.size - 32
    while True:
        offers = []
        for k, s in strength.items():
            if kept[k] < len(s):
                cost = size(shapes[k], kept[k] + 1, bits) - (size(shapes[k], kept[k], bits) if kept[k] else 0)
                if cost <= room:
                    offers.append((float(s[kept[k]]) ** 2 / cost, k, cost))
        if not offers:
            return {k: n for k, n in kept.items() if n}
        _, k, cost = max(offers)
        kept[k] += 1
        room -= cost


def pack(pairs, limit, bits):
    """The file, and the share of the squared change it leaves out."""
    parts = {k: directions(*v) for k, v in pairs.items()}
    shapes = {k: (b.shape[0], a.shape[1]) for k, (a, b) in pairs.items()}
    kept = choose({k: p[1] for k, p in parts.items()}, shapes, limit, bits)
    data, missed = bytearray(HEAD.pack(b'STLR', 1, bits, len(kept))), sum(float((p[1] ** 2).sum()) for k, p in parts.items() if k not in kept)
    for (block, site), n in sorted(kept.items(), key=lambda x: (x[0][0], SITES.index(x[0][1]))):
        u, s, v = parts[block, site]
        left = torch.stack([codes(u[:, i], bits) for i in range(n)])
        right = torch.stack([codes(v[i], bits) for i in range(n)])
        x, y = left.double(), right.double()
        # Gains that fit the whole change best, given the codes.
        normal, target = (x @ x.T) * (y @ y.T), ((x @ u) * (y @ v.T) * s).sum(1)
        gain = torch.linalg.lstsq(normal, target[:, None]).solution[:, 0].float()
        g = gain.double()
        missed += float((s ** 2).sum() - 2 * g @ target + g @ normal @ g)
        data += ITEM.pack(block, SITES.index(site), n, *shapes[block, site])
        for i in range(n):
            data += struct.pack('<f', gain[i]) + squeeze(left[i], bits) + squeeze(right[i], bits)
    total = sum(float((p[1] ** 2).sum()) for p in parts.values())
    return bytes(data) + sha256(data).digest(), missed / total


def unpack(blob):
    """Every matrix as (gains, output codes, input codes)."""
    if sha256(blob[:-32]).digest() != blob[-32:]:
        raise ValueError('damaged file')
    magic, version, bits, count = HEAD.unpack_from(blob)
    if (magic, version) != (b'STLR', 1) or not 1 <= bits <= 8:
        raise ValueError('format')
    at, out = HEAD.size, {}
    for _ in range(count):
        block, site, n, outputs, inputs = ITEM.unpack_from(blob, at)
        at += ITEM.size
        rows = []
        for _ in range(n):
            gain, = struct.unpack_from('<f', blob, at)
            at += 4
            vectors = []
            for length in (outputs, inputs):
                used = (length * bits + 7) // 8
                vectors.append(spread(blob[at:at + used], length, bits))
                at += used
            rows.append((gain, *vectors))
        if (block, SITES[site]) in out:
            raise ValueError('repeated matrix')
        out[block, SITES[site]] = tuple(torch.stack(x) if i else torch.tensor(x, dtype=torch.float64) for i, x in enumerate(zip(*rows)))
    if at != len(blob) - 32:
        raise ValueError('length')
    return out


def fingerprint(layers, keys):
    """A hash of each stored matrix named in keys, from its raw bits, so -0 and +0 differ."""
    return {k: sha256(layers[k[0]][f'self_attn.{k[1]}.weight'].contiguous().view(torch.int32).numpy().tobytes()).hexdigest() for k in keys}


@torch.no_grad()
def write(w, change, sign, rows=256):
    """Move one stored matrix in place. Returns how many weights changed and how many lie off the grid and were left alone."""
    gain, left, right = change
    if w.dtype != torch.float32 or w.shape != (left.shape[1], right.shape[1]):
        raise ValueError('stored weight')
    blocks, moved, off = [], 0, 0
    for lo in range(0, len(w), rows):
        old = w[lo:lo + rows].double() * GRID
        step = ((left[:, lo:lo + rows].double().T * gain * GRID) @ right.double()).round() * sign
        on = (old == old.round()) & (old.abs() < 2 * GRID) & ~((old == 0) & old.signbit())  # a stored -0 would come back as +0
        new = torch.where(on, old + step, old)
        if bool((new[on].abs() >= 2 * GRID).any()):
            raise OverflowError('a weight would leave the exact range')
        blocks.append((new / GRID).float())
        moved, off = moved + int((on & (step != 0)).sum()), off + int((~on).sum())
    for i, new in enumerate(blocks):  # Nothing is written unless the whole matrix fits.
        w[i * rows:(i + 1) * rows] = new
    return moved, off


def apply(layers, edit, sign):
    """Install (+1) or take out (-1) a whole file on the stored weights. If one matrix refuses, the ones already written are put back."""
    moved = off = 0
    written = []
    try:
        for (block, site), change in edit.items():
            w = layers[block][f'self_attn.{site}.weight']
            a, b = write(w, change, sign)
            written.append((w, change))
            moved, off = moved + a, off + b
    except (OverflowError, ValueError, KeyError):
        for w, change in reversed(written):
            write(w, change, -sign)
        raise
    return dict(moved=moved, off_grid=off)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('folder', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--bytes', type=int, required=True)
    p.add_argument('--bits', type=int, required=True)
    p.add_argument('--part', default='all')
    p.add_argument('--gate', action='store_true')
    args = p.parse_args()
    import adapter
    from parts import keep
    pairs = {k: v for k, v in adapter.load(args.folder, SITES if args.gate else SITES[:-1]).items() if keep(args.part)(*k)}
    blob, missed = pack(pairs, args.bytes, args.bits)
    with args.out.open('xb') as file:
        file.write(blob)
    edit = unpack(blob)
    print(dict(file=args.out.name, bytes=len(blob), bits=args.bits, part=args.part, matrices=len(edit), of=len(pairs),
               directions=sum(len(v[0]) for v in edit.values()), change_left_out=round(missed, 4), sha=sha256(blob).hexdigest()))
