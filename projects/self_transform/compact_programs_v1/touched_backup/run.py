"""Time frozen packets only. Usage: python3 -B run.py NEW_OUTPUT.json"""

import ctypes as ct
import gzip, hashlib, io, json, platform, struct, subprocess, sys, tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent
METHODS = ["reverse", "row", "cell", "full", "build_row", "build_cell"]
COLUMNS = METHODS + ["mid_" + m for m in METHODS[:4]]


def sha(w):
    return hashlib.sha256(w.tobytes()).hexdigest()


def expected(w, src):
    packet = bytes.fromhex(src["packet_hex"])
    assert struct.unpack("<4sI", packet[:8]) == (b"REV1", 48)
    w = w.copy()
    before = w.copy()
    steps = src["intermediate_hashes"]
    assert sha(w) == steps[0]
    cells = set()
    for i, z in enumerate(struct.unpack("<48I", packet[8:]), 1):
        r, a, b = z & 1023, z >> 10 & 31, z >> 15 & 31
        k = (z >> 20 & 511) * (-1 if z >> 29 & 1 else 1)
        for j in range(729):
            if r in (j, 729 + j % 27, 756 + j // 27, 783):
                for col, delta in ((a, k), (b, -k)):
                    if col != 31:
                        w[j, col] = int(w[j, col]) + delta
                        cells.add(j * 27 + col)
        assert sha(w) == steps[i]
        if i == 24:
            mid = w.copy()
    assert np.count_nonzero(w != before) == src["changed_weights"]
    return packet, mid, w, sorted(set(c // 27 for c in cells)), sorted(cells)


def test(lib, base, src):
    packet, mid, end, rows, cells = expected(base, src)
    w = base.copy()
    buf = []
    ids = []
    account = {}
    for k, m in enumerate(METHODS):
        loc = [[], rows, cells, [], rows, cells][k]
        values = [0, len(rows) * 54, len(cells) * 2, base.nbytes][k if k < 4 else k - 3]
        if k == 1 and len(rows) == 729:
            loc = []
        bitmap = [0, 0, 0, 0, 92, 2461][k]
        space = max(values, bitmap + (bitmap % 2))
        buf.append(np.empty(space // 2, dtype=np.int16))
        ids.append(np.array([len(loc), *loc] if loc else [], dtype=np.uint16))
        if k >= 4:
            ids[-1].fill(0)
        account[m] = dict(
            forward_packet=200,
            location_bytes=ids[-1].nbytes,
            saved_bytes=values,
            planning_bitmap=bitmap,
            extra_scratch_after_reuse=space - values,
            peak_payload=200 + ids[-1].nbytes + space,
        )
    samples = np.empty((21001, 10), dtype=np.uint64)
    ptr = ct.c_void_p

    def pointers(arr):
        return (ptr * 6)(*[a.ctypes.data if a.size else None for a in arr])

    assert (
        lib.compare(
            *[ptr(a.ctypes.data) for a in (w, base, mid, end)],
            packet,
            pointers(buf),
            pointers(ids),
            ptr(samples.ctypes.data),
        )
        == 1
    )
    assert sha(w) == sha(base)
    for k, loc in ((4, rows), (5, cells)):
        assert ids[k].tolist() == [len(loc), *loc]
        assert np.array_equal(
            buf[k][: len(loc) * (27 if k == 4 else 1)],
            (base[loc] if k == 4 else base.ravel()[loc]).ravel(),
        )
    groups = samples[1001:].reshape(40, 500, 10).mean(1)
    return dict(
        packet_sha256=hashlib.sha256(packet).hexdigest(),
        rows=len(rows),
        cells=len(cells),
        bytes=account,
        verified_states=49,
        cycles_per_method=len(samples),
        median_ns=dict(zip(COLUMNS, np.median(groups, 0).tolist())),
        groups_ns=dict(zip(COLUMNS, groups.T.tolist())),
    )


def main():
    if not __debug__:
        raise ValueError("Checks must be enabled")
    subprocess.run(
        ["shasum", "-a", "256", "-c", "RECEIPT.sha256"],
        cwd=OLD,
        stdout=subprocess.DEVNULL,
        check=True,
    )
    base = np.load(
        io.BytesIO(gzip.decompress((OLD / "development.npz.gz").read_bytes()))
    )["base"].copy()
    src = json.loads((OLD / "fitted/receipt.json").read_text())
    for name in ["program", "fixed"]:
        assert (
            (OLD / f"fitted/de_{name}.rev").read_bytes()
            == (OLD / f"fitted/es_{name}.rev").read_bytes()
            == bytes.fromhex(src["de_" + name]["undo"]["packet_hex"])
        )
    with tempfile.TemporaryDirectory() as temp:
        d = Path(temp)
        flags = "-O3 -std=c11 -D_POSIX_C_SOURCE=200809L -Wall -Wextra -Werror -fPIC -fstack-usage".split()
        subprocess.run(
            ["cc", *flags, "-c", "bench.c", "-o", d / "test.o"], cwd=ROOT, check=True
        )
        subprocess.run(["cc", "-shared", d / "test.o", "-o", d / "test.so"], check=True)
        lib = ct.CDLL(str(d / "test.so"))
        res = dict(
            platform=platform.platform(),
            python=platform.python_version(),
            numpy=np.__version__,
            compiler=subprocess.check_output(
                ["cc", "--version"], text=True
            ).splitlines()[0],
            flags=flags,
            stack=(d / "test.su").read_text().splitlines(),
            source={
                p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest()
                for p in ["bench.c", "run.py", "../engine.c", "../RECEIPT.sha256"]
            },
        )
        print(
            "[run-contract] run_name=touched_backup pairs_input_spec=REV1 resume_from=none resume_stage=none decode=greedy eval_dataset_paths=development.npz.gz device=cpu schedule=A_then_B runtime_mode=cpu"
        )
        for name, receipt in [
            ("selected", src["de_program"]["undo"]),
            ("fixed", src["de_fixed"]["undo"]),
            ("stress", json.loads((OLD / "mechanism.json").read_text())),
        ]:
            res[name] = test(lib, base, receipt)
            print(name, res[name]["rows"], res[name]["cells"], res[name]["median_ns"])
    with open(sys.argv[1], "x") as f:
        json.dump(res, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
