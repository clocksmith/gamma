"""Run SR03 selective-access evaluation: zero-parameter predictive reuse law, flat-dictionary
ablation (Codec 7), zstd block-size sweep (256..8192 B), range-request counts, and decode timing.

Suites:
  - dev            : Python/reST dev corpus (pytest, Django, Sphinx; 3 groups, 36 files)
  - threejs_retro  : Retrospective JS corpus (three@0.185.0->0.186.0; 3 groups, 36 files)
  - holdout_rust_go: Untouched Rust (tokio) + Go (prometheus/client_golang) holdout
                     (2 disjoint 12-file groups each = 48 unseen files)
"""

from __future__ import annotations

import base64
import csv
import difflib
import hashlib
import io
import json
import math
import random
import sys
import tarfile
import time
import urllib.request
import zipfile
from collections import defaultdict
from itertools import combinations, permutations, product
from pathlib import Path
from statistics import mean, median

from predict import ArchiveProfile, ZeroParamPredictor
from reader import Reader
from writer import encode

DEV_PACKAGES = [
    ("pytest", "8.3.5", "8.4.0"),
    ("Django", "5.1", "5.2"),
    ("Sphinx", "7.4.7", "8.0.2"),
]

THREEJS_VERSIONS = ("0.185.0", "0.186.0")
THREEJS_FALLBACK_OLD = "0.184.0"

RUST_TOKIO_CANDIDATES = [
    ("1.42.0", "1.43.0"),
    ("1.40.0", "1.43.0"),
    ("1.38.0", "1.43.0"),
    ("1.38.0", "1.42.0"),
]

GO_PROM_CANDIDATES = [
    ("v1.20.5", "v1.21.0"),
    ("v1.19.1", "v1.21.0"),
    ("v1.19.1", "v1.20.5"),
    ("v1.18.0", "v1.20.5"),
]

ZSTD_BLOCKS = (256, 512, 1024, 2048, 4096, 8192)

ARCHIVE_SPECS = [
    (0, "direct", 0),
    (256, "zstd", 0),
    (512, "zstd", 0),
    (1024, "zstd", 0),
    (2048, "zstd", 0),
    (4096, "zstd", 0),
    (8192, "zstd", 0),
    (256, "trained-256", 0),
    (256, "trained-1024", 0),
    (8192, "trained-1024", 0),
    (256, "core", 256),
    (256, "sr02-core", 256),
    (256, "sr02-core-local", 256),
    (256, "sr02-flat", 256),
]

EVAL_ARMS = [
    ("direct", 0, "direct", 0, False),
    ("zstd-256", 256, "zstd", 0, False),
    ("zstd-512", 512, "zstd", 0, False),
    ("zstd-1024", 1024, "zstd", 0, False),
    ("zstd-2048", 2048, "zstd", 0, False),
    ("zstd-4096", 4096, "zstd", 0, False),
    ("zstd-8192", 8192, "zstd", 0, False),
    ("trained-256", 256, "trained-256", 0, False),
    ("trained-1024", 256, "trained-1024", 0, False),
    ("trained-1024-8k", 8192, "trained-1024", 0, False),
    ("sr01-core", 256, "core", 256, False),
    ("sr02-core", 256, "sr02-core", 256, False),
    ("sr02-core-dense", 256, "sr02-core", 256, True),
    ("sr02-core-local", 256, "sr02-core-local", 256, False),
    ("sr02-core-local-dense", 256, "sr02-core-local", 256, True),
    ("sr02-flat", 256, "sr02-flat", 256, False),
    ("sr02-flat-dense", 256, "sr02-flat", 256, True),
]


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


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


def collect_changed_candidates(
    old_f: dict[str, bytes], new_f: dict[str, bytes]
) -> list[tuple[str, bytes, int, int, list[tuple[int, int]]]]:
    cands = []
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
        cands.append((rel, data, s0, e0, later))
    return cands


