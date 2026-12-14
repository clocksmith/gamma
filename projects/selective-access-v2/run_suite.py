"""Run SR02 selective-access evaluation on either the Python dev corpus or the frozen three.js holdout.

Measures:
  - Full archive storage across 256, 1024, 4096 B blocks + 8192 B zstd floor + direct raw control.
  - Multi-read warm amortization at k = 1, 2, 5, 10 reads (exact ordered pairs for k=2;
    all cyclic rotations + 36 deterministic seeded random permutations per group for k=5, 10).
  - Both diff-hunk and 64-byte workloads.
  - Disjoint later-hunk crossover evaluation under the frozen `total_blocks >= 6` rule (plus `>= 7`).
"""

from __future__ import annotations

import base64
import csv
import difflib
import hashlib
import io
import json
import random
import sys
import tarfile
import urllib.request
from collections import Counter, defaultdict
from itertools import combinations, permutations, product
from pathlib import Path
from statistics import mean
import zstandard as zstd

from reader import Reader
from writer import encode

DEV_PACKAGES = [
    ("pytest", "8.3.5", "8.4.0"),
    ("Django", "5.1", "5.2"),
    ("Sphinx", "7.4.7", "8.0.2"),
]

PRIMARY_ARMS = [
    ("raw", 0),
    ("zstd", 0),
    ("trained-256", 0),
    ("trained-512", 0),
    ("trained-1024", 0),
    ("flat", 256),
    ("global", 256),
    ("local", 256),
    ("core", 256),
    ("sr02-core-local-nolz", 256),
    ("sr02-core-local", 256),
    ("sr02-core", 256),
]

THREEJS_VERSIONS = ("0.185.0", "0.186.0")
THREEJS_FALLBACK_OLD = "0.184.0"


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def fetch_pypi_tar(name: str, version: str, cache_dir: Path, pins: dict) -> dict[str, bytes]:
    key = f"{name}-{version}.tar.gz"
    pin = pins[key]
    fp = cache_dir / key
    if fp.exists():
        raw = fp.read_bytes()
    else:
        with urllib.request.urlopen(pin["url"], timeout=60) as resp:
            raw = resp.read()
        fp.write_bytes(raw)
    if sha256_hex(raw) != pin["sha256"]:
        raise ValueError(f"sha256 mismatch for {key}")
    files: dict[str, bytes] = {}
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        for m in tar:
            if m.isfile() and m.name.endswith((".py", ".rst")):
                rel = m.name.split("/", 1)[1]
                files[rel] = tar.extractfile(m).read()
    return files


def fetch_npm_tar(pkg: str, version: str, cache_dir: Path) -> tuple[dict[str, bytes], dict]:
    key = f"{pkg}-{version}.tgz"
    fp = cache_dir / key
    meta_fp = cache_dir / f"{pkg}-{version}.meta.json"
    if fp.exists() and meta_fp.exists():
        raw = fp.read_bytes()
        pin = json.loads(meta_fp.read_text())
    else:
        with urllib.request.urlopen(f"https://registry.npmjs.org/{pkg}/{version}", timeout=30) as resp:
            meta = json.load(resp)
        dist = meta["dist"]
        with urllib.request.urlopen(dist["tarball"], timeout=90) as resp:
            raw = resp.read()
        algo, b64 = dist["integrity"].split("-", 1)
        if algo != "sha512" or hashlib.sha512(raw).digest() != base64.b64decode(b64):
            raise ValueError(f"npm integrity mismatch for {pkg}@{version}")
        pin = {
            "pkg": pkg,
            "version": version,
            "url": dist["tarball"],
            "integrity": dist["integrity"],
            "sha256": sha256_hex(raw),
        }
        fp.write_bytes(raw)
        meta_fp.write_text(json.dumps(pin, indent=2) + "\n")
    if sha256_hex(raw) != pin["sha256"]:
        raise ValueError(f"cached sha256 mismatch for {key}")
    files: dict[str, bytes] = {}
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        for m in tar:
            if not m.isfile():
                continue
            rel = m.name.split("/", 1)[1] if "/" in m.name else m.name
            if not rel.startswith("src/") or not rel.endswith(".js"):
                continue
            files[rel] = tar.extractfile(m).read()
    return files, pin


