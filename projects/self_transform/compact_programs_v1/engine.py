"""Wire format and independent edit checker. Native code receives a byte packet."""

from pathlib import Path
import ctypes as c
import hashlib
import json
import struct
import numpy as np

lib = c.CDLL(str(Path("engine.so").resolve()))
mat = np.ctypeslib.ndpointer(
    dtype="<i2", shape=(729, 27), flags=("C_CONTIGUOUS", "WRITEABLE")
)
lib.execute.argtypes = [mat, c.c_char_p, c.c_size_t, c.c_int]
lib.bench.argtypes = [
    mat,
    mat,
    c.c_char_p,
    c.c_size_t,
    c.c_int,
    np.ctypeslib.ndpointer(dtype=np.uint64, flags="C_CONTIGUOUS"),
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pack(ops):
    assert len(ops) <= 48
    data = struct.pack("<4sI", b"REV1", len(ops))
    for r, a, b, k in ops:
        assert (
            0 <= r < 784
            and 0 <= a < 27
            and (0 <= b < 27 or b == 31)
            and a != b
            and 0 < abs(k) <= 256
        )
        data += struct.pack(
            "<I",
            int(r)
            | (int(a) << 10)
            | (int(b) << 15)
            | (int(abs(k)) << 20)
            | (int(k < 0) << 29),
        )
    return data


def apply(w, data, sign=1):
    if lib.execute(w, data, len(data), sign) != 1:
        raise ValueError("rejected edit packet")


def group(r):
    if r == 783:
        return np.arange(729)
    if r >= 756:
        return np.arange((r - 756) * 27, (r - 755) * 27)
    if r >= 729:
        return np.arange(r - 729, 729, 27)
    return np.array([r])


def measure(base, ops):
    data = pack(ops)
    w = base.copy()
    apply(w, data)
    assert np.any(w != base)
    changed = int((w != base).sum())
    peak = int(np.max(np.abs(w.astype("i4") - base)))
    end = sha(w.tobytes())
    # Only the serialized packet and current weights enter the C inverse.
    apply(w, data, -1)
    assert w.tobytes() == base.tobytes()
    # Verification pass only. Hash independent Python forward states, then
    # read the original instructions in reverse order, no saved deltas.
    ref = base.astype("i8")
    hashes = [sha(base.tobytes())]
    for i, (r, a, b, k) in enumerate(ops):
        ref[group(r), a] += k
        if b != 31:
            ref[group(r), b] -= k
        assert ref.min() >= -32768 and ref.max() <= 32767
        apply(w, pack([(r, a, b, k)]))
        assert np.array_equal(ref, w)
        hashes.append(sha(w.tobytes()))
    assert hashes[-1] == end
    for i in reversed(range(len(ops))):
        apply(w, pack(ops[i : i + 1]), -1)
        assert sha(w.tobytes()) == hashes[i]
    assert w.tobytes() == base.tobytes()
    times = np.empty((21001, 4), dtype=np.uint64)
    assert lib.bench(w, np.empty_like(w), data, len(data), len(times), times) == 1
    assert w.tobytes() == base.tobytes()
    # Group 20000 warmed timings into 40 equal samples, preserve short-call averages.
    sample = times[1001:].reshape(40, 500, 4).mean(1)
    return dict(
        program_bytes=len(data),
        full_snapshot_bytes=base.nbytes,
        changed_weights=changed,
        changed_values_bytes=2 * changed,
        peak_logit_change=peak / 256,
        packet_hex=data.hex(),
        intermediate_hashes=hashes,
        exact=True,
        median_ns=dict(
            zip(
                ["apply", "undo", "copy_out", "copy_back"],
                np.median(sample, axis=0).tolist(),
            )
        ),
        timing_groups_ns=sample.tolist(),
    )


def controls(base):
    for direction, z in [(1, 32767), (-1, -32768)]:
        w = base.copy()
        w[31, 5] = z
        saved = w.tobytes()
        bad = [(7, 2, 31, 1), (783, 5, 9, direction)]
        for packet in [pack(bad), pack(bad)[:-2], pack(bad)[:12] + b"\xff" * 4]:
            try:
                apply(w, packet)
            except ValueError:
                pass
            else:
                raise AssertionError("accepted invalid edit")
            assert saved == w.tobytes()
    return 6


def mechanical(base):
    # Repeated locations, both signs, overlapping blocks and both types.
    ops = [(783, 1, 2, 8), (729, 2, 31, -12), (756, 2, 1, 20), (0, 1, 2, -8)]
    for j in range(44):
        ops.append(
            (
                int(j * 29 % 784),
                j % 27,
                31 if j % 2 else (j + 3) % 27,
                (-1) ** j * (1 + j * 17 % 256),
            )
        )
    result = measure(base, ops)
    rng = np.random.default_rng(251)
    checked = 0
    for _ in range(128):
        seq = []
        for j in range(48):
            a, b = map(int, rng.choice(27, size=2, replace=False))
            seq.append(
                (
                    int(rng.integers(784)),
                    a,
                    b if j % 2 else 31,
                    int(rng.choice([-1, 1]) * rng.integers(1, 257)),
                )
            )
        w = base.copy()
        packet = pack(seq)
        apply(w, packet)
        apply(w, packet, -1)
        assert w.tobytes() == base.tobytes()
        checked += 1
    result.update(random_roundtrips=checked, negative_controls=controls(base))
    assert result["program_bytes"] * 16 <= base.nbytes
    return result


if __name__ == "__main__":
    data = np.load("development.npz")
    w = data["base"]
    result = mechanical(w)
    val = {
        lang: float(data[lang + "_val"][np.arange(729), w.argmax(1)].sum() / 24576)
        for lang in ["de", "es", "en"]
    }
    assert all(0.15 < val[lang] < 0.75 for lang in ["de", "es"])
    result["validation_accuracy"] = val
    with open("mechanism.json", "x") as f:
        json.dump(result, f, indent=2)
    print(val, result["median_ns"], result["program_bytes"], w.nbytes)
