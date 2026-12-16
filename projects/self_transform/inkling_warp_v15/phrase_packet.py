"""Keep exactly the useful phrase votes and losslessly encode a packed current-turn adapter."""

from collections import Counter
from hashlib import sha256
import json
import struct
import zlib

from desks import DESKS, HEAD, TAIL, SYS, USER, END, MODEL
from lookup import makebook

MAGIC = struct.Struct("<4sIHHB")
SEED = 151958
NAMES = [a for d in DESKS.values() for a in d.split()]
SCOPES = NAMES + list(DESKS) + [None]


def encode(tables, roles):
    def vote(c):
        role, n = c.most_common(1)[0]
        size = sum(c.values())
        if role is None or n * 2 <= size:
            return bytes([0])
        b = roles.index(role) + 1
        return bytes([b]) if size == 1 else bytes([b | 128, n, size])

    pairs = {}
    for table in tables:
        for (scope, term), values in table.items():
            pairs.setdefault(" ".join(term), {})[SCOPES.index(scope)] = vote(values)
    text = []
    offsets = bytearray()
    codes = bytearray()
    for phrase, row in sorted(pairs.items()):
        if not any(y[0] for y in row.values()):
            continue
        text.append(phrase)
        main = row[38]
        codes.extend(main)
        for scope, val in sorted(row.items()):
            if scope == 38:
                continue
            offsets.append(scope if val == main else 128 + scope)
            if val != main:
                codes.extend(val)
        offsets.append(255)
    return "\0".join(text).encode("utf8") + b"\0\0" + offsets + codes


def decode(data, roles):
    names, fields = data.split(b"\0\0", 1)
    phrases = names.decode("utf8").split("\0")
    *scope_bytes, rest = fields.split(b"\xff", len(phrases))
    votes = iter(rest)

    def readvote():
        key = next(votes)
        if not key:
            return Counter({None: 1})
        count, total = (next(votes), next(votes)) if key & 128 else (1, 1)
        assert 2 * count > total >= count and 1 <= key & 127 <= len(roles)
        return Counter({roles[(key & 127) - 1]: count, None: total - count})

    out = [{}, {}, {}]
    for title, ids in zip(phrases, scope_bytes, strict=True):
        w = tuple(title.split())
        global_count = readvote()
        out[2][None, w] = global_count
        for v in ids:
            position = v & 127
            assert position < 38
            table = out[int(position >= 32)]
            table[SCOPES[position], w] = readvote() if v & 128 else global_count
    assert next(votes, None) is None and encode(out, roles) == data
    return out


def catalog(tr, schema):
    roles = schema.decode().splitlines()[-1].split()
    assert (
        len(roles) == 38
        and schema == ("\n".join(DESKS.values()) + "\n" + " ".join(roles)).encode()
    )
    masks = [
        sorted(
            set(
                roles.index(k)
                for r in tr
                if r["action"] in actions.split()
                for k, v in r["args"]
            )
        )
        for actions in DESKS.values()
    ]
    prompt = json.dumps([HEAD, TAIL, masks], separators=(",", ":")).encode()
    return zlib.compress(
        schema + b"\0" + prompt + b"\0" + encode(makebook(tr), roles), 9
    )


def restore_catalog(data):
    schema, prompt, table = zlib.decompress(data).split(b"\0", 2)
    *spec, fields = schema.decode().splitlines()
    assert spec == list(DESKS.values())
    roles = fields.split()
    head, tail, indices = json.loads(prompt)

    def format_turn(d, text):
        labels = ", ".join(roles[i] for i in indices[list(DESKS).index(d)])
        names = ", ".join(sorted(DESKS[d].split()))
        return (
            SYS
            + head
            + " Actions: "
            + names
            + ". Example fields: "
            + labels
            + "."
            + tail
            + USER
            + text
            + END
            + MODEL
        )

    return schema, decode(table, roles), format_turn


def difference_codes(kind, seed):
    import torch as t
    from pointer_code import KINDS, plans

    shapes, steps = plans(kind)
    bits, phases = KINDS[kind]
    generator = t.Generator().manual_seed(seed)
    mid = 1 << (bits - 1)
    init = t.cat(
        [
            ((mid / 4) * t.randn(n, generator=generator))
            .round()
            .clamp(1 - mid, mid - 1)
            for row in shapes
            for n in row
        ]
    )
    return bits, (init + mid).to(t.int16).numpy(), len(steps) * phases * 4


def assemble(tr, raw, action=11):
    from pointer_code import HEADER, KINDS
    import numpy as np

    assert sha256(raw[:-32]).digest() == raw[-32:]
    magic, num, bits, _, _, size = HEADER.unpack_from(raw)
    assert magic == b"PTR1" and size == 939 and action in (6, 11)
    kind = list(KINDS)[num]
    precision, init, numg = difference_codes(kind, SEED)
    assert bits == precision
    a = HEADER.size
    dictionary = catalog(tr, raw[a : a + size])
    q = raw[a + size : -32 - numg]
    x = np.unpackbits(np.frombuffer(q, dtype="u1"), bitorder="little").reshape(
        len(init), bits
    )
    values = x @ (1 << np.arange(bits))
    residual = ((values - init + (1 << (bits - 1))) % (1 << bits)) - (1 << (bits - 1))
    assert np.max(np.abs(residual)) <= 128
    diff = zlib.compress(residual.astype("i1").tobytes(), 9)
    msg = (
        MAGIC.pack(b"VOT1", SEED, len(dictionary), len(diff), action)
        + raw[:a]
        + dictionary
        + diff
        + raw[-numg - 32 :]
    )
    return msg + sha256(msg).digest()


def recover(packet):
    import numpy as np
    from pointer_code import HEADER, KINDS, unpack

    assert sha256(packet[:-32]).digest() == packet[-32:]
    code, seed, d, n, action = MAGIC.unpack_from(packet)
    assert code == b"VOT1" and action in (6, 11)
    a = MAGIC.size
    header = packet[a : a + HEADER.size]
    kind = list(KINDS)[HEADER.unpack(header)[1]]
    a += len(header)
    schema, book, prompt = restore_catalog(packet[a : a + d])
    bits, init, numg = difference_codes(kind, seed)
    assert len(packet) == a + d + n + numg + 64
    delta = np.frombuffer(zlib.decompress(packet[a + d : a + d + n]), dtype="i1")
    assert delta.shape == init.shape
    values = (init + delta) % (1 << bits)
    q = np.packbits(
        ((values[:, None] >> np.arange(bits)) & 1).astype("u1"), bitorder="little"
    )
    raw = header + schema + q.tobytes() + packet[a + d + n : -32]
    unpack(kind, schema, raw)
    return raw, action, book, prompt


def compare_books(original, short):
    # Compare every observed scope and phrase. Unknown keys are inert in both.
    tested = 0

    def outcome(votes):
        if not votes:
            return None
        role, n = votes.most_common(1)[0]
        total = sum(votes.values())
        return (role, n, total) if role and 2 * n > total else False

    for a, b in zip(original, short, strict=True):
        assert b.keys() <= a.keys()
        for (scope, w), votes in a.items():
            new = outcome(b.get((scope, w)))
            old = outcome(votes)
            # Omitted entries must never enable a fallback to a positive rule.
            if new is None:
                assert old is False and (None, w) not in short[2]
            else:
                assert new == old
            tested += 1
    return tested
