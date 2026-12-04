#!/usr/bin/env python3
"""Deterministic seeded selector for the Stage II repository-disjoint multi-language
held-out panel (`rung3-heldout-v1`).

Completely disjoint from all seen dev corpora, delivery corpora, and the 73-corpus
`capacity-hybrid-certificate-v1` fresh panel across 5 languages (Python, TypeScript,
Rust, Go, C/C++), 2 permissive-licensed repositories per language.

Computes ONLY alphabet size |Sigma|, forced blocks, block rank r, and nullity d = |Sigma| - r
(never runs packing, Lagrangian dual, MILP, or dictionary construction).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
LITERALS = PARENT.parent
sys.path.insert(0, str(PARENT))

import baseline_common as bc  # noqa: E402
import score as sc  # noqa: E402
import select_instances as si  # noqa: E402

SEED_HELDOUT = "bits-rung3-heldout-v1/2026-12-04"
SKIP_DIRS = {"node_modules", "__pycache__", "site-packages", "test", "tests", "testdata", "bench", "benches", "examples", "docs", "doc"}
FAMILY_SIZES = (3, 4, 6)
BYTE_RANGE = (300, 4_000)
TARGET_TOTAL = 40
MAX_PER_SOURCE = 4
OVERFLOW_MAX_PER_SOURCE = 5
MAX_EXAMINED_PER_SOURCE = 200

STAGE2_SOURCES: dict[str, dict[str, Any]] = {
    "rich": {
        "language": "python",
        "pin": "PyPI rich==13.9.4",
        "version": "13.9.4",
        "kind": "pypi",
        "licence": "MIT",
        "subtree": "rich",
        "exts": (".py",),
    },
    "pytest": {
        "language": "python",
        "pin": "PyPI pytest==8.3.4",
        "version": "8.3.4",
        "kind": "pypi",
        "licence": "MIT",
        "subtree": "_pytest",
        "exts": (".py",),
    },
    "hono": {
        "language": "typescript",
        "pin": "github.com/honojs/hono@v4.6.14",
        "version": "v4.6.14",
        "kind": "github",
        "licence": "MIT",
        "subtree": "src",
        "exts": (".ts",),
    },
    "es-toolkit": {
        "language": "typescript",
        "pin": "github.com/toss/es-toolkit@v1.30.0",
        "version": "v1.30.0",
        "kind": "github",
        "licence": "MIT",
        "subtree": "src",
        "exts": (".ts",),
    },
    "tokio": {
        "language": "rust",
        "pin": "crates.io tokio@1.42.0",
        "version": "1.42.0",
        "kind": "crates",
        "licence": "MIT",
        "subtree": "src",
        "exts": (".rs",),
    },
    "syn": {
        "language": "rust",
        "pin": "crates.io syn@2.0.90",
        "version": "2.0.90",
        "kind": "crates",
        "licence": "MIT OR Apache-2.0",
        "subtree": "src",
        "exts": (".rs",),
    },
    "golang-x-net": {
        "language": "go",
        "pin": "proxy.golang.org golang.org/x/net@v0.33.0",
        "version": "v0.33.0",
        "kind": "goproxy",
        "licence": "BSD-3-Clause",
        "subtree": "",
        "exts": (".go",),
    },
    "gin": {
        "language": "go",
        "pin": "proxy.golang.org github.com/gin-gonic/gin@v1.10.0",
        "version": "v1.10.0",
        "kind": "goproxy",
        "licence": "MIT",
        "subtree": "",
        "exts": (".go",),
    },
    "zstd": {
        "language": "c_cpp",
        "pin": "github.com/facebook/zstd@v1.5.6",
        "version": "v1.5.6",
        "kind": "github",
        "licence": "BSD-3-Clause",
        "subtree": "lib",
        "exts": (".c", ".h"),
    },
    "nlohmann-json": {
        "language": "c_cpp",
        "pin": "github.com/nlohmann/json@v3.11.3",
        "version": "v3.11.3",
        "kind": "github",
        "licence": "MIT",
        "subtree": "include/nlohmann",
        "exts": (".hpp",),
    },
}


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def collect_all_prior_hashes_and_texts() -> tuple[set[str], set[str]]:
    bad_hashes, bad_texts = si.collect_excluded_hashes_and_texts(LITERALS)
    for jp in (PARENT / "instances-hard.json", PARENT / "instances-ordinary.json"):
        if not jp.is_file():
            continue
        data = json.loads(jp.read_text(encoding="utf-8"))
        for item in data.get("corpora", {}).values():
            for p in item.get("programs", []):
                if isinstance(p, str):
                    bad_texts.add(p)
                    bad_hashes.add(sha256_bytes(p.encode("utf-8")))
            for f in item.get("files", []):
                if isinstance(f, dict) and "sha256" in f:
                    bad_hashes.add(f["sha256"])
    return bad_hashes, bad_texts


def _is_test_filename(name: str) -> bool:
    return (
        name.endswith(("_test.go", ".test.ts", ".spec.ts", ".test.tsx", ".spec.tsx"))
        or name.startswith("test_")
    )


def list_eligible_dirs(
    root: Path,
    subtree: str,
    exts: tuple[str, ...],
    bad_hashes: set[str],
    bad_texts: set[str],
) -> dict[str, list[tuple[str, bytes, str]]]:
    base = (root / subtree) if subtree else root
    if not base.is_dir():
        return {}
    out: dict[str, list[tuple[str, bytes, str]]] = {}
    for cur_dir, subdirs, names in os.walk(base):
        subdirs[:] = sorted(s for s in subdirs if s not in SKIP_DIRS)
        rel_dir = os.path.relpath(cur_dir, root).replace(os.sep, "/")
        rel_dir = "" if rel_dir == "." else rel_dir
        rows: list[tuple[str, bytes, str]] = []
        for name in sorted(names):
            if _is_test_filename(name) or not any(name.endswith(ext) for ext in exts):
                continue
            raw = (Path(cur_dir) / name).read_bytes()
            if not (BYTE_RANGE[0] <= len(raw) <= BYTE_RANGE[1]):
                continue
            try:
                txt = raw.decode("utf-8")
            except UnicodeDecodeError:
                continue
            h = sha256_bytes(raw)
            if h in bad_hashes or txt in bad_texts:
                continue
            rel_path = f"{rel_dir}/{name}" if rel_dir else name
            rows.append((rel_path, raw, h))
        if len(rows) >= 3:
            out[rel_dir] = rows
    return out


def select_heldout_panel(
    source_roots: dict[str, Path],
    fetch_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    bad_hashes, bad_texts = collect_all_prior_hashes_and_texts()
    selection_log: list[dict[str, Any]] = []
    drops: list[dict[str, str]] = []
    source_dirs: dict[str, dict[str, list[tuple[str, bytes, str]]]] = {}
    source_pins: dict[str, Any] = {}

    for src, spec in STAGE2_SOURCES.items():
        if src not in source_roots:
            drops.append({"source": src, "reason": "not_provided"})
            continue
        root = source_roots[src]
        dirs = list_eligible_dirs(root, spec["subtree"], spec["exts"], bad_hashes, bad_texts)
        if not dirs:
            drops.append({"source": src, "reason": "no_eligible_directories"})
            continue
        source_dirs[src] = dirs
        pin_rec = {
            "language": spec["language"],
            "pin": spec["pin"],
            "version": spec["version"],
            "kind": spec["kind"],
            "licence": spec["licence"],
            "subtree": spec["subtree"],
            "exts": list(spec["exts"]),
            "eligible_dirs": len(dirs),
            "eligible_files": sum(len(v) for v in dirs.values()),
        }
        if fetch_meta and src in fetch_meta:
            for k in ("archive_filename", "archive_bytes", "archive_sha256"):
                if k in fetch_meta[src]:
                    pin_rec[k] = fetch_meta[src][k]
        source_pins[src] = pin_rec

    order_rng = random.Random(f"{SEED_HELDOUT}/order")
    rr_sources = list(source_dirs.keys())
    order_rng.shuffle(rr_sources)

    used_files: set[tuple[str, str]] = set()
    per_src_state: dict[str, dict[str, Any]] = {}
    for src in rr_sources:
        rng = random.Random(f"{SEED_HELDOUT}/{src}")
        dirs_order = sorted(source_dirs[src].keys())
        rng.shuffle(dirs_order)
        per_src_state[src] = {
            "rng": rng,
            "dirs_order": dirs_order,
            "turn": 0,
            "examined": 0,
            "accepted": 0,
            "exhausted": len(dirs_order) == 0,
        }

    corpora: dict[str, dict[str, Any]] = {}
    for active_cap in (MAX_PER_SOURCE, OVERFLOW_MAX_PER_SOURCE):
        while len(corpora) < TARGET_TOTAL:
            progressed = False
            for src in rr_sources:
                if len(corpora) >= TARGET_TOTAL:
                    break
                st = per_src_state[src]
                if st["exhausted"] or st["accepted"] >= active_cap or st["examined"] >= MAX_EXAMINED_PER_SOURCE:
                    continue
                dirs_order = st["dirs_order"]
                found_cand = None
                attempts = 0
                max_attempts = 60 * len(dirs_order)
                while attempts < max_attempts:
                    dname = dirs_order[st["turn"] % len(dirs_order)]
                    st["turn"] += 1
                    attempts += 1
                    avail = [r for r in source_dirs[src][dname] if (src, r[0]) not in used_files]
                    if len(avail) < 3:
                        continue
                    valid_sizes = [s for s in FAMILY_SIZES if len(avail) >= s]
                    size = st["rng"].choice(valid_sizes)
                    start = st["rng"].randrange(len(avail) - size + 1)
                    chosen = avail[start : start + size]
                    if len({r[1] for r in chosen}) < size:
                        continue
                    found_cand = (dname, chosen)
                    break
                if found_cand is None:
                    st["exhausted"] = True
                    continue
                progressed = True
                dname, chosen = found_cand
                st["examined"] += 1
                for rel_p, _, _ in chosen:
                    used_files.add((src, rel_p))
                progs = [raw.decode("utf-8") for _, raw, _ in chosen]
                alpha, rank = si.block_rank_only(progs)
                nullity = alpha - rank
                accepted = rank < alpha
                cid = None
                if accepted:
                    st["accepted"] += 1
                    cid = f"S{len(corpora) + 1:02d}"
                    corpora[cid] = {
                        "stratum": "heldout_non_saturated",
                        "language": STAGE2_SOURCES[src]["language"],
                        "source": src,
                        "pin": STAGE2_SOURCES[src]["pin"],
                        "licence": STAGE2_SOURCES[src]["licence"],
                        "directory": dname,
                        "alphabet": alpha,
                        "rank": rank,
                        "nullity": nullity,
                        "nullity_stratum": "d_le_6" if nullity <= 6 else "d_gt_6",
                        "probes": sc.canonical_budget_probes(rank, alpha),
                        "files": [{"path": p, "bytes": len(raw), "sha256": h} for p, raw, h in chosen],
                        "programs": progs,
                    }
                selection_log.append(
                    {
                        "pass_cap": active_cap,
                        "language": STAGE2_SOURCES[src]["language"],
                        "source": src,
                        "directory": dname,
                        "files": [{"path": p, "bytes": len(raw), "sha256": h} for p, raw, h in chosen],
                        "alphabet": alpha,
                        "rank": rank,
                        "nullity": nullity,
                        "accepted": accepted,
                        "corpus_id": cid,
                        "reason": "r_lt_alphabet" if accepted else "saturated",
                    }
                )
            if not progressed:
                break
        if len(corpora) >= TARGET_TOTAL:
            break

    by_lang: dict[str, int] = {}
    by_nullity: dict[str, int] = {"d_le_6": 0, "d_gt_6": 0}
    by_source: dict[str, int] = {}
    for entry in corpora.values():
        by_lang[entry["language"]] = by_lang.get(entry["language"], 0) + 1
        by_nullity[entry["nullity_stratum"]] += 1
        by_source[entry["source"]] = by_source.get(entry["source"], 0) + 1

    return {
        "source_pins": {
            "schema": "bits-rung3-heldout-source-pins/v1",
            "seed": SEED_HELDOUT,
            "drops": drops,
            "sources": source_pins,
        },
        "instances": {
            "schema": "bits-rung3-heldout-panel/v1",
            "seed": SEED_HELDOUT,
            "target_count": TARGET_TOTAL,
            "selected_count": len(corpora),
            "counts_by_language": by_lang,
            "counts_by_nullity_stratum": by_nullity,
            "counts_by_source": by_source,
            "drops": drops,
            "corpora": corpora,
        },
        "selection_log": selection_log,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", action="append", default=[], help="name=/path/to/extracted/root")
    parser.add_argument("--fetch-meta", type=Path, default=None, help="Optional archive metadata JSON")
    parser.add_argument("--out-dir", type=Path, default=HERE, help="Output directory")
    args = parser.parse_args()

    roots: dict[str, Path] = {}
    for item in args.source:
        name, path_s = item.split("=", 1)
        roots[name] = Path(path_s).resolve()
    fetch_meta = json.loads(args.fetch_meta.read_text(encoding="utf-8")) if args.fetch_meta else None

    res = select_heldout_panel(roots, fetch_meta=fetch_meta)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "source-pins.json").write_text(json.dumps(res["source_pins"], indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    (args.out_dir / "instances-heldout.json").write_text(json.dumps(res["instances"], indent=1, ensure_ascii=True) + "\n", encoding="utf-8")
    (args.out_dir / "selection-log.json").write_text(json.dumps(res["selection_log"], indent=1, ensure_ascii=True) + "\n", encoding="utf-8")

    summary = {
        "selected_count": res["instances"]["selected_count"],
        "counts_by_language": res["instances"]["counts_by_language"],
        "counts_by_nullity_stratum": res["instances"]["counts_by_nullity_stratum"],
        "counts_by_source": res["instances"]["counts_by_source"],
        "drops": res["instances"]["drops"],
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
