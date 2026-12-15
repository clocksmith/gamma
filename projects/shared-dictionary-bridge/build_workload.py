#!/usr/bin/env python3
"""Materialize the six three.js Storage files (A08) and freeze a deterministic
disjoint train/held-out selective-read workload BEFORE any dictionary fitting.
"""
from __future__ import annotations

import hashlib
import json
import random
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
GAMMA = HERE.parent.parent
TARBALL = GAMMA / "docs/papers/bits-sixbit-capacity-and-certificates/arxiv-submission.tar.gz"
RAW_DIR = HERE / "raw_a08"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main() -> None:
    with tarfile.open(TARBALL, "r:gz") as tf:
        a08 = json.loads(tf.extractfile("./anc/a08.json").read().decode("utf-8"))["corpora"]["A08"]
        a08_72 = json.loads(tf.extractfile("./anc/a08-72.json").read().decode("utf-8"))["dictionary"]

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    files_meta = []
    for i, (fmeta, text) in enumerate(zip(a08["files"], a08["programs"])):
        raw = text.encode("utf-8")
        digest = sha256_bytes(raw)
        assert digest == fmeta["sha256"], f"SHA mismatch on {fmeta['path']}"
        assert len(raw) == fmeta["bytes"], f"Byte mismatch on {fmeta['path']}"
        fname = f"file_{i}_{Path(fmeta['path']).name}"
        (RAW_DIR / fname).write_bytes(raw)
        files_meta.append({
            "index": i,
            "local_name": fname,
            "orig_path": fmeta["path"],
            "bytes": len(raw),
            "sha256": digest,
        })

    # Save exact frozen Min-Exact (72) witness alongside raw files
    (HERE / "min_exact_72.dict.json").write_text(json.dumps(a08_72, indent=2) + "\n", encoding="utf-8")

    # Build strictly disjoint candidate slice pools per file:
    # Step 64 B across each file; even slot indices -> train pool, odd slot indices -> held-out pool.
    # For each slot, include 128 B and 256 B reads clamped to file length.
    train_pool: list[list[tuple[int, int, int]]] = [[] for _ in files_meta]
    heldout_pool: list[list[tuple[int, int, int]]] = [[] for _ in files_meta]
    for fm in files_meta:
        fi = fm["index"]
        n = fm["bytes"]
        slot = 0
        pos = 0
        while pos + 64 <= n:
            for length in (128, 256):
                end = min(n, pos + length)
                if end - pos >= 64:
                    q = (fi, pos, end)
                    if slot % 2 == 0:
                        train_pool[fi].append(q)
                    else:
                        heldout_pool[fi].append(q)
            pos += 64
            slot += 1

    # Verify strict query disjointness between train and held-out
    train_set = {q for pool in train_pool for q in pool}
    heldout_set = {q for pool in heldout_pool for q in pool}
    assert train_set.isdisjoint(heldout_set), "Train and held-out slice sets must be disjoint"

    rng = random.Random(20261214)

    def make_sessions(pools, spec: list[tuple[int, int, str]]) -> list[dict]:
        sessions = []
        sid = 0
        n_files = len(pools)
        for k_min, k_max, label_count in spec:
            count, bucket = int(label_count.split(":")[0]), label_count.split(":")[1]
            for _ in range(count):
                k = rng.randint(k_min, k_max)
                chosen_files = sorted(rng.sample(range(n_files), k))
                reads = []
                for fi in chosen_files:
                    fi_, s, e = rng.choice(pools[fi])
                    reads.append({"file": fi_, "start": s, "end": e})
                sessions.append({
                    "id": f"{bucket}_{sid:03d}",
                    "bucket": bucket,
                    "k": k,
                    "reads": reads,
                })
                sid += 1
        return sessions

    train_sessions = make_sessions(train_pool, [
        (1, 1, "20:k1"),
        (2, 2, "20:k2"),
        (4, 4, "20:k4"),
    ])
    heldout_sessions = make_sessions(heldout_pool, [
        (1, 1, "40:k1"),
        (2, 2, "40:k2"),
        (4, 6, "40:k4_6"),
    ])

    workload = {
        "schema": "sdb1.bridge_workload.v1",
        "seed": 20261214,
        "corpus": "A08_threejs_storage",
        "rule": "W2_cap160",
        "files": files_meta,
        "train_sessions": train_sessions,
        "heldout_sessions": heldout_sessions,
    }
    wf = HERE / "workload_freeze.json"
    wf.write_text(json.dumps(workload, indent=2) + "\n", encoding="utf-8")

    # Write pre-fit freeze checksums
    freeze_files = [
        "PROTOCOL-BRIDGE.md",
        "build_workload.py",
        "min_exact_72.dict.json",
        "workload_freeze.json",
    ] + [f"raw_a08/{fm['local_name']}" for fm in files_meta]
    lines = [f"{sha256_bytes((HERE / rel).read_bytes())}  {rel}" for rel in freeze_files]
    (HERE / "SHA256SUMS-BRIDGE-FREEZE").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Froze {len(files_meta)} raw files, {len(train_sessions)} train sessions, {len(heldout_sessions)} held-out sessions.")
    print(f"workload_freeze.json sha256={sha256_bytes(wf.read_bytes())}")


if __name__ == "__main__":
    main()
