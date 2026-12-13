#!/usr/bin/env python3
"""Prospective deterministic holdout builder for Six-Bit v3 (PROTOCOL-V3).

Run ONLY after PROTOCOL-V3.md and this script are SHA-256 hashed and frozen.
Zero solver or prover code is imported or executed during selection.

Usage:
  python3 build_holdout_v3.py --select-order
  python3 build_holdout_v3.py <out_suite.json> <out_questions_dir>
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

POOL_V3 = [
    "zod", "ajv", "acorn", "marked",
    "luxon", "dayjs", "yaml", "postcss",
    "handlebars", "nunjucks", "cheerio", "semver",
    "immer", "fastify", "kysely", "remeda",
]
SEED_TEXT = "sixbit-v3.1-rung3-prospective-2026-12-13:" + ",".join(POOL_V3)
EXTS = (".ts", ".js", ".mjs", ".cjs")
SKIP_DIRS = {"node_modules", "vendor", "test", "tests", "__tests__"}
TARGET_PACKAGES = 4
GROUPS_PER_PKG = 3


def ordered_pool() -> list[tuple[str, str]]:
    items = [(hashlib.sha256(f"{SEED_TEXT}:{pkg}".encode()).hexdigest(), pkg) for pkg in POOL_V3]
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
    ):
        if extra.exists():
            data = json.loads(extra.read_text(encoding="utf-8"))
            for row in (data.get("corpora") or {}).values():
                for prog in row.get("programs", []):
                    prior.add(hashlib.sha256(prog.encode("utf-8")).hexdigest())
    return prior


def extract_groups_from_tarball(raw: bytes, prior: set[str]) -> list[dict]:
    from build_disjoint_suite import rank_summary
    by_dir: dict[str, list[tuple[str, str, str]]] = {}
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
            by_dir.setdefault("/".join(parts[:-1]), []).append(("/".join(parts), text, fh))

    cands = []
    seen: set[frozenset[str]] = set()
    for d in sorted(by_dir):
        fl = by_dir[d]
        for k in (4, 5, 6, 3):
            for i in range(len(fl) - k + 1):
                win = fl[i : i + k]
                texts = [x[1] for x in win]
                if len(set(texts)) != len(texts):
                    continue
                tot = sum(len(t.encode("utf-8")) for t in texts)
                fset = frozenset(x[2] for x in win)
                if not (2_000 <= tot <= 14_000) or fset in seen:
                    continue
                seen.add(fset)
                r, alpha, nul = rank_summary(texts)
                if nul < 3:
                    continue
                mbl = forced_blocks_max_len(texts)
                if mbl < 120:
                    continue
                cands.append({
                    "paths": [x[0] for x in win],
                    "file_hashes": [x[2] for x in win],
                    "total_bytes": tot,
                    "rank": r,
                    "alphabet": alpha,
                    "nullity": nul,
                    "max_block_len": mbl,
                    "programs": texts,
                    "order_key": hashlib.sha256("".join(x[2] for x in win).encode()).hexdigest(),
                })
    cands.sort(key=lambda c: c["order_key"])
    chosen = []
    used: set[str] = set()
    for c in cands:
        if used.isdisjoint(c["file_hashes"]):
            chosen.append(c)
            used.update(c["file_hashes"])
        if len(chosen) == GROUPS_PER_PKG:
            break
    return chosen


def main() -> int:
    pool_ord = ordered_pool()
    if sys.argv[1:] == ["--select-order"]:
        print(json.dumps({"seed_text": SEED_TEXT, "ordered_pool": pool_ord}, indent=2))
        return 0
    if len(sys.argv) != 3:
        print("Usage: build_holdout_v3.py <out_suite.json> <out_questions_dir>", file=sys.stderr)
        return 2

    out_suite = Path(sys.argv[1])
    out_qdir = Path(sys.argv[2])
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
            print(f"  -> {pkg}@{ver}: only {len(groups)}/{GROUPS_PER_PKG} valid disjoint groups; advancing to next package in hash order", flush=True)
            skipped_pkgs.append({"pkg": pkg, "version": ver, "found_groups": len(groups), "tarball_sha256": tar_sha})
            continue
        selected_pkgs.append({
            "pkg": pkg, "version": ver, "hash_key": hkey,
            "tarball": url, "integrity": integrity, "tarball_sha256": tar_sha,
        })
        for g in groups:
            g_num += 1
            gid = f"V{g_num:02d}"
            g["package"] = f"{pkg}@{ver}"
            g["budgets"] = sorted({b for b in (g["rank"], g["rank"] + 1, g["rank"] + 2) if 1 <= b < g["alphabet"]})
            corpora[gid] = g
            for fh in g["file_hashes"]:
                prior.add(fh)
            print(f"  -> {gid} ({pkg}@{ver}): files={len(g['programs'])}, bytes={g['total_bytes']}, r={g['rank']}, a={g['alphabet']}, d={g['nullity']}, max_blk={g['max_block_len']}, budgets={g['budgets']}", flush=True)

    if len(selected_pkgs) < TARGET_PACKAGES:
        raise SystemExit(f"Only found {len(selected_pkgs)}/{TARGET_PACKAGES} qualifying packages")

    suite = {
        "schema": "sixbit-v3-holdout/v1",
        "seed_text": SEED_TEXT,
        "pool": POOL_V3,
        "selected_packages": selected_pkgs,
        "skipped_packages": skipped_pkgs,
        "rules": ["W2_cap160", "W2_uncapped"],
        "corpora": corpora,
    }
    out_suite.parent.mkdir(parents=True, exist_ok=True)
    out_suite.write_text(json.dumps(suite, indent=1), encoding="utf-8")

    # Materialize individual QUESTION.json files
    q_dir = out_qdir / "V3_HOLDOUT"
    q_dir.mkdir(parents=True, exist_ok=True)
    q_count = 0
    for gid, c in sorted(corpora.items()):
        for rule in ("W2_cap160", "W2_uncapped"):
            for K in c["budgets"]:
                q = {
                    "set": "V3_HOLDOUT",
                    "group": gid,
                    "package": c["package"],
                    "rule": rule,
                    "budget": K,
                    "rank": c["rank"],
                    "alphabet": c["alphabet"],
                    "nullity": c["nullity"],
                    "programs": c["programs"],
                }
                (q_dir / f"{gid}.{rule}.{K}.json").write_text(json.dumps(q), encoding="utf-8")
                q_count += 1
    print(f"\nMaterialized {len(corpora)} corpora across {len(selected_pkgs)} packages -> {q_count} rank-inconclusive questions in {q_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