def fetch_url_cached(url: str, cache_fp: Path, meta_fp: Path) -> tuple[bytes, dict]:
    if cache_fp.exists() and meta_fp.exists():
        raw = cache_fp.read_bytes()
        meta = json.loads(meta_fp.read_text())
        if sha256_hex(raw) != meta["sha256"]:
            raise ValueError(f"cached sha256 mismatch for {cache_fp.name}")
        return raw, meta
    req = urllib.request.Request(url, headers={"User-Agent": "gamma-selective-access-v3/1.0"})
    with urllib.request.urlopen(req, timeout=90) as resp:
        raw = resp.read()
    meta = {"url": url, "size": len(raw), "sha256": sha256_hex(raw)}
    cache_fp.write_bytes(raw)
    meta_fp.write_text(json.dumps(meta, indent=2) + "\n")
    return raw, meta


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


def fetch_npm_three(version: str, cache_dir: Path) -> tuple[dict[str, bytes], dict]:
    key = f"three-{version}.tgz"
    fp = cache_dir / key
    meta_fp = cache_dir / f"three-{version}.meta.json"
    if fp.exists() and meta_fp.exists():
        raw = fp.read_bytes()
        pin = json.loads(meta_fp.read_text())
    else:
        with urllib.request.urlopen(f"https://registry.npmjs.org/three/{version}", timeout=30) as resp:
            meta = json.load(resp)
        dist = meta["dist"]
        with urllib.request.urlopen(dist["tarball"], timeout=90) as resp:
            raw = resp.read()
        algo, b64 = dist["integrity"].split("-", 1)
        if algo != "sha512" or hashlib.sha512(raw).digest() != base64.b64decode(b64):
            raise ValueError(f"npm integrity mismatch for three@{version}")
        pin = {"pkg": "three", "version": version, "url": dist["tarball"], "sha256": sha256_hex(raw)}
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
            if rel.startswith("src/") and rel.endswith(".js"):
                files[rel] = tar.extractfile(m).read()
    return files, pin


def fetch_crates_tokio(version: str, cache_dir: Path) -> tuple[dict[str, bytes], dict]:
    url = f"https://static.crates.io/crates/tokio/tokio-{version}.crate"
    raw, meta = fetch_url_cached(url, cache_dir / f"tokio-{version}.crate", cache_dir / f"tokio-{version}.meta.json")
    files: dict[str, bytes] = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tar:
        for m in tar:
            if not m.isfile():
                continue
            rel = m.name.split("/", 1)[1] if "/" in m.name else m.name
            if rel.startswith("src/") and rel.endswith(".rs"):
                files[rel] = tar.extractfile(m).read()
    meta = dict(meta, crate="tokio", version=version)
    return files, meta


def fetch_go_prometheus(version: str, cache_dir: Path) -> tuple[dict[str, bytes], dict]:
    url = f"https://proxy.golang.org/github.com/prometheus/client_golang/@v/{version}.zip"
    raw, meta = fetch_url_cached(
        url,
        cache_dir / f"prometheus-client_golang-{version}.zip",
        cache_dir / f"prometheus-client_golang-{version}.meta.json",
    )
    prefix = f"github.com/prometheus/client_golang@{version}/"
    files: dict[str, bytes] = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            name = info.filename
            rel = name[len(prefix) :] if name.startswith(prefix) else name
            if rel.endswith(".go"):
                files[rel] = zf.read(info)
    meta = dict(meta, module="github.com/prometheus/client_golang", version=version)
    return files, meta


def build_dev_groups(cache_dir: Path) -> tuple[dict, dict]:
    pins_path = Path(__file__).resolve().parents[1] / "selective-access/sources.json"
    pins = json.loads(pins_path.read_text())
    groups = {}
    for pkg, old_v, new_v in DEV_PACKAGES:
        old_f = fetch_pypi_tar(pkg, old_v, cache_dir, pins)
        new_f = fetch_pypi_tar(pkg, new_v, cache_dir, pins)
        cands = collect_changed_candidates(old_f, new_f)[:12]
        groups[pkg] = {
            "lang": "python_dev",
            "order": [c[0] for c in cands],
            "files": {c[0]: {"data": c[1], "start": c[2], "end": c[3], "later": c[4]} for c in cands},
        }
    return groups, {"source": "pypi-dev", "pins": pins}


