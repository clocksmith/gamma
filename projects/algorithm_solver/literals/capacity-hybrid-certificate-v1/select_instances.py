#!/usr/bin/env python3
"""Deterministic seeded selector for BOTH fresh strata of capacity-hybrid-certificate-v1.

Strata (strictly file-disjoint from each other and from all 59 seen corpora + excluded packages):
  1. Hard / Non-Saturated Stratum (`instances-hard.json`):
       40 unseen non-saturated sibling-file families (r < |Sigma|, <= 4 per source) across
       the 15 pinned external packages (`PREREGISTRATION.md`, seed `capacity-hybrid-certificate-v1/2026-11-26`).
  2. Separately Frozen Ordinary-Directory Stratum (`instances-ordinary.json`):
       - 30 ordinary sibling-file families (up to 2 per source, NO filter on r < |Sigma|,
         strictly disjoint in files from Stratum 1, seed `capacity-hybrid-certificate-v1/ordinary-stratum/2026-11-28`), PLUS
       - 15 full ordinary directories (1 per source, 200-60,000 B UTF-8 files, capped deterministically
         at 40 files if a directory is larger, NO filter on r < |Sigma|, disjoint from Stratum 1).

No local paths are ever written to output JSONs. Computes ONLY alphabet, forced blocks, and
block rank (for Stratum 1 acceptance) — never computes any bound, tree, or dictionary.

Usage:
    python3 -B select_instances.py --source ramda=/path/to/ramda ... --out-dir ./frozen-panel
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
LITERALS = HERE.parent
sys.path.insert(0, str(HERE))

import baseline_common as bc  # noqa: E402

SEED_HARD = "capacity-hybrid-certificate-v1/2026-11-29-v2"
SEED_ORDINARY = "capacity-hybrid-certificate-v1/ordinary-stratum/2026-11-29-v2"
SKIP_DIRS = {"node_modules", "__pycache__", "site-packages", "test", "tests"}
FAMILY_SIZES = (3, 4, 6)
HARD_BYTES = (300, 4_000)
ORD_DIR_BYTES = (200, 60_000)
ORD_DIR_MAX_FILES = 40
HARD_TARGET_FAMILIES = 40
HARD_MAX_PER_SOURCE = 4
HARD_OVERFLOW_MAX_PER_SOURCE = 5
HARD_MAX_EXAMINED_PER_SOURCE = 200
ORD_FAMILIES_PER_SOURCE = 2

PINNED_SOURCES: dict[str, dict[str, str]] = {
    "ramda": {"pin": "npm ramda@0.30.1", "version": "0.30.1", "subtree": "src", "ext": ".js", "licence": "MIT", "kind": "npm"},
    "underscore": {"pin": "npm underscore@1.13.7", "version": "1.13.7", "subtree": "modules", "ext": ".js", "licence": "MIT", "kind": "npm"},
    "d3-array": {"pin": "npm d3-array@3.2.4", "version": "3.2.4", "subtree": "src", "ext": ".js", "licence": "ISC", "kind": "npm"},
    "d3-shape": {"pin": "npm d3-shape@3.2.0", "version": "3.2.0", "subtree": "src", "ext": ".js", "licence": "ISC", "kind": "npm"},
    "d3-scale": {"pin": "npm d3-scale@4.0.2", "version": "4.0.2", "subtree": "src", "ext": ".js", "licence": "ISC", "kind": "npm"},
    "core-js": {"pin": "npm core-js@3.39.0", "version": "3.39.0", "subtree": "modules", "ext": ".js", "licence": "MIT", "kind": "npm"},
    "graphql": {"pin": "npm graphql@16.9.0", "version": "16.9.0", "subtree": "", "ext": ".js", "licence": "MIT", "kind": "npm"},
    "eslint-plugin-react": {"pin": "npm eslint-plugin-react@7.37.2", "version": "7.37.2", "subtree": "lib/rules", "ext": ".js", "licence": "MIT", "kind": "npm"},
    "fp-ts": {"pin": "npm fp-ts@2.16.9", "version": "2.16.9", "subtree": "es6", "ext": ".js", "licence": "MIT", "kind": "npm"},
    "dayjs": {"pin": "npm dayjs@1.11.13", "version": "1.11.13", "subtree": "esm/locale", "ext": ".js", "licence": "MIT", "kind": "npm"},
    "mathjs": {"pin": "npm mathjs@13.2.0", "version": "13.2.0", "subtree": "lib/esm/function", "ext": ".js", "licence": "Apache-2.0", "kind": "npm"},
    "networkx": {"pin": "PyPI networkx==3.4.2", "version": "3.4.2", "subtree": "networkx/algorithms", "ext": ".py", "licence": "BSD-3-Clause", "kind": "pypi"},
    "pygments": {"pin": "PyPI pygments==2.18.0", "version": "2.18.0", "subtree": "pygments", "ext": ".py", "licence": "BSD-2-Clause", "kind": "pypi"},
    "django": {"pin": "PyPI django==5.1.3", "version": "5.1.3", "subtree": "django", "ext": ".py", "licence": "BSD-3-Clause", "kind": "pypi"},
    "lua": {"pin": "lua-5.4.7.tar.gz", "version": "5.4.7", "subtree": "src", "ext": ".h", "licence": "MIT", "kind": "tarball"},
}


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def collect_excluded_hashes_and_texts(literals_root: Path = LITERALS) -> tuple[set[str], set[str]]:
    """Collect SHA-256 hashes and exact program texts from all seen corpora so zero overlap can occur.
    Never reads any sealed holdout custody directory."""
    bad_hashes: set[str] = set()
    bad_texts: set[str] = set()

    def add_text(t: str) -> None:
        bad_texts.add(t)
        bad_hashes.add(sha256_bytes(t.encode("utf-8")))

    # Scale-v2 matched80 manifest hashes
    m_path = literals_root / "scale-v2" / "generated" / "manifest.json"
    if m_path.is_file():
        for row in json.loads(m_path.read_text(encoding="utf-8")).get("rows", []):
            if "sha256" in row:
                bad_hashes.add(row["sha256"])

    # All 59 seen corpora + sibling capacity folders
    json_sources = (
        literals_root / "capacity-boundary-v1" / "instances.json",
        literals_root / "capacity-diagnostic-v1" / "independent-eval" / "independent-instances.json",
        literals_root / "capacity-race-v1" / "boundary-instances.json",
        literals_root / "capacity-lagrangian-race-v1" / "public-instances.json",
        literals_root / "capacity-deficit-race-v1" / "instances-a.json",
    )
    for jp in json_sources:
        if not jp.is_file():
            continue
        data = json.loads(jp.read_text(encoding="utf-8"))
        corpora = data.get("corpora", data)
        vals = corpora.values() if isinstance(corpora, dict) else corpora
        for item in vals:
            if not isinstance(item, dict):
                continue
            for p in item.get("programs", []):
                if isinstance(p, str):
                    add_text(p)
            for f in item.get("files", []):
                if isinstance(f, dict) and "sha256" in f:
                    bad_hashes.add(f["sha256"])
    return bad_hashes, bad_texts


def verify_package_version(source: str, root: Path, spec: dict[str, str]) -> tuple[bool, str]:
    want = spec["version"]
    kind = spec["kind"]
    if kind == "npm":
        pj = root / "package.json"
        if not pj.is_file():
            return False, "missing package.json"
        got = str(json.loads(pj.read_text(encoding="utf-8")).get("version", ""))
        return (got == want), f"package.json version={got}"
    if kind == "pypi":
        for meta in root.glob("*.dist-info/METADATA"):
            for ln in meta.read_text(encoding="utf-8", errors="replace").splitlines():
                if ln.startswith("Version:"):
                    got = ln.split(":", 1)[1].strip()
                    return (got == want), f"METADATA version={got}"
        return False, "missing .dist-info/METADATA"
    if kind == "tarball":
        lua_h = root / "src" / "lua.h"
        if lua_h.is_file():
            txt = lua_h.read_text(encoding="utf-8", errors="replace")
            m_maj = re.search(r'#define\s+LUA_VERSION_MAJOR\s+"(\d+)"', txt)
            m_min = re.search(r'#define\s+LUA_VERSION_MINOR\s+"(\d+)"', txt)
            m_rel = re.search(r'#define\s+LUA_VERSION_RELEASE\s+"(\d+)"', txt)
            if m_maj and m_min and m_rel:
                got = f"{m_maj.group(1)}.{m_min.group(1)}.{m_rel.group(1)}"
                return (got == want), f"src/lua.h version={got}"
            if f'"{want}"' in txt or want in txt:
                return True, f"src/lua.h matches {want}"
        return False, f"lua.h does not confirm {want}"
    return False, f"unknown kind {kind}"


def list_eligible_dirs(
    root: Path,
    subtree: str,
    ext: str,
    byte_range: tuple[int, int],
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
            if not name.endswith(ext):
                continue
            raw = (Path(cur_dir) / name).read_bytes()
            if not (byte_range[0] <= len(raw) <= byte_range[1]):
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
        if rows:
            out[rel_dir] = rows
    return out


def block_rank_only(programs: list[str]) -> tuple[int, int]:
    """Compute ONLY alphabet size and best block rank across the two fixed fields (no bounds/trees)."""
    letters = sorted(set("".join(programs)))
    col = {c: i for i, c in enumerate(letters)}
    blocks = bc.forced_blocks_w2(programs)
    best_r = 0
    for prime, base in bc.FIELDS:
        vecs = []
        for b in blocks:
            v = [0] * len(letters)
            w = 1
            for ch in b:
                v[col[ch]] = (v[col[ch]] + w) % prime
                w = (w * base) % prime
            vecs.append(v)
        r = len(bc.reduced_rows(vecs, prime))
        if r > best_r:
            best_r = r
    return len(letters), best_r


def select_both_strata(
    source_roots: dict[str, Path],
    *,
    sources_spec: dict[str, dict[str, str]] = PINNED_SOURCES,
    verify_versions: bool = True,
    hard_target: int = HARD_TARGET_FAMILIES,
    hard_max_per_source: int = HARD_MAX_PER_SOURCE,
    ord_families_per_source: int = ORD_FAMILIES_PER_SOURCE,
    bad_hashes: set[str] | None = None,
    bad_texts: set[str] | None = None,
) -> dict[str, Any]:
    if bad_hashes is None or bad_texts is None:
        bad_hashes, bad_texts = collect_excluded_hashes_and_texts()

    selection_log: list[dict[str, Any]] = []
    drops: list[dict[str, str]] = []
    active_sources: list[str] = []
    source_dirs_hard: dict[str, dict[str, list[tuple[str, bytes, str]]]] = {}
    source_dirs_ord_full: dict[str, dict[str, list[tuple[str, bytes, str]]]] = {}

    for src, spec in sources_spec.items():
        if src not in source_roots:
            drops.append({"source": src, "reason": "not_provided"})
            continue
        root = source_roots[src]
        if verify_versions:
            ok, msg = verify_package_version(src, root, spec)
            if not ok:
                drops.append({"source": src, "reason": f"version_mismatch:{msg}"})
                continue
        d_hard = {
            d: rows
            for d, rows in list_eligible_dirs(root, spec["subtree"], spec["ext"], HARD_BYTES, bad_hashes, bad_texts).items()
            if len(rows) >= 6
        }
        d_full = {
            d: rows
            for d, rows in list_eligible_dirs(root, spec["subtree"], spec["ext"], ORD_DIR_BYTES, bad_hashes, bad_texts).items()
            if len(rows) >= 3
        }
        if not d_hard and not d_full:
            drops.append({"source": src, "reason": "no_eligible_directories"})
            continue
        active_sources.append(src)
        source_dirs_hard[src] = d_hard
        source_dirs_ord_full[src] = d_full

    # --- Stratum 1: Hard / Non-Saturated (r < |Sigma|), round-robin across shuffled sources ---
    order_rng = random.Random(f"{SEED_HARD}/order")
    rr_sources = list(active_sources)
    order_rng.shuffle(rr_sources)

    used_files: set[tuple[str, str]] = set()
    per_src_state: dict[str, dict[str, Any]] = {}
    for src in rr_sources:
        rng = random.Random(f"{SEED_HARD}/{src}")
        dirs_order = sorted(source_dirs_hard[src].keys())
        rng.shuffle(dirs_order)
        per_src_state[src] = {
            "rng": rng,
            "dirs_order": dirs_order,
            "turn": 0,
            "examined": 0,
            "accepted": 0,
            "exhausted": len(dirs_order) == 0,
        }

    hard_corpora: dict[str, dict[str, Any]] = {}
    caps_to_try = [hard_max_per_source]
    if HARD_OVERFLOW_MAX_PER_SOURCE > hard_max_per_source:
        caps_to_try.append(HARD_OVERFLOW_MAX_PER_SOURCE)

    for active_cap in caps_to_try:
        while len(hard_corpora) < hard_target:
            progressed = False
            for src in rr_sources:
                if len(hard_corpora) >= hard_target:
                    break
                st = per_src_state[src]
                if st["exhausted"] or st["accepted"] >= active_cap or st["examined"] >= HARD_MAX_EXAMINED_PER_SOURCE:
                    continue
                dirs_order = st["dirs_order"]
                found_cand = None
                attempts = 0
                max_attempts = 50 * len(dirs_order)
                while attempts < max_attempts:
                    dname = dirs_order[st["turn"] % len(dirs_order)]
                    st["turn"] += 1
                    attempts += 1
                    size = st["rng"].choice(FAMILY_SIZES)
                    avail = [r for r in source_dirs_hard[src][dname] if (src, r[0]) not in used_files]
                    if len(avail) < size:
                        continue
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
                alpha, rank = block_rank_only(progs)
                accepted = rank < alpha
                cid = None
                if accepted:
                    st["accepted"] += 1
                    cid = f"H{len(hard_corpora) + 1:02d}"
                    hard_corpora[cid] = {
                        "stratum": "hard_non_saturated",
                        "source": src,
                        "pin": sources_spec[src]["pin"],
                        "licence": sources_spec[src]["licence"],
                        "directory": dname,
                        "alphabet": alpha,
                        "rank": rank,
                        "files": [{"path": p, "bytes": len(raw), "sha256": h} for p, raw, h in chosen],
                        "programs": progs,
                    }
                selection_log.append(
                    {
                        "stratum": "hard_non_saturated",
                        "pass_cap": active_cap,
                        "source": src,
                        "directory": dname,
                        "files": [{"path": p, "bytes": len(raw), "sha256": h} for p, raw, h in chosen],
                        "alphabet": alpha,
                        "rank": rank,
                        "accepted": accepted,
                        "corpus_id": cid,
                        "reason": "r_lt_alphabet" if accepted else "saturated",
                    }
                )
            if not progressed:
                break
        if len(hard_corpora) >= hard_target:
            break

    # --- Stratum 2: Separately Frozen Ordinary-Directory Stratum (NO rank filter, file-disjoint from Stratum 1!) ---
    ord_corpora: dict[str, dict[str, Any]] = {}
    ord_fam_idx = 0
    ord_dir_idx = 0
    for src in sorted(active_sources):
        rng = random.Random(f"{SEED_ORDINARY}/{src}")
        # 2a. Unfiltered ordinary sibling-file families (no rank check!)
        dirs_order = sorted(source_dirs_hard[src].keys())
        rng.shuffle(dirs_order)
        got = 0
        turn = 0
        while got < ord_families_per_source and dirs_order and turn < 50 * len(dirs_order):
            dname = dirs_order[turn % len(dirs_order)]
            turn += 1
            size = rng.choice(FAMILY_SIZES)
            avail = [r for r in source_dirs_hard[src][dname] if (src, r[0]) not in used_files]
            if len(avail) < size:
                continue
            start = rng.randrange(len(avail) - size + 1)
            chosen = avail[start : start + size]
            if len({r[1] for r in chosen}) < size:
                continue
            for rel_p, _, _ in chosen:
                used_files.add((src, rel_p))
            ord_fam_idx += 1
            got += 1
            cid = f"OF{ord_fam_idx:02d}"
            progs = [raw.decode("utf-8") for _, raw, _ in chosen]
            ord_corpora[cid] = {
                "stratum": "ordinary_family",
                "source": src,
                "pin": sources_spec[src]["pin"],
                "licence": sources_spec[src]["licence"],
                "directory": dname,
                "files": [{"path": p, "bytes": len(raw), "sha256": h} for p, raw, h in chosen],
                "programs": progs,
            }

        # 2b. Full ordinary directory (1 per source, disjoint from Stratum 1 + OF families)
        full_dirs = sorted(source_dirs_ord_full[src].keys())
        rng.shuffle(full_dirs)
        for dname in full_dirs:
            avail = [r for r in source_dirs_ord_full[src][dname] if (src, r[0]) not in used_files]
            if len(avail) < 3:
                continue
            chosen = avail[:ORD_DIR_MAX_FILES]
            if len({r[1] for r in chosen}) < 3:
                continue
            for rel_p, _, _ in chosen:
                used_files.add((src, rel_p))
            ord_dir_idx += 1
            cid = f"OD{ord_dir_idx:02d}"
            progs = [raw.decode("utf-8") for _, raw, _ in chosen]
            ord_corpora[cid] = {
                "stratum": "ordinary_directory",
                "source": src,
                "pin": sources_spec[src]["pin"],
                "licence": sources_spec[src]["licence"],
                "directory": dname,
                "files": [{"path": p, "bytes": len(raw), "sha256": h} for p, raw, h in chosen],
                "programs": progs,
            }
            break

    return {
        "hard": {
            "schema": "bits-fresh-panel-hard/v1",
            "seed": SEED_HARD,
            "target_count": hard_target,
            "selected_count": len(hard_corpora),
            "drops": drops,
            "corpora": hard_corpora,
        },
        "ordinary": {
            "schema": "bits-fresh-panel-ordinary/v1",
            "seed": SEED_ORDINARY,
            "selected_count": len(ord_corpora),
            "ordinary_families": ord_fam_idx,
            "ordinary_directories": ord_dir_idx,
            "drops": drops,
            "corpora": ord_corpora,
        },
        "selection_log": selection_log,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", action="append", default=[], help="name=/path/to/extracted/package")
    parser.add_argument("--out-dir", required=True, type=Path, help="Output directory for frozen panel files")
    parser.add_argument("--allow-unverified-fixture", action="store_true", help="ONLY for synthetic unit tests")
    args = parser.parse_args()

    roots: dict[str, Path] = {}
    for item in args.source:
        name, path_s = item.split("=", 1)
        roots[name] = Path(path_s).resolve()

    res = select_both_strata(roots, verify_versions=not args.allow_unverified_fixture)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "instances-hard.json").write_text(json.dumps(res["hard"], indent=1, ensure_ascii=True) + "\n", encoding="utf-8")
    (args.out_dir / "instances-ordinary.json").write_text(json.dumps(res["ordinary"], indent=1, ensure_ascii=True) + "\n", encoding="utf-8")
    (args.out_dir / "selection-log.json").write_text(json.dumps(res["selection_log"], indent=1, ensure_ascii=True) + "\n", encoding="utf-8")
    print(json.dumps({"hard_selected": res["hard"]["selected_count"], "ordinary_selected": res["ordinary"]["selected_count"], "drops": res["hard"]["drops"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
