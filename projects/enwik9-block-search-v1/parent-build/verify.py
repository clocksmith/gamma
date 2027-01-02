"""Check a privately built cmix-max-flex 1.2 compressor without executing it."""
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys

COMP = "74c84a2da9ec01de5ed5e18727cdd7b7228fffbc1012980b43e8ca9c1973ed40"
STUB = "84d98de7014119c89170c54fc657f621a54177a3babc578be4defb0f81b5f548"
PROFILE = "cf248b4aca0a99de6c6b4f1b0918ca802e3dc3b8678c1ec2d17377b38e15bb6d"
ASSETS = ("dictionary/english.hints", "src/readalike_prepr/data/new_article_order", "weights.c11")


def verify(binary, src):
    data = binary.read_bytes()
    if len(data) != 3562246 or sha256(data).hexdigest() != COMP:
        raise ValueError("unexpected compressor")
    if sha256((src/"pgo_data/default.profdata").read_bytes()).hexdigest() != PROFILE:
        raise ValueError("unexpected profile")
    if (src/"comp9.args").read_bytes():
        raise ValueError("expected empty options")
    # Reproduce the two length adjustments for the decoder prefix defined
    # in src/readalike_prepr/self_extract.h. Never write or launch the stub.
    base, payload, _, unpacked, prefix, decoder = struct.unpack_from("<6I", data, 120)
    stub = bytearray(data[:base + decoder])
    struct.pack_into("<II", stub, 124, decoder, prefix)
    if not 0 < prefix < unpacked or len(stub) != 209331 or sha256(stub).hexdigest() != STUB:
        raise ValueError("decoder mismatch")
    lengths = struct.unpack_from("<3I", data, len(data) - 12)
    pos = base + payload
    components = {"packed_program": pos}
    for name, size in zip(ASSETS, lengths):
        if (src/name).read_bytes() != data[pos:pos+size]:
            raise ValueError(name)
        components[name] = size
        pos += size
    if pos + 12 != len(data):
        raise ValueError("unexpected layout")
    components["length_fields"] = 12
    return dict(comp9_bytes=len(data), comp9_sha256=COMP, components=components, options_bytes=0,
                decoder_stub_bytes=len(stub), decoder_stub_sha256=STUB, profile_sha256=PROFILE)


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]), Path(sys.argv[2])), indent=2))