def build_threejs_retro_groups(cache_dir: Path) -> tuple[dict, dict]:
    old_v, new_v = THREEJS_VERSIONS
    old_f, pin_old = fetch_npm_three(old_v, cache_dir)
    new_f, pin_new = fetch_npm_three(new_v, cache_dir)
    cands = collect_changed_candidates(old_f, new_f)
    if len(cands) < 36:
        old_f, pin_old = fetch_npm_three(THREEJS_FALLBACK_OLD, cache_dir)
        cands = collect_changed_candidates(old_f, new_f)
    groups = {}
    for gi in range(min(3, len(cands) // 12)):
        chunk = cands[gi * 12 : (gi + 1) * 12]
        groups[f"threejs_g{gi + 1}"] = {
            "lang": "threejs_retro",
            "order": [c[0] for c in chunk],
            "files": {c[0]: {"data": c[1], "start": c[2], "end": c[3], "later": c[4]} for c in chunk},
        }
    return groups, {"source": "npm-threejs-retro", "old": pin_old, "new": pin_new, "total_candidates": len(cands)}


def build_rust_go_holdout_groups(cache_dir: Path) -> tuple[dict, dict]:
    groups = {}
    meta: dict = {"source": "untouched-rust-go-holdout"}

    # 1. Untouched Rust (tokio)
    rust_cands = []
    rust_pins = None
    for ov, nv in RUST_TOKIO_CANDIDATES:
        try:
            of, po = fetch_crates_tokio(ov, cache_dir)
            nf, pn = fetch_crates_tokio(nv, cache_dir)
        except Exception as exc:
            print(f"[warn] tokio {ov}->{nv} fetch failed: {exc}", file=sys.stderr)
            continue
        cands = collect_changed_candidates(of, nf)
        if len(cands) >= 24:
            rust_cands = cands
            rust_pins = {"old": po, "new": pn, "total_candidates": len(cands)}
            break
    if len(rust_cands) < 24:
        raise SystemExit(f"Insufficient Rust tokio candidates: {len(rust_cands)}")
    for gi in range(2):
        chunk = rust_cands[gi * 12 : (gi + 1) * 12]
        groups[f"rust_g{gi + 1}"] = {
            "lang": "rust_tokio",
            "order": [c[0] for c in chunk],
            "files": {c[0]: {"data": c[1], "start": c[2], "end": c[3], "later": c[4]} for c in chunk},
        }
    meta["rust_tokio"] = rust_pins

    # 2. Untouched Go (prometheus/client_golang)
    go_cands = []
    go_pins = None
    for ov, nv in GO_PROM_CANDIDATES:
        try:
            of, po = fetch_go_prometheus(ov, cache_dir)
            nf, pn = fetch_go_prometheus(nv, cache_dir)
        except Exception as exc:
            print(f"[warn] prometheus {ov}->{nv} fetch failed: {exc}", file=sys.stderr)
            continue
        cands = collect_changed_candidates(of, nf)
        if len(cands) >= 24:
            go_cands = cands
            go_pins = {"old": po, "new": pn, "total_candidates": len(cands)}
            break
    if len(go_cands) < 24:
        raise SystemExit(f"Insufficient Go prometheus candidates: {len(go_cands)}")
    for gi in range(2):
        chunk = go_cands[gi * 12 : (gi + 1) * 12]
        groups[f"go_g{gi + 1}"] = {
            "lang": "go_prometheus",
            "order": [c[0] for c in chunk],
            "files": {c[0]: {"data": c[1], "start": c[2], "end": c[3], "later": c[4]} for c in chunk},
        }
    meta["go_prometheus"] = go_pins
    return groups, meta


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


def measure_decode_us(
    blob: bytes,
    dense: bool,
    sessions: list[list[tuple[str, int, int]]],
    repeats: int = 5,
) -> float:
    """Return median decode wall-clock microseconds per session after one warmup pass."""
    for visits in sessions:
        r = Reader(blob, dense=dense)
        for fn, s, e in visits:
            r.read(fn, s, e)
    timings_us: list[float] = []
    for _ in range(repeats):
        t0 = time.perf_counter_ns()
        for visits in sessions:
            r = Reader(blob, dense=dense)
            for fn, s, e in visits:
                r.read(fn, s, e)
        dt_us = (time.perf_counter_ns() - t0) / 1000.0
        timings_us.append(dt_us / len(sessions))
    return median(timings_us)


def run_benchmark(suite_name: str, out_dir: Path, cache_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)
    art_dir = out_dir / "archives"
    art_dir.mkdir(exist_ok=True)

    if suite_name == "dev":
        groups, src_meta = build_dev_groups(cache_dir)
    elif suite_name == "threejs_retro":
        groups, src_meta = build_threejs_retro_groups(cache_dir)
    elif suite_name == "holdout_rust_go":
        groups, src_meta = build_rust_go_holdout_groups(cache_dir)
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
        manifest_groups[gname] = {"lang": g["lang"], "order": g["order"], "files": fmeta}
    manifest = {"suite": suite_name, "source_meta": src_meta, "groups": manifest_groups}
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

    # 1. Build all archives and verify exact dense roundtrip
    archives_inv: dict[str, dict] = {}
    blobs: dict[str, bytes] = {}
    file_sizes_by_group: dict[str, dict[str, int]] = {}
    for gname, g in groups.items():
        files = {fname: g["files"][fname]["data"] for fname in g["order"]}
        file_sizes_by_group[gname] = {fname: len(d) for fname, d in files.items()}
        for bsz, kind, lim in ARCHIVE_SPECS:
            key = f"{gname}-{bsz}-{kind}-{lim}"
            blob = encode(files, bsz, kind, lim)
            cost = verify_archive(blob, files)
            (art_dir / f"{key}.sr").write_bytes(blob)
            blobs[key] = blob
            archives_inv[key] = {
                "group": gname,
                "lang": g["lang"],
                "block": bsz,
                "kind": kind,
                "limit": lim,
                "size": len(blob),
                "sha256": sha256_hex(blob),
                "cost": cost,
            }
    (out_dir / "archives.json").write_text(json.dumps(archives_inv, indent=2) + "\n")

    # 2. Build deterministic read sessions (including short k=1, k=2 and multi-file k=3, 5, 10)
    rng = random.Random(20261214)
    group_seqs: dict[str, dict[int, list[list[str]]]] = {}
    for gname, g in groups.items():
        order = g["order"]
        seqs_k: dict[int, list[list[str]]] = {
            1: [[f] for f in order],
            2: [[a, b] for a, b in permutations(order, 2)],
        }
        for k in (3, 5, 10):
            slist = [[order[(rot + m) % len(order)] for m in range(k)] for rot in range(len(order))]
            for _ in range(24):
                perm = list(order)
                rng.shuffle(perm)
                slist.append(perm[:k])
            seqs_k[k] = slist
        group_seqs[gname] = seqs_k

    # Pre-build session visit lists for all 11 workloads per group
    def make_visit(g: dict, fn: str, query: str) -> tuple[str, int, int]:
        fd = g["files"][fn]
        s, e = fd["start"], fd["end"]
        if query == "64B":
            e = min(s + 64, len(fd["data"]))
        return (fn, s, e)

    workloads_by_group: dict[str, dict[str, list[list[tuple[str, int, int]]]]] = {}
    for gname, g in groups.items():
        wl: dict[str, list[list[tuple[str, int, int]]]] = {}
        for q in ("64B", "diff"):
            for k in (1, 2, 3, 5, 10):
                wl[f"{q}_k{k}"] = [[make_visit(g, fn, q) for fn in seq] for seq in group_seqs[gname][k]]
        # Disjoint later-hunk k=2 pairs
        later_visits_map = {
            fname: [(fname, s, e) for s, e in g["files"][fname]["later"]]
            for fname in g["order"]
            if g["files"][fname]["later"]
        }
        later_sessions: list[list[tuple[str, int, int]]] = []
        for a, b in combinations(later_visits_map, 2):
            for x, y in product(later_visits_map[a], later_visits_map[b]):
                later_sessions.append([x, y])
        wl["later_k2"] = later_sessions
        workloads_by_group[gname] = wl

    # 3. ZERO-PARAMETER ANALYTICAL PREDICTIONS (computed strictly from archives + directory geometry BEFORE reading!)
    zstd_base_names = [f"zstd-{m}" for m in ZSTD_BLOCKS]
    pred_profiles: dict[tuple[str, str], ArchiveProfile] = {}
    for gname in groups:
        fsz = file_sizes_by_group[gname]
        for label, bsz, kind, lim, dense in EVAL_ARMS:
            if label in (
                "zstd-256", "zstd-512", "zstd-1024", "zstd-2048", "zstd-4096", "zstd-8192",
                "trained-256", "trained-1024",
                "sr02-core", "sr02-core-dense",
                "sr02-core-local", "sr02-core-local-dense",
                "sr02-flat", "sr02-flat-dense",
            ):
                pred_profiles[(gname, label)] = ArchiveProfile(blobs[f"{gname}-{bsz}-{kind}-{lim}"], fsz, dense=dense)

    # 4. Execute reads, measure bytes, range requests, and decode timing
    langs = sorted({g["lang"] for g in groups.values()})
    groups_by_lang = {lg: [gn for gn, g in groups.items() if g["lang"] == lg] for lg in langs}

    # Cache exact session byte costs for prediction scoring
    # session_actual[(gname, wl_name, arm_label)] = list of ints (exact bytes per session)
    session_actual: dict[tuple[str, str, str], list[int]] = {}
    summary_rows: list[dict] = []
    ledger_rows: list[dict] = []

    for lg in langs:
        lg_groups = groups_by_lang[lg]
        for query in ("diff", "64B"):
            for label, bsz, kind, lim, dense in EVAL_ARMS:
                stored_sum = sum(archives_inv[f"{gn}-{bsz}-{kind}-{lim}"]["size"] for gn in lg_groups)
                by_k_bytes: dict[int, list[int]] = defaultdict(list)
                by_k_ops: dict[int, list[int]] = defaultdict(list)
                by_k_c0: dict[int, list[int]] = defaultdict(list)
                by_k_c64: dict[int, list[int]] = defaultdict(list)
                by_k_warm2: list[int] = []
                dec_k2_list: list[float] = []
                dec_k10_list: list[float] = []

                for gn in lg_groups:
                    g = groups[gn]
                    key = f"{gn}-{bsz}-{kind}-{lim}"
                    blob = blobs[key]
                    mode_str = "dense" if dense else "ranges"
                    for k in (1, 2, 3, 5, 10):
                        wl_name = f"{query}_k{k}"
                        sessions = workloads_by_group[gn][wl_name]
                        act_list: list[int] = []
                        for si, visits in enumerate(sessions):
                            r = Reader(blob, dense=dense)
                            c1 = 0
                            for vi, (fn, s, e) in enumerate(visits):
                                got = r.read(fn, s, e)
                                if got != g["files"][fn]["data"][s:e]:
                                    raise ValueError("read mismatch")
                                if vi == 0:
                                    c1 = sum(r.io.cost.values())
                            tot = sum(r.io.cost.values())
                            act_list.append(tot)
                            by_k_bytes[k].append(tot)
                            ops = r.io.raw_range_ops()
                            c0 = r.io.coalesced_ranges(0)
                            c64 = r.io.coalesced_ranges(64)
                            by_k_ops[k].append(ops)
                            by_k_c0[k].append(c0)
                            by_k_c64[k].append(c64)
                            if k == 2:
                                by_k_warm2.append(tot - c1)
                            # Record audited ledger sample across all modes/arms
                            if k == 1 or (k == 2 and si % 12 == 0) or (k in (3, 5, 10) and si < 12):
                                ledger_rows.append({
                                    "archive": key,
                                    "group": gn,
                                    "mode": mode_str,
                                    "query": query,
                                    "k": k,
                                    "total_bytes": tot,
                                    "raw_range_ops": ops,
                                    "coalesced_gap0": c0,
                                    "coalesced_gap64": c64,
                                    "visits_json": json.dumps(visits),
                                })
                        session_actual[(gn, wl_name, label)] = act_list

                    # Decode wall-clock timing on 12 cyclic k=2 and 12 cyclic k=10 sessions
                    cyc_k2 = [
                        [make_visit(g, g["order"][i], query), make_visit(g, g["order"][(i + 1) % 12], query)]
                        for i in range(12)
                    ]
                    cyc_k10 = workloads_by_group[gn][f"{query}_k10"][:12]
                    dec_k2_list.append(measure_decode_us(blob, dense, cyc_k2, repeats=5))
                    dec_k10_list.append(measure_decode_us(blob, dense, cyc_k10, repeats=5))

                c1_m = mean(by_k_bytes[1])
                k2_m = mean(by_k_bytes[2])
                k3_m = mean(by_k_bytes[3])
                k5_m = mean(by_k_bytes[5])
                k10_m = mean(by_k_bytes[10])
                summary_rows.append({
                    "suite": suite_name,
                    "lang": lg,
                    "query": query,
                    "arm": label,
                    "block": bsz,
                    "mode": "dense" if dense else "ranges",
                    "stored": stored_sum,
                    "k1_cold": round(c1_m, 2),
                    "k2_warm": round(mean(by_k_warm2), 2),
                    "k2_total": round(k2_m, 2),
                    "k3_total": round(k3_m, 2),
                    "k5_total": round(k5_m, 2),
                    "k10_total": round(k10_m, 2),
                    "warm_marg_k2_to_10": round((k10_m - c1_m) / 9.0, 2),
                    "k2_raw_ops": round(mean(by_k_ops[2]), 2),
                    "k2_coal0": round(mean(by_k_c0[2]), 2),
                    "k2_coal64": round(mean(by_k_c64[2]), 2),
                    "k10_raw_ops": round(mean(by_k_ops[10]), 2),
                    "k10_coal0": round(mean(by_k_c0[10]), 2),
                    "k10_coal64": round(mean(by_k_c64[10]), 2),
                    "decode_us_k2": round(mean(dec_k2_list), 1),
                    "decode_us_k10": round(mean(dec_k10_list), 1),
                    "decode_us_per_read_k10": round(mean(dec_k10_list) / 10.0, 1),
                })

    write_csv(out_dir / "summary.csv", summary_rows)
    write_csv(out_dir / "multiread_ledgers.csv", ledger_rows)

    # 5. Disjoint later-hunk k=2 evaluation across tuned zstd + SR03 arms + zero-param predictions
    later_rows: list[dict] = []
    later_arms = [
        ("zstd_256", "256-zstd-0", False, "zstd-256"),
        ("zstd_512", "512-zstd-0", False, "zstd-512"),
        ("zstd_1024", "1024-zstd-0", False, "zstd-1024"),
        ("trained_256", "256-trained-256-0", False, "trained-256"),
        ("trained_1024", "256-trained-1024-0", False, "trained-1024"),
        ("sr02_core", "256-sr02-core-256", False, "sr02-core"),
        ("sr02_core_dense", "256-sr02-core-256", True, "sr02-core-dense"),
        ("sr02_core_local", "256-sr02-core-local-256", False, "sr02-core-local"),
        ("sr02_flat", "256-sr02-flat-256", False, "sr02-flat"),
    ]
    for gn, g in groups.items():
        sessions = workloads_by_group[gn]["later_k2"]
        per_arm_act: dict[str, list[int]] = {lbl: [] for _, _, _, lbl in later_arms}
        # Also record zstd-2048/4096/8192 and sr02-core-local-dense/sr02-flat-dense for predictor scoring
        extra_later_arms = [
            ("zstd-2048", "2048-zstd-0", False),
            ("zstd-4096", "4096-zstd-0", False),
            ("zstd-8192", "8192-zstd-0", False),
            ("sr02-core-local-dense", "256-sr02-core-local-256", True),
            ("sr02-flat-dense", "256-sr02-flat-256", True),
        ]
        for lbl, _, _ in extra_later_arms:
            per_arm_act[lbl] = []

        for x, y in sessions:
            blks = sum((e - 1) // 256 - s // 256 + 1 for _, s, e in (x, y))
            row = {
                "lang": g["lang"],
                "group": gn,
                "first": x[0], "start": x[1], "end": x[2],
                "second": y[0], "start2": y[1], "end2": y[2],
                "blocks": blks,
                "predict_ge6": int(blks >= 6),
                "predict_ge7": int(blks >= 7),
                "pred_core_vs_z256": round(
                    pred_profiles[(gn, "zstd-256")].predict_bytes([x, y])
                    - pred_profiles[(gn, "sr02-core")].predict_bytes([x, y]),
                    2,
                ),
                "pred_loc_vs_z256": round(
                    pred_profiles[(gn, "zstd-256")].predict_bytes([x, y])
                    - pred_profiles[(gn, "sr02-core-local")].predict_bytes([x, y]),
                    2,
                ),
                "pred_flat_vs_z256": round(
                    pred_profiles[(gn, "zstd-256")].predict_bytes([x, y])
                    - pred_profiles[(gn, "sr02-flat")].predict_bytes([x, y]),
                    2,
                ),
            }
            for col, suf, dense, lbl in later_arms:
                r = Reader(blobs[f"{gn}-{suf}"], dense=dense)
                for p, s, e in (x, y):
                    if r.read(p, s, e) != g["files"][p]["data"][s:e]:
                        raise ValueError("later read mismatch")
                tot = sum(r.io.cost.values())
                row[col] = tot
                per_arm_act[lbl].append(tot)
            for lbl, suf, dense in extra_later_arms:
                r = Reader(blobs[f"{gn}-{suf}"], dense=dense)
                for p, s, e in (x, y):
                    r.read(p, s, e)
                per_arm_act[lbl].append(sum(r.io.cost.values()))
            later_rows.append(row)
        for lbl, vals in per_arm_act.items():
            session_actual[(gn, "later_k2", lbl)] = vals
    write_csv(out_dir / "later.csv", later_rows)

    # 6. Score Zero-Parameter Analytical Predictor across ALL 11 workloads per language corpus
    all_wl_names = [f"{q}_k{k}" for q in ("64B", "diff") for k in (1, 2, 3, 5, 10)] + ["later_k2"]
    cand_arms = [
        "sr02-core",
        "sr02-core-dense",
        "sr02-core-local",
        "sr02-core-local-dense",
        "sr02-flat",
        "sr02-flat-dense",
    ]
    pred_wl_rows: list[dict] = []
    pred_summary: dict = {"suite": suite_name, "by_candidate": {}}

    for cand in cand_arms:
        for base_mode in ("zstd-256", "zstd-tuned"):
            wl_sign_ok = 0
            wl_total = 0
            wl_errs: list[float] = []
            sess_sign_ok = 0
            sess_total = 0
            best_z_match = 0
            later_sign_by_lang: dict[str, dict] = {}
            by_lang_stats: dict[str, dict] = {}

            for lg in langs:
                lg_groups = groups_by_lang[lg]
                lg_wl_ok = 0
                lg_wl_tot = 0
                lg_errs: list[float] = []
                lg_sess_ok = 0
                lg_sess_tot = 0

                for wl_name in all_wl_names:
                    # Collect all sessions across groups in this language corpus
                    all_preds_cand: list[float] = []
                    all_acts_cand: list[int] = []
                    z_pred_means: dict[str, list[float]] = {zb: [] for zb in zstd_base_names}
                    z_act_means: dict[str, list[int]] = {zb: [] for zb in zstd_base_names}

                    for gn in lg_groups:
                        sessions = workloads_by_group[gn][wl_name]
                        if not sessions:
                            continue
                        p_cand = pred_profiles[(gn, cand)]
                        all_preds_cand.extend(p_cand.predict_bytes(v) for v in sessions)
                        all_acts_cand.extend(session_actual[(gn, wl_name, cand)])
                        for zb in zstd_base_names:
                            p_zb = pred_profiles[(gn, zb)]
                            z_pred_means[zb].extend(p_zb.predict_bytes(v) for v in sessions)
                            z_act_means[zb].extend(session_actual[(gn, wl_name, zb)])

                    if not all_acts_cand:
                        continue

                    if base_mode == "zstd-256":
                        chosen_pred_z = "zstd-256"
                        chosen_act_z = "zstd-256"
                    else:
                        chosen_pred_z = min(zstd_base_names, key=lambda zb: mean(z_pred_means[zb]))
                        chosen_act_z = min(zstd_base_names, key=lambda zb: mean(z_act_means[zb]))
                        if chosen_pred_z == chosen_act_z:
                            best_z_match += 1

                    # Compare against actual oracle best zstd when base_mode == zstd-tuned (strictest test!)
                    pred_deltas = [zb_p - c_p for zb_p, c_p in zip(z_pred_means[chosen_pred_z], all_preds_cand)]
                    act_deltas = [zb_a - c_a for zb_a, c_a in zip(z_act_means[chosen_act_z], all_acts_cand)]

                    pred_mean = mean(pred_deltas)
                    act_mean = mean(act_deltas)
                    err = pred_mean - act_mean
                    sign_ok = int((pred_mean > 0) == (act_mean > 0))
                    s_ok = sum(1 for pd, ad in zip(pred_deltas, act_deltas) if (pd > 0) == (ad > 0))

                    wl_sign_ok += sign_ok
                    wl_total += 1
                    wl_errs.append(err)
                    sess_sign_ok += s_ok
                    sess_total += len(act_deltas)

                    lg_wl_ok += sign_ok
                    lg_wl_tot += 1
                    lg_errs.append(err)
                    lg_sess_ok += s_ok
                    lg_sess_tot += len(act_deltas)

                    if wl_name == "later_k2":
                        later_sign_by_lang[lg] = {
                            "n_pairs": len(act_deltas),
                            "pred_mean_delta": round(pred_mean, 2),
                            "act_mean_delta": round(act_mean, 2),
                            "pred_net_bytes": round(sum(pred_deltas), 1),
                            "act_net_bytes": int(sum(act_deltas)),
                            "corpus_sign_match": bool(sign_ok),
                            "per_pair_sign_acc": round(s_ok / len(act_deltas), 4),
                            "per_pair_correct": s_ok,
                        }

                    pred_wl_rows.append({
                        "suite": suite_name,
                        "lang": lg,
                        "candidate": cand,
                        "base_mode": base_mode,
                        "workload": wl_name,
                        "n_sessions": len(act_deltas),
                        "pred_best_zstd": chosen_pred_z,
                        "act_best_zstd": chosen_act_z,
                        "pred_mean_delta": round(pred_mean, 2),
                        "act_mean_delta": round(act_mean, 2),
                        "error_bytes": round(err, 2),
                        "workload_sign_ok": sign_ok,
                        "session_sign_ok": s_ok,
                        "session_sign_acc": round(s_ok / len(act_deltas), 4),
                    })

                by_lang_stats[lg] = {
                    "workload_sign_ok": lg_wl_ok,
                    "workload_total": lg_wl_tot,
                    "workload_rmse": round(math.sqrt(mean(e * e for e in lg_errs)), 2),
                    "workload_mae": round(mean(abs(e) for e in lg_errs), 2),
                    "session_sign_ok": lg_sess_ok,
                    "session_total": lg_sess_tot,
                    "session_sign_acc": round(lg_sess_ok / lg_sess_tot, 4),
                }

            pred_summary["by_candidate"][f"{cand}__vs__{base_mode}"] = {
                "workload_sign_ok": wl_sign_ok,
                "workload_total": wl_total,
                "workload_rmse": round(math.sqrt(mean(e * e for e in wl_errs)), 2),
                "workload_mae": round(mean(abs(e) for e in wl_errs), 2),
                "session_sign_ok": sess_sign_ok,
                "session_total": sess_total,
                "session_sign_acc": round(sess_sign_ok / sess_total, 4),
                "best_zstd_block_match": best_z_match if base_mode == "zstd-tuned" else None,
                "later_k2": later_sign_by_lang,
                "by_lang": by_lang_stats,
            }

    write_csv(out_dir / "predictions_workloads.csv", pred_wl_rows)
    (out_dir / "prediction_summary.json").write_text(json.dumps(pred_summary, indent=2) + "\n")

    # Crisp console readout
    for lg in langs:
        print(f"\n=== {suite_name.upper()} / {lg} (diff) ===")
        for r in summary_rows:
            if r["lang"] == lg and r["query"] == "diff":
                print(
                    f"  {r['arm']:21s} | st={r['stored']:6d} | k1={r['k1_cold']:7.1f} k2={r['k2_total']:7.1f} "
                    f"k5={r['k5_total']:7.1f} k10={r['k10_total']:7.1f} | c0={r['k2_coal0']:4.1f} c64={r['k2_coal64']:3.1f} | "
                    f"us/r={r['decode_us_per_read_k10']:5.1f}"
                )
    print(f"\n=== {suite_name.upper()} ZERO-PARAMETER PREDICTOR SUMMARY ===")
    for kname, st in pred_summary["by_candidate"].items():
        if kname.startswith(("sr02-core__", "sr02-core-local__", "sr02-flat__")):
            bz = f" | zstd_M*={st['best_zstd_block_match']}/{st['workload_total']}" if st["best_zstd_block_match"] is not None else ""
            print(
                f"  {kname:34s} | wl_sign={st['workload_sign_ok']:2d}/{st['workload_total']:2d} "
                f"RMSE={st['workload_rmse']:5.1f}B MAE={st['workload_mae']:5.1f}B | "
                f"sess_sign={st['session_sign_acc']*100:5.1f}% ({st['session_sign_ok']}/{st['session_total']}){bz}"
            )


if __name__ == "__main__":
    run_benchmark(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
