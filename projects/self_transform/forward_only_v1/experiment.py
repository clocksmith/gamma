"""Zero-backprop replay. Only the old data readers and stream constructor are reused."""

import os

for key in (
    "OPENBLAS_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "MKL_NUM_THREADS",
    "OMP_NUM_THREADS",
):
    os.environ[key] = "1"
import ctypes as c
import hashlib, io, json, sys, zipfile, time, platform
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.stats import binomtest, spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lattice_subspace_v1"))
from lattice_subspace_mve import data, episode

NAMES = ["B1", "B4a", "B2", "B3", "C"]
BASE = "d5b2691e3f1a37a1bd30108b44f4f36bbbd95e261c60a1d63f6e764ccbc02ce0"
ARCHIVE = "c00b803081a5c797cd5e4b83700a9810b38d53d9d84e01917e090e1fdbc81031"
Bank = c.c_int8 * 3594


class Result(c.Structure):
    _fields_ = [(k, c.c_double) for k in ("query", "proxy", "chosen")] + [
        (k, c.c_int) for k in ("correct", "calls", "undo", "outer", "query_calls")
    ]


def sha(buf):
    return hashlib.sha256(buf).hexdigest()


def lib(path):
    handle = c.CDLL(str(Path(path).resolve()))
    handle.initialize.argtypes = [c.POINTER(Bank), c.c_uint32]
    handle.initialize.restype = None
    handle.play.argtypes = (
        [c.c_void_p, c.POINTER(Bank), c.c_int, c.c_uint32]
        + [c.c_void_p] * 4
        + [c.POINTER(Result)]
    )
    handle.play.restype = None
    return handle


def pack(support, query):
    args = []
    for (x, y), size in zip([support, query], [18, 24]):
        assert (
            x.shape == (size, 561)
            and y.shape == (size,)
            and y.min() >= 0
            and y.max() < 6
        )
        args.extend([np.ascontiguousarray(x.T, "f4"), np.ascontiguousarray(y, "i4")])
    return args


def evaluate(api, model, bank, arm, seed, arrays):
    r = Result()
    before = sha(bank) if bank is not None else None
    api.play(
        model.ctypes.data,
        bank,
        NAMES.index(arm),
        seed,
        *[x.ctypes.data for x in arrays],
        c.byref(r),
    )
    assert r.calls == 16 and r.query_calls == 1 and r.outer == (6 if arm == "C" else 0)
    assert sha(model) == BASE
    if bank is not None and arm != "C":
        assert before == sha(bank)
    return {k: getattr(r, k) for k, _ in r._fields_}


def summarize(streams):
    assert len(streams) == 24 and all(
        len(s["post"]) == 24 and len(s["prefix"]) == 16 for s in streams
    )
    rows = [r for s in streams for r in s["post"]]
    arms = {}
    p = []

    def meanloss(k):
        return np.array([np.mean([r[k]["query"] for r in s["post"]]) for s in streams])

    live = meanloss("C")
    for k in NAMES:
        losses = meanloss(k)
        wins = int(sum(losses > live))
        non = int(sum(losses != live))
        if k != "C":
            p.append(
                (
                    float(binomtest(wins, non, alternative="greater").pvalue)
                    if non
                    else 1.0,
                    k,
                )
            )
        arms[k] = dict(
            loss=float(losses.mean()),
            correct=sum(r[k]["correct"] for r in rows),
            accuracy=sum(r[k]["correct"] for r in rows) / (len(rows) * 24),
            C_relative_gain=float(1 - live.mean() / losses.mean()),
            C_wins=wins,
            non_ties=non,
            calls=sum(r[k]["calls"] for r in rows),
            query_calls=sum(r[k]["query_calls"] for r in rows),
        )
    prev = 0
    for i, (val, k) in enumerate(sorted(p)):
        prev = max(prev, min(1.0, (len(p) - i) * val))
        arms[k]["holm"] = prev
    episode_rows = [r["C"] for s in streams for r in s["prefix"]] + [
        r[k] for r in rows for k in NAMES
    ]
    assert all(
        r["calls"] == 16 and r["query_calls"] == 1 and r["undo"] in (16, 17)
        for r in episode_rows
    )
    assert all(s["fork_before"] == s["frozen_after"] for s in streams)
    assert all(r["same_base"] for r in rows)
    gain = [r["B3"]["query"] - r["C"]["query"] for r in rows]
    proxy = [r["C"]["proxy"] for r in rows]
    rho = spearmanr(proxy, gain).statistic
    passed = (
        all(
            arms[k]["C_relative_gain"] >= 0.03 and arms[k]["holm"] < 0.025 for _, k in p
        )
        and c.sizeof(Bank) * 5 < 18232
    )
    return dict(
        arms=arms,
        dictionary=c.sizeof(Bank),
        model=18232,
        episodes_checked=len(episode_rows),
        support_calls=sum(r["calls"] for r in episode_rows),
        query_calls=sum(r["query_calls"] for r in episode_rows),
        proxy_vs_frozen_advantage_rho=float(rho) if np.isfinite(rho) else None,
        passed=bool(passed),
    )


