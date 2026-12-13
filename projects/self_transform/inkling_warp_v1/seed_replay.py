"""Independent archival LR01 reconstruction without the model or Reploid."""

from hashlib import sha256
import json
from math import sqrt
from pathlib import Path
import struct

SHAPES = {
    "k_proj": (1024, 2304),
    "o_gate_proj": (3072, 2304),
    "o_proj": (2304, 3072),
    "q_proj": (3072, 2304),
    "v_proj": (1024, 2304),
}
PIN = bytes.fromhex("ddc09c8c")
ADAPTERS = {
    "strict-range-string": "11ea4b7da3fc20e348dea00be65d3e0d2f8bfa3ff135d36d80d6d23619349509",
    "tensor-byte-range": "723d55cd6fd306fc7cc7d8e1f90ceab34a809e64bdb4ab2aa82d61e7d82b22ec",
}


def reconstruct(packet):
    if len(packet) != 32 or sha256(packet[:16]).digest()[:16] != packet[16:]:
        raise ValueError("corrupt LR01")
    tag, state, codes, model = struct.unpack("<4sII4s", packet[:16])
    if tag != b"LR01" or not state or model != PIN or codes >> 30:
        raise ValueError("unknown packet or model")
    coefs = [((codes >> (3 * i)) & 7) - 3 for i in range(10)]
    if max(coefs) > 3:
        raise ValueError("invalid coefficient")
    header = {}
    raw = bytearray()
    for layer in range(24):
        for j, (proj, (out, inputs)) in enumerate(SHAPES.items()):
            for kind, shape, scale in [
                ("A", [1, inputs], 1 / sqrt(inputs)),
                ("B", [out, 1], 0.04 * coefs[j * 2 + (layer % 2)]),
            ]:
                start = len(raw)
                for _ in range(max(shape)):
                    state ^= (state << 13) & 0xFFFFFFFF
                    state ^= state >> 17
                    state ^= (state << 5) & 0xFFFFFFFF
                    raw.extend(
                        struct.pack("<f", scale if state & 1 or scale == 0 else -scale)
                    )
                name = f"base_model.model.model.layers.{layer}.self_attn.{proj}.lora_{kind}.weight"
                header[name] = dict(
                    dtype="F32", shape=shape, data_offsets=[start, len(raw)]
                )
    encoded = json.dumps(header, separators=(",", ":")).encode()
    encoded += b" " * (-len(encoded) % 8)
    return struct.pack("<Q", len(encoded)) + encoded + raw


if __name__ == "__main__":
    for task, expected in ADAPTERS.items():
        packet = Path("first", task + "-seed.packet").read_bytes()
        generated = reconstruct(packet)
        digest = sha256(generated).hexdigest()
        if digest != expected:
            raise ValueError("adapter fingerprint mismatch")
        print(task, len(packet), len(generated), digest)
