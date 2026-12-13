"""A separate comparison, using no Doppler weight writes."""

import struct, zlib, base64, json, hashlib
import numpy as np

cases = json.load(open("deadline.json"))
logs = [json.loads(l) for l in open("d1.jsonl")]
pin = bytes.fromhex(logs[0]["pin"])
assert pin.hex() == "ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17"
h = np.stack(
    [
        np.frombuffer(base64.b64decode(r["h"]), dtype="<f4")
        for r in logs
        if r["type"] == "decision"
    ]
).astype(float)


def encode(fit, y):
    assert fit.shape == (8, 2304)
    contrasts = (fit * y[:, None]).reshape(4, 2, -1).sum(1)
    w = (contrasts / np.linalg.norm(contrasts, axis=1)[:, None]).mean(0)
    chosen = (w >= 0).astype(int)
    bias = fit.mean(0) @ (2 * chosen - 1)
    b = (
        b"RB07"
        + pin[:4]
        + struct.pack("<f", bias)
        + np.packbits(chosen, bitorder="little").tobytes()
    )
    return b + struct.pack("<I", zlib.crc32(b))


def score(packet, x):
    if (
        len(packet) != 304
        or packet[:8] != b"RB07" + pin[:4]
        or zlib.crc32(packet[:-4]) != struct.unpack("<I", packet[-4:])[0]
    ):
        raise ValueError("invalid compact readout")
    bits = np.unpackbits(
        np.frombuffer(packet[12:-4], dtype="u1"), bitorder="little"
    ).astype(float)
    return x @ (2 * bits - 1) - struct.unpack("<f", packet[8:12])[0]


b = encode(h[:8], np.array([1 if x["gold"] == "YES" else -1 for x in cases[:8]]))
try:
    score(b[:42] + bytes([b[42] ^ 1]) + b[43:], h)
except ValueError:
    pass
else:
    raise RuntimeError("accepted corruption")
pred = ["YES" if m > 0 else "NO" for m in score(b, h)]
c = [p == r["gold"] for r, p in zip(cases, pred)]
print(
    json.dumps(
        dict(
            packet=base64.b64encode(b).decode(),
            bytes=len(b),
            fit=sum(c[:8]),
            dev=sum(c[8:24]),
            pairs=sum(c[i] and c[i + 1] for i in range(8, 24, 2)),
            retain=sum(c[24:]),
            answers=pred,
        ),
        indent=2,
    )
)
