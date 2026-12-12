"""Offline verification. Audit the saved decisions and inverse without fitting anything."""

import gzip
import io
import json
from pathlib import Path
import numpy as np
from wire import pack, apply, sha
from judge.score import paired_comparison, LANGUAGES, SEED, RESAMPLES


def read(p):
    return json.loads(Path(p).read_text())


def check():
    raw = gzip.decompress(Path("development.npz.gz").read_bytes())
    assert (
        sha(raw)
        == Path("MECHANISM.sha256")
        .read_text()
        .split("  development.npz")[0]
        .split()[-1]
    )
    with np.load(io.BytesIO(raw)) as data:
        z = data["base"].copy()
    backup = z.tobytes()
    receipts = read("fitted/receipt.json")
    policies = read("fitted/policies.json")
    assert z.argmax(1).tolist() == policies["base"]
    for key, r in receipts.items():
        assert r["cpu_ns"] <= 5_000_000_000 and len(r["candidates"]) == 8
        if key.endswith("adapter"):
            blob = Path("fitted/" + key + ".i16").read_bytes()
            model = np.frombuffer(blob, dtype="<i2").reshape(z.shape)
            assert model.argmax(1).tolist() == policies[key]
        else:
            blob = Path("fitted/" + key + ".rev").read_bytes()
            assert blob == pack(r["ops"]) and len(blob) * 16 <= z.nbytes
            apply(z, blob)
            assert z.argmax(1).tolist() == policies[key]
            apply(z, blob, -1)
            assert z.tobytes() == backup
            hashes = r["undo"]["intermediate_hashes"]
            for i, op in enumerate(r["ops"]):
                apply(z, pack([op]))
                assert sha(z.tobytes()) == hashes[i + 1]
            for i in reversed(range(len(r["ops"]))):
                apply(z, pack(r["ops"][i : i + 1]), -1)
                assert sha(z.tobytes()) == hashes[i]
            assert z.tobytes() == backup
        assert sha(blob) == r["candidates"][r["selected"]]["artifact_hash"]
    report = read("scores/verdict.json")
    rng = np.random.Generator(np.random.PCG64(SEED))
    with np.load("scores/blocks.npz") as count:
        for lang in LANGUAGES:
            a = count[lang].astype("i8")
            n = a.sum((1, 2))
            base = np.array(policies["base"])
            hit = {}
            for arm, p in policies.items():
                pred = np.asarray(p)
                hit[arm] = a[:, np.arange(729), pred].sum(1)
                row = report["scores"][lang][arm]
                assert int(hit[arm].sum()) == row["correct"] and n.sum() == row["total"]
                changed = pred != base
                assert (
                    a[:, np.where(changed)[0], pred[changed]].sum() == row["corrected"]
                )
                assert (
                    a[:, np.where(changed)[0], base[changed]].sum() == row["regressed"]
                )
            draw = rng.integers(0, 32, (RESAMPLES, 32), dtype=np.int64)
            weights = np.zeros_like(draw)
            np.add.at(weights, (np.arange(RESAMPLES)[:, None], draw), 1)
            for spec in ("de", "es"):
                comparisons = (
                    {"base": 100, spec + "_adapter": -50, spec + "_fixed": 25}
                    if lang == spec
                    else {"base": -100}
                )
                for other, gate in comparisons.items():
                    pair = paired_comparison(
                        weights,
                        weights @ n,
                        hit[spec + "_program"],
                        hit[other],
                        int(n.sum()),
                        gate,
                        gate > 0,
                    )
                    assert report["gates"][spec][lang][other] == pair
    assert not report["overall_pass"] and not any(report["program_pass"].values())
    print(
        "Program bytes, inversion, paired decisions and bootstrap gates reproduced. Specialist gate FAILED."
    )


if __name__ == "__main__":
    check()