def extract_diff_hunks(old_bytes: bytes, new_bytes: bytes) -> list[tuple[int, int]]:
    lines_old = old_bytes.splitlines(keepends=True)
    lines_new = new_bytes.splitlines(keepends=True)
    diff = difflib.SequenceMatcher(None, lines_old, lines_new)
    hunks: list[tuple[int, int]] = []
    for h in diff.get_grouped_opcodes(3):
        s = sum(map(len, lines_new[: h[0][3]]))
        e = sum(map(len, lines_new[: h[-1][4]]))
        if s < e:
            hunks.append((s, e))
    return hunks


def build_dev_groups(cache_dir: Path) -> tuple[dict, dict]:
    pins_path = Path(__file__).resolve().parents[1] / "selective-access/sources.json"
    pins = json.loads(pins_path.read_text())
    groups = {}
    for pkg, old_v, new_v in DEV_PACKAGES:
        old_f = fetch_pypi_tar(pkg, old_v, cache_dir, pins)
        new_f = fetch_pypi_tar(pkg, new_v, cache_dir, pins)
        chosen = {}
        order = []
        for rel in sorted(old_f.keys() & new_f.keys(), key=lambda p: sha256_hex(p.encode())):
            data = new_f[rel]
            if not (512 <= len(data) <= 8192) or old_f[rel] == data:
                continue
            try:
                data.decode("utf-8")
            except UnicodeDecodeError:
                continue
            hunks = extract_diff_hunks(old_f[rel], data)
            if not hunks:
                continue
            s0, e0 = hunks[0]
            later = [(s, e) for s, e in hunks[1:] if s // 256 > (e0 - 1) // 256]
            chosen[rel] = {"data": data, "start": s0, "end": e0, "later": later}
            order.append(rel)
            if len(order) == 12:
                break
        groups[pkg] = {"order": order, "files": chosen}
    return groups, {"source": "pypi-dev", "pins": pins}


def build_threejs_holdout(cache_dir: Path) -> tuple[dict, dict]:
    """Deterministic cross-language three.js holdout: 3 disjoint 12-file groups (36 files)
    from changed src/*.js files between consecutive npm three releases."""
    old_v, new_v = THREEJS_VERSIONS
    old_f, pin_old = fetch_npm_tar("three", old_v, cache_dir)
    new_f, pin_new = fetch_npm_tar("three", new_v, cache_dir)

    def collect_candidates(of: dict[str, bytes], nf: dict[str, bytes]) -> list[tuple[str, bytes, int, int, list[tuple[int, int]]]]:
        cands = []
        for rel in sorted(of.keys() & nf.keys(), key=lambda p: sha256_hex(p.encode())):
            data = nf[rel]
            if not (512 <= len(data) <= 8192) or of[rel] == data:
                continue
            try:
                data.decode("utf-8")
            except UnicodeDecodeError:
                continue
            hunks = extract_diff_hunks(of[rel], data)
            if not hunks:
                continue
            s0, e0 = hunks[0]
            later = [(s, e) for s, e in hunks[1:] if s // 256 > (e0 - 1) // 256]
            cands.append((rel, data, s0, e0, later))
        return cands

    cands = collect_candidates(old_f, new_f)
    if len(cands) < 36:
        old_v = THREEJS_FALLBACK_OLD
        old_f, pin_old = fetch_npm_tar("three", old_v, cache_dir)
        cands = collect_candidates(old_f, new_f)
    if len(cands) < 24:
        raise SystemExit(f"Only {len(cands)} qualifying three.js changed files found")

    n_groups = min(3, len(cands) // 12)
    groups = {}
    for gi in range(n_groups):
        chunk = cands[gi * 12 : (gi + 1) * 12]
        gname = f"threejs_g{gi + 1}"
        order = [c[0] for c in chunk]
        files = {c[0]: {"data": c[1], "start": c[2], "end": c[3], "later": c[4]} for c in chunk}
        groups[gname] = {"order": order, "files": files}
    return groups, {"source": "npm-threejs-holdout", "old": pin_old, "new": pin_new, "total_candidates": len(cands)}


def verify_archive(blob: bytes, files: dict[str, bytes]) -> dict[str, int]:
    r = Reader(blob, dense=True)
    if list(r.files) != list(files):
        raise ValueError("directory order mismatch")
    for name, raw in files.items():
        if r.read(name, 0, len(raw)) != raw:
            raise ValueError(f"roundtrip failed on {name}")
    if sum(r.io.cost.values()) != len(blob):
        raise ValueError(f"unaccounted bytes: {sum(r.io.cost.values())} != {len(blob)}")
    return dict(r.io.cost)


def run_benchmark(suite_name: str, out_dir: Path, cache_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)
    art_dir = out_dir / "archives"
    art_dir.mkdir(exist_ok=True)

    if suite_name == "dev":
        groups, src_meta = build_dev_groups(cache_dir)
    elif suite_name == "threejs_holdout":
        groups, src_meta = build_threejs_holdout(cache_dir)
    else:
        raise ValueError(f"unknown suite {suite_name}")

    # Persist raw files and manifest
    manifest_groups = {}
    for gname, g in groups.items():
        g_raw = out_dir / "raw_files" / gname
        g_raw.mkdir(parents=True, exist_ok=True)
        fmeta = {}
        for idx, fname in enumerate(g["order"]):
            raw = g["files"][fname]["data"]
            (g_raw / f"f{idx}.src").write_bytes(raw)
            fmeta[fname] = {
                "size": len(raw),
                "sha256": sha256_hex(raw),
                "start": g["files"][fname]["start"],
                "end": g["files"][fname]["end"],
                "later_count": len(g["files"][fname]["later"]),
            }
        manifest_groups[gname] = {"order": g["order"], "files": fmeta}
    manifest = {"suite": suite_name, "source_meta": src_meta, "groups": manifest_groups}
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

    archives_inv: dict[str, dict] = {}
    blobs: dict[str, bytes] = {}

    # 1. Build all 256-byte primary archives + direct control + 8192B zstd storage floor + 1024/4096 storage checks
    for gname, g in groups.items():
        files = {fname: g["files"][fname]["data"] for fname in g["order"]}
        for kind, lim in PRIMARY_ARMS:
            key = f"{gname}-256-{kind}-{lim}"
            blob = encode(files, 256, kind, lim)
            cost = verify_archive(blob, files)
            (art_dir / f"{key}.sr").write_bytes(blob)
            blobs[key] = blob
            archives_inv[key] = {"group": gname, "block": 256, "kind": kind, "limit": lim, "size": len(blob), "sha256": sha256_hex(blob), "cost": cost}
        # Supplemental storage controls: direct raw, 8192B trained-1024 zstd floor, 4096B sr02-core-local
        for bsz, kind, lim in [(0, "direct", 0), (8192, "trained-1024", 0), (4096, "sr02-core-local", 256)]:
            key = f"{gname}-{bsz}-{kind}-{lim}"
            blob = encode(files, bsz, kind, lim)
            cost = verify_archive(blob, files)
            (art_dir / f"{key}.sr").write_bytes(blob)
            blobs[key] = blob
            archives_inv[key] = {"group": gname, "block": bsz, "kind": kind, "limit": lim, "size": len(blob), "sha256": sha256_hex(blob), "cost": cost}

    (out_dir / "archives.json").write_text(json.dumps(archives_inv, indent=2) + "\n")

    # 2. Multi-read amortization (k = 1, 2, 5, 10) on diff and 64B workloads
    #    - k=1: all 12 files per group
    #    - k=2: all 12*11 = 132 ordered pairs per group (exact, matches SR01)
    #    - k=5, k=10: all 12 cyclic rotations + 24 deterministic seeded permutations = 36 distinct sequences/group
    rng = random.Random(20261214)
    group_seqs: dict[str, dict[int, list[list[str]]]] = {}
    for gname, g in groups.items():
        order = g["order"]
        seqs_k: dict[int, list[list[str]]] = {
            1: [[f] for f in order],
            2: [[a, b] for a, b in permutations(order, 2)],
        }
        for k in (5, 10):
            slist = [[order[(rot + m) % len(order)] for m in range(k)] for rot in range(len(order))]
            for _ in range(24):
                perm = list(order)
                rng.shuffle(perm)
                slist.append(perm[:k])
            seqs_k[k] = slist
        group_seqs[gname] = seqs_k

    summary_rows: list[dict] = []
    ledger_rows: list[dict] = []
    eval_arms = [(256, k, l) for k, l in PRIMARY_ARMS] + [(0, "direct", 0), (8192, "trained-1024", 0)]

    for query in ("diff", "64B"):
        for bsz, kind, lim in eval_arms:
            stored_sum = sum(archives_inv[f"{gname}-{bsz}-{kind}-{lim}"]["size"] for gname in groups)
            by_k: dict[int, list[int]] = defaultdict(list)
            by_k_cold: list[int] = []
            by_k_warm2: list[int] = []
            for gname, g in groups.items():
                key = f"{gname}-{bsz}-{kind}-{lim}"
                blob = blobs[key]
                def make_visit(fn: str) -> tuple[str, int, int]:
                    fd = g["files"][fn]
                    s, e = fd["start"], fd["end"]
                    if query == "64B":
                        e = min(s + 64, len(fd["data"]))
                    return (fn, s, e)
                for k in (1, 2, 5, 10):
                    for seq_idx, seq in enumerate(group_seqs[gname][k]):
                        r = Reader(blob, dense=False)
                        visits = [make_visit(fn) for fn in seq]
                        c1 = 0
                        for vi, (fn, s, e) in enumerate(visits):
                            got = r.read(fn, s, e)
                            if got != g["files"][fn]["data"][s:e]:
                                raise ValueError("read mismatch")
                            if vi == 0:
                                c1 = sum(r.io.cost.values())
                        tot = sum(r.io.cost.values())
                        by_k[k].append(tot)
                        if k == 2:
                            by_k_cold.append(c1)
                            by_k_warm2.append(tot - c1)
                        # Record audited ledger for all k=1, all k=5/10, and deterministic sample of k=2 (all cyclic + first 24)
                        if k in (1, 5, 10) or (k == 2 and seq_idx % 3 == 0):
                            ledger_rows.append({
                                "archive": key,
                                "group": gname,
                                "query": query,
                                "k": k,
                                "total_bytes": tot,
                                "visits_json": json.dumps(visits),
                            })
            c1_m = mean(by_k[1])
            k2_m = mean(by_k[2])
            k5_m = mean(by_k[5])
            k10_m = mean(by_k[10])
            summary_rows.append({
                "suite": suite_name,
                "query": query,
                "block": bsz,
                "arm": kind,
                "limit": lim,
                "stored": stored_sum,
                "k1_cold": round(c1_m, 2),
                "k2_warm": round(mean(by_k_warm2), 2),
                "k2_total": round(k2_m, 2),
                "k5_total": round(k5_m, 2),
                "k10_total": round(k10_m, 2),
                "warm_marg_k2_to_10": round((k10_m - c1_m) / 9.0, 2),
            })

    write_csv(out_dir / "summary.csv", summary_rows)
    write_csv(out_dir / "multiread_ledgers.csv", ledger_rows)

    # 3. Disjoint later-hunk crossover evaluation (zero refitting)
    later_rows: list[dict] = []
    later_arms = [
        ("zstd", "256-zstd-0"),
        ("trained_256", "256-trained-256-0"),
        ("trained_1024", "256-trained-1024-0"),
        ("core_sr01", "256-core-256"),
        ("sr02_core_local", "256-sr02-core-local-256"),
        ("sr02_core", "256-sr02-core-256"),
    ]
    for gname, g in groups.items():
        visits = {
            fname: [(fname, s, e) for s, e in g["files"][fname]["later"]]
            for fname in g["order"]
            if g["files"][fname]["later"]
        }
        for a, b in combinations(visits, 2):
            for x, y in product(visits[a], visits[b]):
                blks = sum((e - 1) // 256 - s // 256 + 1 for _, s, e in (x, y))
                row = {
                    "group": gname,
                    "first": a, "start": x[1], "end": x[2],
                    "second": b, "start2": y[1], "end2": y[2],
                    "blocks": blks,
                    "predict_ge6": int(blks >= 6),
                    "predict_ge7": int(blks >= 7),
                }
                for col, suf in later_arms:
                    blob = blobs[f"{gname}-{suf}"]
                    r = Reader(blob, dense=False)
                    for p, s, e in (x, y):
                        if r.read(p, s, e) != g["files"][p]["data"][s:e]:
                            raise ValueError("later read mismatch")
                    row[col] = sum(r.io.cost.values())
                later_rows.append(row)
    write_csv(out_dir / "later.csv", later_rows)

    # Print crisp console summary
    print(f"\n=== {suite_name.upper()} SUMMARY (diff, 256B + controls) ===")
    for r in summary_rows:
        if r["query"] == "diff":
            print(f"  {r['arm']:21s} b={r['block']:4d} | stored={r['stored']:6d} | k1={r['k1_cold']:7.2f} w2={r['k2_warm']:6.2f} | k2={r['k2_total']:7.2f} k5={r['k5_total']:7.2f} k10={r['k10_total']:7.2f} | marg={r['warm_marg_k2_to_10']:6.2f}")
    print(f"\n=== {suite_name.upper()} SUMMARY (64B, 256B + direct) ===")
    for r in summary_rows:
        if r["query"] == "64B" and r["block"] in (0, 256):
            print(f"  {r['arm']:21s} b={r['block']:4d} | stored={r['stored']:6d} | k1={r['k1_cold']:7.2f} w2={r['k2_warm']:6.2f} | k2={r['k2_total']:7.2f} k5={r['k5_total']:7.2f} k10={r['k10_total']:7.2f} | marg={r['warm_marg_k2_to_10']:6.2f}")
    if later_rows:
        print(f"\n=== {suite_name.upper()} DISJOINT LATER HUNKS ({len(later_rows)} pairs) ===")
        for cand in ("core_sr01", "sr02_core_local", "sr02_core"):
            for base in ("zstd", "trained_256", "trained_1024"):
                wins = sum(r[base] > r[cand] for r in later_rows)
                net = sum(r[base] - r[cand] for r in later_rows)
                lo6 = [r for r in later_rows if r["blocks"] <= 5]
                hi6 = [r for r in later_rows if r["blocks"] >= 6]
                lo7 = [r for r in later_rows if r["blocks"] <= 6]
                hi7 = [r for r in later_rows if r["blocks"] >= 7]
                print(
                    f"  {cand:16s} vs {base:12s}: all={wins:3d}/{len(later_rows)} net={net:+8d}B | "
                    f"<=5:{sum(r[base]>r[cand] for r in lo6):2d}/{len(lo6):3d} >=6:{sum(r[base]>r[cand] for r in hi6):3d}/{len(hi6):3d} | "
                    f"<=6:{sum(r[base]>r[cand] for r in lo7):3d}/{len(lo7):3d} >=7:{sum(r[base]>r[cand] for r in hi7):3d}/{len(hi7):3d}"
                )


if __name__ == "__main__":
    suite = sys.argv[1]
    out = Path(sys.argv[2])
    cache = Path(sys.argv[3])
    run_benchmark(suite, out, cache)
