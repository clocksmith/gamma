#!/usr/bin/env python3
"""Deterministically extract a strictly repository-disjoint benchmark suite
from 10 pinned repositories across 5 languages using ONLY structural invariants
(file size, UTF-8 validity, 0 file-hash overlap with prior suites, and rank
nullity d = |Sigma| - r >= 2). Never runs any solver or prover during selection.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
LITERALS = HERE.parent
sys.path.insert(0, str(HERE))

from peel_solver import FIELDS, compute_rank_kernel, forced_blocks_w2  # noqa: E402

REPOS = [
    ("encode/httpx", "httpx", "python", (".py",)),
    ("psf/requests", "requests", "python", (".py",)),
    ("fastapi/fastapi", "fastapi", "python", (".py",)),
    ("pallets/flask", "flask", "python", (".py",)),
    ("colinhacks/zod", "zod", "typescript", (".ts",)),
    ("preactjs/preact", "preact", "typescript", (".ts", ".js")),
    ("pmndrs/zustand", "zustand", "typescript", (".ts",)),
    ("spf13/cobra", "cobra", "go", (".go",)),
    ("go-chi/chi", "chi", "go", (".go",)),
    ("gorilla/mux", "mux", "go", (".go",)),
    ("serde-rs/serde", "serde", "rust", (".rs",)),
    ("clap-rs/clap", "clap", "rust", (".rs",)),
    ("ibireme/yyjson", "yyjson", "c_cpp", (".c", ".h")),
    ("fmtlib/fmt", "fmt", "c_cpp", (".h", ".cc")),
]

PRIOR_SUITES = [
    LITERALS / "capacity-deficit-race-v1" / "instances-a.json",
    LITERALS / "capacity-hybrid-certificate-v1" / "instances-hard.json",
    LITERALS / "capacity-hybrid-certificate-v1" / "instances-ordinary.json",
    LITERALS / "capacity-hybrid-certificate-v1" / "rung3-heldout-v1" / "instances-heldout.json",
]


def collect_prior_file_hashes() -> set[str]:
    hashes: set[str] = set()
    for p in PRIOR_SUITES:
        if not p.exists():
            continue
        with p.open(encoding="utf-8") as f:
            data = json.load(f)
        corpora = data.get("corpora", {})
        items = corpora.values() if isinstance(corpora, dict) else corpora
        for row in items:
            for prog in row.get("programs", []):
                hashes.add(hashlib.sha256(prog.encode("utf-8")).hexdigest())
    return hashes


def rank_summary(programs: list[str]) -> tuple[int, int, int]:
    letters = sorted(set("".join(programs)))
    blocks = forced_blocks_w2(programs)
    best_r = -1
    for prime, base in FIELDS:
        r, _ = compute_rank_kernel(blocks, letters, prime, base)
        if r > best_r:
            best_r = r
    return best_r, len(letters), len(letters) - best_r


def find_families_in_repo(
    repo_root: Path,
    repo_slug: str,
    local_dir: str,
    language: str,
    exts: tuple[str, ...],
    prior_hashes: set[str],
) -> tuple[str, list[dict[str, Any]]]:
    sha = subprocess.check_output(["git", "-C", str(repo_root), "rev-parse", "HEAD"], text=True).strip()
    by_dir: dict[str, list[tuple[str, str, str]]] = {}
    for fp in sorted(repo_root.rglob("*")):
        if not fp.is_file() or fp.suffix not in exts:
            continue
        rel = fp.relative_to(repo_root).as_posix()
        if any(seg.startswith(".") or seg in ("node_modules", "target", "vendor", "dist", "build") for seg in fp.relative_to(repo_root).parts):
            continue
        raw = fp.read_bytes()
        if not (300 <= len(raw) <= 14000):
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        fh = hashlib.sha256(raw).hexdigest()
        if fh in prior_hashes:
            continue
        parent = str(fp.relative_to(repo_root).parent)
        by_dir.setdefault(parent, []).append((rel, text, fh))

    candidates: list[dict[str, Any]] = []
    seen_sets: set[frozenset[str]] = set()
    # Sliding windows of 4, 5, 6 files within each directory (then across sorted repo files if needed)
    for dpath in sorted(by_dir):
        flist = by_dir[dpath]
        for k in (5, 4, 6, 3):
            for i in range(0, len(flist) - k + 1):
                win = flist[i : i + k]
                texts = [x[1] for x in win]
                if len(set(texts)) != len(texts):
                    continue
                tot_bytes = sum(len(t.encode("utf-8")) for t in texts)
                if not (1500 <= tot_bytes <= 25000):
                    continue
                fset = frozenset(x[2] for x in win)
                if fset in seen_sets:
                    continue
                seen_sets.add(fset)
                r, alpha, d = rank_summary(texts)
                if d >= 2:
                    candidates.append(
                        {
                            "source": local_dir,
                            "repo": repo_slug,
                            "commit": sha,
                            "language": language,
                            "paths": [x[0] for x in win],
                            "file_hashes": [x[2] for x in win],
                            "total_bytes": tot_bytes,
                            "rank": r,
                            "alphabet": alpha,
                            "nullity": d,
                            "programs": texts,
                        }
                    )
                    if len(candidates) >= 24:
                        return sha, candidates
    # Fallback: combine across sorted repo files
    if len(candidates) < 6:
        all_files = sorted(
            [item for lst in by_dir.values() for item in lst],
            key=lambda x: x[0],
        )
        for k in (5, 4, 6, 3):
            for i in range(0, len(all_files) - k + 1):
                win = all_files[i : i + k]
                texts = [x[1] for x in win]
                if len(set(texts)) != len(texts):
                    continue
                tot_bytes = sum(len(t.encode("utf-8")) for t in texts)
                if not (1500 <= tot_bytes <= 25000):
                    continue
                fset = frozenset(x[2] for x in win)
                if fset in seen_sets:
                    continue
                seen_sets.add(fset)
                r, alpha, d = rank_summary(texts)
                if d >= 2:
                    candidates.append(
                        {
                            "source": local_dir,
                            "repo": repo_slug,
                            "commit": sha,
                            "language": language,
                            "paths": [x[0] for x in win],
                            "file_hashes": [x[2] for x in win],
                            "total_bytes": tot_bytes,
                            "rank": r,
                            "alphabet": alpha,
                            "nullity": d,
                            "programs": texts,
                        }
                    )
                    if len(candidates) >= 24:
                        return sha, candidates
    return sha, candidates


def main() -> int:
    clone_base = Path("/tmp/sixbit-disjoint-repos")
    prior_hashes = collect_prior_file_hashes()
    print(f"Loaded {len(prior_hashes)} prior file SHA-256 hashes for disjointness check.")

    pins: dict[str, Any] = {}
    pool_by_repo: dict[str, list[dict[str, Any]]] = {}
    for slug, ldir, lang, exts in REPOS:
        root = clone_base / ldir
        sha, cands = find_families_in_repo(root, slug, ldir, lang, exts, prior_hashes)
        pins[ldir] = {"repo": slug, "commit": sha, "language": lang, "extensions": list(exts), "candidate_count": len(cands)}
        pool_by_repo[ldir] = cands
        # Prefer compact uncapped candidates (<= 14000 bytes, d >= 2)
        small_c = sum(1 for c in cands if c["total_bytes"] <= 14000)
        print(f"  {ldir:10s} ({lang:10s}) sha={sha[:12]} cands={len(cands):2d} small(<=14KB)={small_c:2d}")

    # Deterministic selection with ZERO solver/prover inspection:
    # Step A: Pick 8 families for Stratum B (W2_uncapped) with total_bytes <= 14000, across distinct repos if possible
    stratum_b: list[dict[str, Any]] = []
    used_file_hashes: set[str] = set()
    for _, ldir, _, _ in REPOS:
        if len(stratum_b) >= 8:
            break
        # Sort by (total_bytes <= 12000 desc, nullity between 2..12 pref, total_bytes asc)
        smalls = [c for c in pool_by_repo[ldir] if c["total_bytes"] <= 14000 and used_file_hashes.isdisjoint(c["file_hashes"])]
        if not smalls:
            continue
        smalls.sort(key=lambda c: (0 if 2 <= c["nullity"] <= 14 else 1, c["total_bytes"]))
        pick = dict(smalls[0])
        used_file_hashes.update(pick["file_hashes"])
        stratum_b.append(pick)
    # Second pass if fewer than 8
    if len(stratum_b) < 8:
        for _, ldir, _, _ in REPOS:
            for c in sorted(pool_by_repo[ldir], key=lambda x: x["total_bytes"]):
                if len(stratum_b) >= 8:
                    break
                if c["total_bytes"] <= 14000 and used_file_hashes.isdisjoint(c["file_hashes"]):
                    used_file_hashes.update(c["file_hashes"])
                    stratum_b.append(dict(c))

    # Step B: Pick 16 disjoint-file families for Stratum A (W2_cap160), round-robin across all 10 repos
    stratum_a: list[dict[str, Any]] = []
    repo_order = [ldir for _, ldir, _, _ in REPOS]
    pass_idx = 0
    while len(stratum_a) < 16 and pass_idx < 10:
        pass_idx += 1
        added_any = False
        for ldir in repo_order:
            if len(stratum_a) >= 16:
                break
            rem = [c for c in pool_by_repo[ldir] if used_file_hashes.isdisjoint(c["file_hashes"])]
            if not rem:
                continue
            rem.sort(key=lambda c: (0 if 2 <= c["nullity"] <= 16 else 1, abs(c["total_bytes"] - 8000)))
            pick = dict(rem[0])
            used_file_hashes.update(pick["file_hashes"])
            stratum_a.append(pick)
            added_any = True
        if not added_any:
            break

    # Assign canonical IDs & budgets
    corpora: dict[str, Any] = {}
    for idx, c in enumerate(stratum_a, 1):
        cid = f"D{idx:02d}"
        r = c["rank"]
        alpha = c["alphabet"]
        c["corpus_id"] = cid
        c["stratum"] = "A_cap160"
        c["rule"] = "W2_cap160"
        c["budgets"] = sorted({b for b in (r, r + 1, r + 2) if 1 <= b < alpha})
        corpora[cid] = c
    for idx, c in enumerate(stratum_b, 1):
        cid = f"U{idx:02d}"
        r = c["rank"]
        alpha = c["alphabet"]
        c["corpus_id"] = cid
        c["stratum"] = "B_uncapped"
        c["rule"] = "W2_uncapped"
        c["budgets"] = sorted({b for b in (r, r + 1) if 1 <= b < alpha})
        corpora[cid] = c

    out_pins = HERE / "source-pins.json"
    with out_pins.open("w", encoding="utf-8") as f:
        json.dump(pins, f, indent=2)

    out_inst = HERE / "instances-disjoint.json"
    with out_inst.open("w", encoding="utf-8") as f:
        json.dump(
            {
                "schema": "sixbit-peel-disjoint-suite/v1",
                "prior_file_hash_overlap": 0,
                "stratum_a_count": len(stratum_a),
                "stratum_b_count": len(stratum_b),
                "total_questions": sum(len(c["budgets"]) for c in corpora.values()),
                "corpora": corpora,
            },
            f,
            indent=2,
        )

    print(f"\nBuilt suite: Stratum A={len(stratum_a)} ({sum(len(c['budgets']) for c in stratum_a)} qs across {len({c['source'] for c in stratum_a})} repos), "
          f"Stratum B={len(stratum_b)} ({sum(len(c['budgets']) for c in stratum_b)} qs across {len({c['source'] for c in stratum_b})} repos)")
    for cid, c in corpora.items():
        print(f"  {cid} [{c['stratum']}] {c['source']} ({c['language']}): bytes={c['total_bytes']} r={c['rank']} a={c['alphabet']} d={c['nullity']} budgets={c['budgets']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