def save(p, obj):
    with p.open("x") as f:
        json.dump(obj, f, indent=1, allow_nan=False)
        f.write("\n")


def main(path, dest, library):
    dest.mkdir()
    started = time.monotonic()
    print(
        "[run-contract] run_name=forward_only pairs_input_spec=PROTOCOL.md resume_from=base.q16 resume_stage=none decode=greedy eval_dataset_paths=HAR/train device=cpu schedule=A_then_B runtime_mode=cpu"
    )
    api = lib(library)
    model = np.fromfile("base.q16", "u1")
    assert sha(model) == BASE and model.nbytes == 18232 and sys.byteorder == "little"
    src = path.read_bytes()
    assert sha(src) == ARCHIVE
    with (
        zipfile.ZipFile(io.BytesIO(src)) as outer,
        zipfile.ZipFile(io.BytesIO(outer.read("UCI HAR Dataset.zip"))) as z,
    ):
        raw, y, s = data(z)
    ids = np.unique(s)
    prepared = time.monotonic()
    streams = []
    times = {k: 0 for k in NAMES}
    prefix_s = 0.0
    for seed in range(24):
        rng = np.random.default_rng(97000 + seed)
        bank = Bank()
        api.initialize(bank, 2012 + seed)
        prefix = []
        for i in range(16):
            arrays = pack(*episode(raw, y, s, ids[7 + i % 8], rng))
            st = time.process_time_ns()
            result = evaluate(api, model, bank, "C", seed * 1000 + i, arrays)
            prefix_s += (time.process_time_ns() - st) / 1e9
            prefix.append(dict(C=result))
        fixed = Bank()
        api.initialize(fixed, 2012 + seed)
        fork = Bank.from_buffer_copy(bank)
        forkhash = sha(bank)
        assert forkhash == sha(fork)
        axis = rng.standard_normal(3)
        angle = rng.uniform(35, 60)
        turn = Rotation.from_rotvec(
            axis / np.linalg.norm(axis) * np.deg2rad(angle)
        ).as_matrix()
        post = []
        for i in range(24):
            person = int(ids[15 + (i + seed) % 6])
            arrays = pack(*episode(raw, y, s, person, rng, turn))
            row = dict(person=person, number=i + 17)
            for j in range(5):
                name = NAMES[(i + seed + j) % 5]
                use = {"B2": fixed, "B3": fork, "C": bank}.get(name)
                st = time.process_time_ns()
                row[name] = evaluate(
                    api, model, use, name, seed * 1000 + 16 + i, arrays
                )
                times[name] += (time.process_time_ns() - st) / 1e9
            row["same_base"] = sha(model) == BASE
            post.append(row)
        streams.append(
            dict(
                seed=seed,
                angle=angle,
                prefix=prefix,
                post=post,
                fork_before=forkhash,
                frozen_after=sha(fork),
                live_after=sha(bank),
            )
        )
    done = time.monotonic()
    report = summarize(streams)
    save(dest / "streams.json", streams)
    save(dest / "result.json", report)
    save(
        dest / "run.json",
        dict(
            prep_s=prepared - started,
            screen_s=done - prepared,
            total_s=time.monotonic() - started,
            prefix_cpu_s=prefix_s,
            post_cpu_s=times,
            platform=platform.platform(),
            python=platform.python_version(),
            numpy=np.__version__,
            base_sha256=sha(model),
            archive=ARCHIVE,
            cloud_usd=0,
        ),
    )
    print(json.dumps(report))


if __name__ == "__main__":
    if not __debug__:
        raise ValueError()
    main(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
