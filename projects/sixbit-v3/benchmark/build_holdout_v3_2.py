#!/usr/bin/env python3
"""Prospective git-frozen holdout builder for Six-Bit v3.2 (`PROTOCOL-V3.2`).

Run ONLY AFTER this script, PROTOCOL-V3.2.md, sixbit_v3_solver.py, all Lean 4 checker
sources, and SHA256SUMS-V3.2-FREEZE are committed to git (and pushed).

Improvements over v3.1:
  - 100% disjoint npm package pool (zero overlap with v1, v2, or v3.1).
  - Writes every extracted npm source file directly to `<out_raw_dir>/<group>/file_<i>.src`
    verbatim from the verified npm tarball and stores `"raw_files"` + `"raw_file_sha256s"`
    in each question JSON, so `sixbit-lean-check --raw` / `--yes-raw` verifies directly
    against the untouched on-disk npm source bytes (zero JSON extraction of source texts).
  - Zero solver or prover code is imported or executed during selection.

Usage:
  python3 build_holdout_v3_2.py --select-order
  python3 build_holdout_v3_2.py <out_suite.json> <out_questions_dir> <out_raw_dir>
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import sys
import tarfile
import urllib.request
from pathlib import Path

GAMMA = Path(__file__).resolve().parents[3]
LIT = GAMMA / "projects/algorithm_solver/literals"
sys.path.insert(0, str(LIT / "sixbit-peel-v1"))

# 16 npm packages strictly disjoint from v1, v2, and v3.1 (zod, ajv, acorn, marked,
# luxon, dayjs, yaml, postcss, handlebars, nunjucks, cheerio, semver, immer, fastify,
# kysely, remeda).
POOL_V3_2 = [
    "valibot", "superstruct", "es-toolkit", "radash",
    "colord", "picomatch", "minimatch", "fast-glob",
    "chokidar", "date-fns", "ramda", "rambda",
    "yup", "joi", "arktype", "effect",
]
SEED_TEXT = "sixbit-v3.2-git-frozen-prospective-2026-12-13:" + ",".join(POOL_V3_2)
EXTS = (".ts", ".js", ".mjs", ".cjs")
SKIP_DIRS = {"node_modules", "vendor", "test", "tests", "__tests__"}
TARGET_PACKAGES = 4
GROUPS_PER_PKG = 2  # 4 packages x 2 groups x 2 rules x 3 budgets = 48 rank-inconclusive questions


def ordered_pool() -> list[tuple[str, str]]:
    items = [(hashlib.sha256(f"{SEED_TEXT}:{pkg}".encode()).hexdigest(), pkg) for pkg in POOL_V3_2]
    items.sort()
    return items


def fetch_npm(pkg: str) -> tuple[str, str, str, str, bytes]:
    with urllib.request.urlopen(f"https://registry.npmjs.org/{pkg}", timeout=30) as resp:
        meta = json.load(resp)
    ver = meta["dist-tags"]["latest"]
    dist = meta["versions"][ver]["dist"]
    with urllib.request.urlopen(dist["tarball"], timeout=60) as resp:
        raw = resp.read()
    algo, b64 = dist["integrity"].split("-", 1)
    if algo != "sha512" or hashlib.sha512(raw).digest() != base64.b64decode(b64):
        raise SystemExit(f"tarball integrity mismatch for {pkg}@{ver}")
    return ver, dist["tarball"], dist["integrity"], hashlib.sha256(raw).hexdigest(), raw


def forced_blocks_max_len(programs: list[str]) -> int:
    pairs: dict[str, set[int]] = {}
    for pi, text in enumerate(programs):
        for i in range(len(text) - 1):
            pairs.setdefault(text[i : i + 2], set()).add(pi)
    max_len = 0
    for text in programs:
        start = 0
        for i in range(len(text) - 1):
            if len(pairs[text[i : i + 2]]) < 2:
                blen = (i + 1) - start
                if blen > max_len:
                    max_len = blen
                start = i + 1
        blen = len(text) - start
        if blen > max_len:
            max_len = blen
    return max_len


def collect_all_prior_hashes() -> set[str]:
    from build_disjoint_suite import collect_prior_file_hashes
    prior = set(collect_prior_file_hashes())
    for extra in (
        LIT / "sixbit-peel-v1/instances-disjoint.json",
        GAMMA / "projects/sixbit-v2/holdout/holdout.json",
        GAMMA / "projects/sixbit-v3/receipts/raw_utf8_verify_v3.json",
    ):
        if extra.exists():
            data = json.loads(extra.read_text(encoding="utf-8"))
            for row in (data.get("corpora") or {}).values():
                for prog in row.get("programs", []):
                    prior.add(hashlib.sha256(prog.encode("utf-8")).hexdigest())
            for row in data.get("rows", []):
                for fh in row.get("raw_file_sha256s", []):
                    prior.add(fh)
    return prior


def extract_groups_from_tarball(raw: bytes, prior: set[str]) -> list[dict]:
    from build_disjoint_suite import rank_summary
    by_dir: dict[str, list[tuple[str, bytes, str, str]]] = {}
    with tarfile.open(fileobj=io.BytesIO(raw)) as tf:
        for m in sorted(tf.getmembers(), key=lambda x: x.name):
            if not m.isfile():
                continue
            name = m.name
            if not name.endswith(EXTS) or name.endswith(".d.ts") or name.endswith(".min.js"):
                continue
            parts = name.split("/")[1:]
            if not parts:
                continue
            if any(p.startswith(".") or p in SKIP_DIRS for p in parts[:-1]):
                continue
            fh_obj = tf.extractfile(m)
            if fh_obj is None:
                continue
            data = fh_obj.read()
            if not (400 <= len(data) <= 14_000):
                continue
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                continue
            if any(len(line) > 500 for line in text.splitlines()):
                continue
            fh = hashlib.sha256(data).hexdigest()
            if fh in prior:
                continue
            dkey = "/".join(parts[:-1]) or "."
            by_dir.setdefault(dkey, []).append((name, data, text, fh))

    groups: list[dict] = []
    used_hashes: set[str] = set()
    for dkey in sorted(by_dir.keys()):
        files = [f for f in by_dir[dkey] if f[3] not in used_hashes]
        files.sort(key=lambda x: (len(x[2]), x[0]))
        idx = 0
        while idx + 3 <= len(files) and len(groups) < GROUPS_PER_PKG:
            matched = False
            for k in (5, 4, 3):
                if idx + k > len(files):
                    continue
                chunk = files[idx : idx + k]
                progs = [c[2] for c in chunk]
                tot_bytes = sum(len(c[1]) for c in chunk)
                if not (3_000 <= tot_bytes <= 25_000):
                    continue
                if not used_hashes.isdisjoint(c[3] for c in chunk):
                    continue
                if len(set(progs)) != len(progs):
                    continue
                r, alpha, nul = rank_summary(progs)
                if nul < 4:
                    continue
                if r + 3 > alpha:
                    continue
                mbl = forced_blocks_max_len(progs)
                if mbl < 80:
                    continue
                groups.append({
                    "dir": dkey,
                    "names": [c[0] for c in chunk],
                    "raw_bytes_list": [c[1] for c in chunk],
                    "programs": progs,
                    "file_hashes": [c[3] for c in chunk],
                    "total_bytes": tot_bytes,
                    "rank": r,
                    "alphabet": alpha,
                    "nullity": nul,
                    "max_block_len": mbl,
                })
                used_hashes.update(c[3] for c in chunk)
                idx += k
                matched = True
                break
            if not matched:
                idx += 1
        if len(groups) >= GROUPS_PER_PKG:
            break
    return groups


def main() -> int:
    pool_ord = ordered_pool()
    if "--select-order" in sys.argv:
        for i, (h, p) in enumerate(pool_ord, 1):
            print(f"{i:2d}. {p:16s} {h[:16]}")
        return 0
    if len(sys.argv) != 4:
        print("Usage: build_holdout_v3_2.py <out_suite.json> <out_questions_dir> <out_raw_dir>", file=sys.stderr)
        return 2

    out_suite = Path(sys.argv[1])
    out_qdir = Path(sys.argv[2])
    out_raw = Path(sys.argv[3]).resolve()
    prior = collect_all_prior_hashes()

    selected_pkgs = []
    skipped_pkgs = []
    corpora: dict[str, dict] = {}
    g_num = 0

    for hkey, pkg in pool_ord:
        if len(selected_pkgs) >= TARGET_PACKAGES:
            break
        print(f"Fetching {pkg} (hash={hkey[:12]})...", flush=True)
        ver, url, integrity, tar_sha, raw = fetch_npm(pkg)
        groups = extract_groups_from_tarball(raw, prior)
        if len(groups) < GROUPS_PER_PKG:
            print(f"  -> {pkg}@{ver}: only {len(groups)}/{GROUPS_PER_PKG} valid groups; advancing", flush=True)
            skipped_pkgs.append({"pkg": pkg, "version": ver, "found_groups": len(groups), "tarball_sha256": tar_sha})
            continue
        selected_pkgs.append({
            "pkg": pkg, "version": ver, "hash_key": hkey,
            "tarball": url, "integrity": integrity, "tarball_sha256": tar_sha,
        })
        for g in groups:
            g_num += 1
            gid = f"P{g_num:02d}"
            # Persist raw on-disk npm source files verbatim from tarball
            g_raw_dir = out_raw / gid
            g_raw_dir.mkdir(parents=True, exist_ok=True)
            raw_files: list[str] = []
            for fi, raw_b in enumerate(g.pop("raw_bytes_list")):
                rf = g_raw_dir / f"file_{fi}.src"
                rf.write_bytes(raw_b)
                assert hashlib.sha256(rf.read_bytes()).hexdigest() == g["file_hashes"][fi]
                raw_files.append(str(rf))
            g["raw_files"] = raw_files
            g["package"] = f"{pkg}@{ver}"
            g["budgets"] = sorted({b for b in (g["rank"], g["rank"] + 1, g["rank"] + 2) if 1 <= b < g["alphabet"]})
            corpora[gid] = g
            for fh in g["file_hashes"]:
                prior.add(fh)
            print(f"  -> {gid} ({pkg}@{ver}): files={len(g['programs'])}, bytes={g['total_bytes']}, r={g['rank']}, a={g['alphabet']}, d={g['nullity']}, max_blk={g['max_block_len']}, budgets={g['budgets']}", flush=True)

    if len(selected_pkgs) < TARGET_PACKAGES:
        raise SystemExit(f"Only found {len(selected_pkgs)}/{TARGET_PACKAGES} qualifying packages")

    suite = {
        "schema": "sixbit-v3.2-holdout/v1",
        "seed_text": SEED_TEXT,
        "pool": POOL_V3_2,
        "selected_packages": selected_pkgs,
        "skipped_packages": skipped_pkgs,
        "rules": ["W2_cap160", "W2_uncapped"],
        "corpora": corpora,
    }
    out_suite.parent.mkdir(parents=True, exist_ok=True)
    out_suite.write_text(json.dumps(suite, indent=1), encoding="utf-8")

    q_dir = out_qdir / "V3_2_PROSPECTIVE"
    q_dir.mkdir(parents=True, exist_ok=True)
    q_count = 0
    for gid, c in sorted(corpora.items()):
        for rule in ("W2_cap160", "W2_uncapped"):
            for K in c["budgets"]:
                q = {
                    "set": "V3_2_PROSPECTIVE",
                    "group": gid,
                    "package": c["package"],
                    "rule": rule,
                    "budget": K,
                    "rank": c["rank"],
                    "alphabet": c["alphabet"],
                    "nullity": c["nullity"],
                    "raw_files": c["raw_files"],
                    "raw_file_sha256s": c["file_hashes"],
                    "programs": c["programs"],
                }
                (q_dir / f"{gid}.{rule}.{K}.json").write_text(json.dumps(q), encoding="utf-8")
                q_count += 1
    print(f"\nMaterialized {len(corpora)} corpora across {len(selected_pkgs)} packages -> {q_count} questions in {q_dir} (raw files in {out_raw})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
