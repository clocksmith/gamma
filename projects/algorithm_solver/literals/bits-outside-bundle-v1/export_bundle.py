#!/usr/bin/env python3
"""Export a self-contained, Zero-Git outside-reader verification tarball for BITS Paper 1 & Paper 2.

Exports ONLY the pinned inputs required by Paper 1 (Three Objectives @ gamma cdeeabb9f +
ouroboros 6755e91b) and Paper 2 (Six-Bit @ gamma b1b6c5f16 + 59ff0441 + cdeeabb9f), plus
gamma_core @ 7e9d8abff for A1b lineage disjointness.

Guarantees:
- Never modifies any frozen file or SHA256SUMS* manifest.
- Records exact provenance (repo, commit SHA, git ls-tree blob SHA-1 OID, SHA-256, bytes)
  in BUNDLE-MANIFEST.json, PIN-MANIFEST.json, objective-holdout-v1/COMMIT-TREE-SHA256.json,
  and SHA256SUMS-BUNDLE.
- Strips every .git directory and .git* metadata file from the exported tarball.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent

GAMMA_PIN_MAIN = "cdeeabb9fdd5775fec2d293e9e938bb7c2d54d2d"
GAMMA_PIN_SIXBIT_CERT = "b1b6c5f1674584307891d52c1c72df9c19c86100"
GAMMA_PIN_MATCHED80 = "59ff04415ff2afd04ff2ed451340f4f02852bf18"
GAMMA_PIN_CORE = "7e9d8abff"
OUROBOROS_PIN = "6755e91b"

TIMESTAMP_COMMITS = ("96423fc63", "f24954812", "54f4ca1f9", "9d7d54b9e", "d12125387")

# Exact scoped subtrees exported verbatim from gamma@cdeeabb9f (Paper 1 + Paper 2).
GAMMA_MAIN_SUBTREES = (
    "projects/algorithm_solver/literals/objective-holdout-v1",
    "projects/algorithm_solver/literals/closure-holdout-v1",
    "projects/algorithm_solver/literals/codenet-replication-v1",
    "projects/algorithm_solver/literals/fixed-source-v3",
    "projects/algorithm_solver/literals/scaling-v1",
    "projects/algorithm_solver/literals/frozen-js-transfer-v1",
    "projects/algorithm_solver/literals/sources",
    "projects/algorithm_solver/literals/guides-qualified-v1",
    "projects/algorithm_solver/literals/clusters-v1",
    "projects/algorithm_solver/literals/witness-scaling-v1",
    "projects/algorithm_solver/literals/a1a-fixed-budget-v1",
    "projects/algorithm_solver/literals/a2-recursive-frames-v1",
    "projects/algorithm_solver/literals/ast-shared-definitions-dev-v1",
    "projects/algorithm_solver/literals/b3-dict64-transfer-v1",
    "projects/algorithm_solver/literals/b3-copy-sort-audit-v1",
    "projects/algorithm_solver/literals/a1b-horizon-sizing-v1",
    "projects/algorithm_solver/literals/matched80-v1",
    "projects/algorithm_solver/literals/scale-v2",
    "projects/algorithm_solver/literals/sixbit-v1",
    "projects/algorithm_solver/literals/bits-reproduce-v1",
    "projects/algorithm_solver/literals/bits-reproduce-v2",
    "projects/algorithm_solver/literals/bits-envelope-v1",
    "projects/algorithm_solver/literals/witness-coverage-v1",
    "projects/algorithm_solver/literals/witness-coverage-addendum-v1",
    "projects/algorithm_solver/literals/witness-newline-sensitivity-v1",
    "projects/algorithm_solver/literals/capacity-diagnostic-v1",
    "projects/algorithm_solver/literals/capacity-race-v1",
    "projects/algorithm_solver/literals/capacity-theorems-v1",
    "projects/algorithm_solver/literals/capacity-complexity-v1",
    "projects/algorithm_solver/literals/capacity-boundary-v1",
    "projects/algorithm_solver/literals/capacity-kernel-audit-v1",
    "projects/algorithm_solver/literals/capacity-lagrangian-race-v1",
    "projects/algorithm_solver/literals/capacity-deficit-v1",
    "projects/algorithm_solver/literals/capacity-deficit-race-v1",
    "projects/algorithm_solver/literals/capacity-ladder-v1",
    "projects/algorithm_solver/literals/checks.py",
    "projects/algorithm_solver/literals/checks_manifest.json",
    "projects/algorithm_solver/catalogue/authored",
    "projects/algorithm_solver/contracts",
)

# Exact scoped subtrees exported verbatim from gamma@cdeeabb9f for Six-Bit-only release (`--scope sixbit`).
GAMMA_SIXBIT_MAIN_SUBTREES = (
    "projects/algorithm_solver/literals/matched80-v1",
    "projects/algorithm_solver/literals/scale-v2/generated",
    "projects/algorithm_solver/literals/scale-v2/qualification",
    "projects/algorithm_solver/literals/scale-v2/qualification-rerun-v1",
    "projects/algorithm_solver/literals/sixbit-v1",
    "projects/algorithm_solver/literals/bits-reproduce-v1",
    "projects/algorithm_solver/literals/bits-reproduce-v2",
    "projects/algorithm_solver/literals/bits-envelope-v1",
    "projects/algorithm_solver/literals/witness-coverage-v1",
    "projects/algorithm_solver/literals/witness-coverage-addendum-v1",
    "projects/algorithm_solver/literals/witness-newline-sensitivity-v1",
    "projects/algorithm_solver/literals/capacity-diagnostic-v1",
    "projects/algorithm_solver/literals/capacity-race-v1",
    "projects/algorithm_solver/literals/capacity-theorems-v1",
    "projects/algorithm_solver/literals/capacity-complexity-v1",
    "projects/algorithm_solver/literals/capacity-boundary-v1",
    "projects/algorithm_solver/literals/capacity-kernel-audit-v1",
    "projects/algorithm_solver/literals/capacity-lagrangian-race-v1",
    "projects/algorithm_solver/literals/capacity-deficit-v1",
    "projects/algorithm_solver/literals/capacity-deficit-race-v1",
    "projects/algorithm_solver/literals/capacity-ladder-v1",
)

GAMMA_SIXBIT_UNFROZEN_DRIVERS = (
    "projects/algorithm_solver/literals/sixbit-v1/independent-verifier/check.py",
)

# Exact unfrozen replay drivers overlaid from current gamma checkout so zero-Git verification
# works without touching any frozen file or SHA256SUMS manifest.
GAMMA_UNFROZEN_DRIVERS = (
    "projects/algorithm_solver/literals/objective-holdout-v1/replay.py",
    "projects/algorithm_solver/literals/a2-recursive-frames-v1/replay.py",
    "projects/algorithm_solver/literals/b3-dict64-transfer-v1/replay.py",
    "projects/algorithm_solver/literals/b3-dict64-transfer-v1/cohort_loader.py",
    "projects/algorithm_solver/literals/a1b-horizon-sizing-v1/archive_grid.py",
    "projects/algorithm_solver/literals/a1b-horizon-sizing-v1/calibration_corpora.py",
    "projects/algorithm_solver/literals/sixbit-v1/independent-verifier/check.py",
)

GAMMA_SIXBIT_CERT_SUBTREES = (
    "projects/algorithm_solver/literals/bits-reproduce-v1",
    "projects/algorithm_solver/literals/capacity-diagnostic-v1",
    "projects/algorithm_solver/literals/capacity-race-v1",
    "projects/algorithm_solver/literals/capacity-theorems-v1",
    "projects/algorithm_solver/literals/capacity-complexity-v1",
    "projects/algorithm_solver/literals/capacity-boundary-v1",
    "projects/algorithm_solver/literals/capacity-kernel-audit-v1",
    "projects/algorithm_solver/literals/capacity-lagrangian-race-v1",
    "projects/algorithm_solver/literals/capacity-deficit-v1",
    "projects/algorithm_solver/literals/capacity-deficit-race-v1",
    "projects/algorithm_solver/literals/capacity-ladder-v1",
    "projects/algorithm_solver/literals/witness-coverage-v1",
    "projects/algorithm_solver/literals/witness-coverage-addendum-v1",
)

GAMMA_MATCHED80_SUBTREES = (
    "projects/algorithm_solver/literals/matched80-v1",
    "projects/algorithm_solver/literals/scale-v2/generated",
    "projects/algorithm_solver/literals/scale-v2/qualification",
    "projects/algorithm_solver/literals/scale-v2/qualification-rerun-v1",
    "projects/algorithm_solver/literals/sixbit-v1",
)

OUROBOROS_PAPER_SUBTREES = (
    "docs/private/gamma/papers/bits-three-objectives",
    "docs/private/gamma/papers/bits-sixbit-capacity-and-certificates",
)

OUROBOROS_UNFROZEN_DRIVERS = (
    "docs/private/gamma/papers/bits-three-objectives/make_closeout.py",
    "docs/private/gamma/papers/bits-three-objectives/make_data.py",
)

# Exact 11 derived .gitignore'd chain files read by Paper 1's make_data.py:268-279,326
# (generated under codenet-replication-v1/FREEZE.md; exported explicitly under
# `untracked_derived_inputs` in BUNDLE-MANIFEST.json with SHA-256 provenance).
GAMMA_DERIVED_CODENET_CHAINS = (
    "projects/algorithm_solver/literals/codenet-replication-v1/chains/primary/s1-whole/both-L16-bpe.txt",
    "projects/algorithm_solver/literals/codenet-replication-v1/chains/primary/s1-whole/both-L16-greedy-byte.txt",
    "projects/algorithm_solver/literals/codenet-replication-v1/chains/primary/p2-nowhole/both-L16-greedy-byte.txt",
    "projects/algorithm_solver/literals/codenet-replication-v1/chains/primary/s1-whole/both-L16-greedtok.txt",
    "projects/algorithm_solver/literals/codenet-replication-v1/chains/primary/s1-whole/both-L16-pathpiece.txt",
    "projects/algorithm_solver/literals/codenet-replication-v1/chains/primary/s1-whole/both-L8-bpe.txt",
    "projects/algorithm_solver/literals/codenet-replication-v1/chains/primary/s1-whole/both-L8-greedy-entry.txt",
    "projects/algorithm_solver/literals/codenet-replication-v1/chains/primary/s1-whole/both-L8-greedy-byte.txt",
    "projects/algorithm_solver/literals/codenet-replication-v1/chains/primary/s1-whole/both-L32-bpe.txt",
    "projects/algorithm_solver/literals/codenet-replication-v1/chains/primary/s1-whole/both-L32-greedy-entry.txt",
    "projects/algorithm_solver/literals/codenet-replication-v1/chains/primary/s1-whole/both-L32-greedy-byte.txt",
)


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def git_blob_sha1(raw: bytes) -> str:
    return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()


def git_out(repo: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True)


def git_resolve_commit(repo: Path, rev: str) -> str:
    return git_out(repo, "rev-parse", f"{rev}^{{commit}}").strip()


def export_git_subtrees(
    repo: Path,
    commit: str,
    subtrees: tuple[str, ...],
    dest_dir: Path,
    *,
    only_suffix: str | None = None,
) -> dict[str, dict[str, Any]]:
    """Export exact tracked paths via `git ls-tree` + `git cat-file --batch`, recording OID + SHA-256."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    ls_raw = git_out(repo, "ls-tree", "-r", commit, "--", *subtrees)
    entries: list[tuple[str, str]] = []
    for line in ls_raw.splitlines():
        if not line.strip():
            continue
        meta_part, rel = line.split("\t", 1)
        _mode, kind, oid = meta_part.split()
        if kind != "blob":
            continue
        if Path(rel).name.startswith(".git"):
            continue
        if only_suffix and not rel.endswith(only_suffix):
            continue
        entries.append((oid, rel))

    batch_in = "".join(f"{oid}\n" for oid, _ in entries).encode("utf-8")
    proc = subprocess.run(
        ["git", "-C", str(repo), "cat-file", "--batch"],
        input=batch_in,
        capture_output=True,
        check=True,
    )
    buf = proc.stdout
    pos = 0
    files_meta: dict[str, dict[str, Any]] = {}
    for oid, rel in entries:
        nl = buf.index(b"\n", pos)
        header = buf[pos:nl].decode("utf-8").split()
        got_oid, kind, size_str = header[0], header[1], header[2]
        assert got_oid == oid and kind == "blob", f"Unexpected cat-file header for {rel}: {header}"
        size = int(size_str)
        pos = nl + 1
        raw = buf[pos : pos + size]
        pos += size + 1
        assert git_blob_sha1(raw) == oid, f"Blob OID mismatch on export: {rel}"
        out_path = dest_dir / rel
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(raw)
        files_meta[rel] = {
            "sha256": sha256_bytes(raw),
            "git_blob_sha1": oid,
            "bytes": size,
        }
    return files_meta


def write_objective_holdout_tree_receipt(
    gamma_repo: Path,
    gamma_commit: str,
    gamma_export_root: Path,
    main_files_meta: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    oh_rel = "projects/algorithm_solver/literals/objective-holdout-v1"
    oh_dir = gamma_export_root / oh_rel
    frozen_lines = [
        ln.strip()
        for ln in (oh_dir / "SHA256SUMS-FROZEN").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    files_map: dict[str, dict[str, Any]] = {}
    for line in frozen_lines:
        expected_sha256, rel = line.split(None, 1)
        rel = rel.strip()
        full_rel = f"{oh_rel}/{rel}"
        assert full_rel in main_files_meta, f"Frozen file not tracked at {gamma_commit}: {full_rel}"
        meta = main_files_meta[full_rel]
        assert meta["sha256"] == expected_sha256, f"Frozen SHA-256 mismatch for {full_rel}"
        files_map[rel] = dict(meta)
    assert len(files_map) == 34, f"Expected 34 frozen files, got {len(files_map)}"
    receipt = {
        "schema": "bits-objective-holdout-tree-receipt-v1",
        "repo": "clocksmith/gamma",
        "commit": gamma_commit,
        "tracked_by_git_ls_tree": True,
        "frozen_file_count": len(files_map),
        "files": files_map,
    }
    (oh_dir / "COMMIT-TREE-SHA256.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return receipt


def build_bundle(
    gamma_repo: Path,
    ouroboros_repo: Path,
    output_tarball: Path,
    *,
    scope: str = "all",
    stage_dir: Path | None = None,
) -> dict[str, Any]:
    if scope not in ("all", "sixbit"):
        raise ValueError(f"Unsupported scope: {scope!r} (expected 'all' or 'sixbit')")
    sixbit_only = scope == "sixbit"
    arc_top = "sixbit-outside-bundle-v1" if sixbit_only else "bits-outside-bundle-v1"

    gamma_main_sha = git_resolve_commit(gamma_repo, GAMMA_PIN_MAIN)
    gamma_cert_sha = git_resolve_commit(gamma_repo, GAMMA_PIN_SIXBIT_CERT)
    gamma_m80_sha = git_resolve_commit(gamma_repo, GAMMA_PIN_MATCHED80)
    gamma_core_sha = None if sixbit_only else git_resolve_commit(gamma_repo, GAMMA_PIN_CORE)
    ouro_sha = git_resolve_commit(ouroboros_repo, OUROBOROS_PIN)

    commit_timestamps = {
        short_sha: git_out(gamma_repo, "show", "-s", "--format=%cI", short_sha).strip()
        for short_sha in TIMESTAMP_COMMITS
    }

    tmp_ctx = tempfile.TemporaryDirectory(prefix="bits-outside-bundle-stage-") if stage_dir is None else None
    try:
        root = Path(tmp_ctx.name) / arc_top if tmp_ctx is not None else stage_dir / arc_top
        if root.exists():
            shutil.rmtree(root)
        root.mkdir(parents=True)

        gamma_dest = root / "gamma"
        pin_cert_dest = root / "pins" / "gamma_b1b6c5f16"
        pin_m80_dest = root / "pins" / "gamma_59ff0441"
        pin_core_dest = root / "pins" / "gamma_core_7e9d8abff"
        ouro_dest = root / "ouroboros"

        main_subtrees = GAMMA_SIXBIT_MAIN_SUBTREES if sixbit_only else GAMMA_MAIN_SUBTREES
        print(f"Exporting gamma@cdeeabb9f scoped subtrees (scope={scope})...", file=sys.stderr, flush=True)
        main_meta = export_git_subtrees(gamma_repo, gamma_main_sha, main_subtrees, gamma_dest)
        print(f"  {len(main_meta)} files exported", file=sys.stderr, flush=True)

        print("Exporting gamma@b1b6c5f16 Six-Bit certificate subtrees...", file=sys.stderr, flush=True)
        cert_meta = export_git_subtrees(gamma_repo, gamma_cert_sha, GAMMA_SIXBIT_CERT_SUBTREES, pin_cert_dest)
        (pin_cert_dest / "PIN-MANIFEST.json").write_text(
            json.dumps(
                {"schema": "bits-pin-manifest-v1", "repo": "clocksmith/gamma", "commit": gamma_cert_sha, "files": cert_meta},
                indent=2,
                sort_keys=True,
            ) + "\n",
            encoding="utf-8",
        )
        print(f"  {len(cert_meta)} files exported", file=sys.stderr, flush=True)

        print("Exporting gamma@59ff0441 matched80/sixbit subtrees...", file=sys.stderr, flush=True)
        m80_meta = export_git_subtrees(gamma_repo, gamma_m80_sha, GAMMA_MATCHED80_SUBTREES, pin_m80_dest)
        (pin_m80_dest / "PIN-MANIFEST.json").write_text(
            json.dumps(
                {"schema": "bits-pin-manifest-v1", "repo": "clocksmith/gamma", "commit": gamma_m80_sha, "files": m80_meta},
                indent=2,
                sort_keys=True,
            ) + "\n",
            encoding="utf-8",
        )
        print(f"  {len(m80_meta)} files exported", file=sys.stderr, flush=True)

        core_meta: dict[str, dict[str, Any]] = {}
        if not sixbit_only and gamma_core_sha is not None:
            print("Exporting gamma@7e9d8abff gamma/**/*.py...", file=sys.stderr, flush=True)
            core_meta = export_git_subtrees(
                gamma_repo, gamma_core_sha, ("gamma",), pin_core_dest, only_suffix=".py"
            )
            (pin_core_dest / "PIN-MANIFEST.json").write_text(
                json.dumps(
                    {"schema": "bits-pin-manifest-v1", "repo": "clocksmith/gamma", "commit": gamma_core_sha, "files": core_meta},
                    indent=2,
                    sort_keys=True,
                ) + "\n",
                encoding="utf-8",
            )
            print(f"  {len(core_meta)} files exported", file=sys.stderr, flush=True)

        paper_subtrees = (
            ("docs/private/gamma/papers/bits-sixbit-capacity-and-certificates",)
            if sixbit_only
            else OUROBOROS_PAPER_SUBTREES
        )
        print(f"Exporting ouroboros@6755e91b paper subtrees (scope={scope})...", file=sys.stderr, flush=True)
        ouro_meta = export_git_subtrees(ouroboros_repo, ouro_sha, paper_subtrees, ouro_dest)
        print(f"  {len(ouro_meta)} files exported", file=sys.stderr, flush=True)

        # Write objective-holdout-v1 Git tree provenance receipt ONLY when Paper 1 is in scope
        oh_receipt = None
        if not sixbit_only:
            oh_receipt = write_objective_holdout_tree_receipt(gamma_repo, gamma_main_sha, gamma_dest, main_meta)

        # Overlay ONLY unfrozen zero-Git-compatible drivers (never touches any frozen file or SHA256SUMS*)
        overlaid_drivers: dict[str, dict[str, Any]] = {}
        gamma_drivers = GAMMA_SIXBIT_UNFROZEN_DRIVERS if sixbit_only else GAMMA_UNFROZEN_DRIVERS
        for rel in gamma_drivers:
            src = gamma_repo / rel
            dst = gamma_dest / rel
            raw = src.read_bytes()
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(raw)
            overlaid_drivers[f"gamma/{rel}"] = {
                "sha256": sha256_bytes(raw),
                "bytes": len(raw),
                "frozen": False,
                "reason": "zero-Git-compatible unfrozen replay driver",
            }
        if not sixbit_only:
            for rel in OUROBOROS_UNFROZEN_DRIVERS:
                src = ouroboros_repo / rel
                dst = ouro_dest / rel
                raw = src.read_bytes()
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(raw)
                overlaid_drivers[f"ouroboros/{rel}"] = {
                    "sha256": sha256_bytes(raw),
                    "bytes": len(raw),
                    "frozen": False,
                    "reason": "zero-Git-compatible unfrozen manuscript generator",
                }

        # Export the 11 .gitignore'd CodeNet chain files ONLY when Paper 1 is in scope
        untracked_derived_inputs: dict[str, dict[str, Any]] = {}
        if not sixbit_only:
            for rel in GAMMA_DERIVED_CODENET_CHAINS:
                src = gamma_repo / rel
                if not src.is_file():
                    raise FileNotFoundError(f"Required derived chain artifact missing: {src}")
                dst = gamma_dest / rel
                raw = src.read_bytes()
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(raw)
                untracked_derived_inputs[f"gamma/{rel}"] = {
                    "sha256": sha256_bytes(raw),
                    "bytes": len(raw),
                    "tracked_in_git": False,
                    "provenance": "derived under codenet-replication-v1/FREEZE.md (.gitignore'd chains/ directory); required by Paper 1 make_data.py posthoc_rivals()",
                }

        # Copy top-level zero-Git verifier scripts and reader guides into bundle root
        helpers = (
            ("verify_bundle.py", "verify_matched80_bundle.py", "SIXBIT_OUTSIDE_READER.md", "README.md")
            if sixbit_only
            else ("verify_bundle.py", "verify_matched80_bundle.py", "README.md", "SIXBIT_OUTSIDE_READER.md")
        )
        for helper_name in helpers:
            src = HERE / helper_name
            if src.exists():
                shutil.copy2(src, root / helper_name)

        # Verify zero .git* paths exist anywhere under root
        leaked_git = [str(p.relative_to(root)) for p in root.rglob(".git*")]
        if leaked_git:
            raise RuntimeError(f"Git metadata leaked into bundle: {leaked_git[:10]}")

        pins_block: dict[str, Any] = {
            "gamma_main": {
                "repo": "clocksmith/gamma",
                "commit": gamma_main_sha,
                "export_prefix": "gamma",
                "file_count": len(main_meta),
                "files": main_meta,
            },
            "gamma_b1b6c5f16": {
                "repo": "clocksmith/gamma",
                "commit": gamma_cert_sha,
                "export_prefix": "pins/gamma_b1b6c5f16",
                "file_count": len(cert_meta),
            },
            "gamma_59ff0441": {
                "repo": "clocksmith/gamma",
                "commit": gamma_m80_sha,
                "export_prefix": "pins/gamma_59ff0441",
                "file_count": len(m80_meta),
            },
            "ouroboros_papers": {
                "repo": "clocksmith/ouroboros",
                "commit": ouro_sha,
                "export_prefix": "ouroboros",
                "file_count": len(ouro_meta),
            },
        }
        if not sixbit_only and gamma_core_sha is not None:
            pins_block["gamma_core_7e9d8abff"] = {
                "repo": "clocksmith/gamma",
                "commit": gamma_core_sha,
                "export_prefix": "pins/gamma_core_7e9d8abff",
                "file_count": len(core_meta),
            }

        bundle_manifest = {
            "schema": "bits-outside-reader-bundle-manifest-v1",
            "scope": scope,
            "zero_git_verified": True,
            "commit_timestamps": commit_timestamps,
            "objective_holdout_tree_receipt_files": 0 if oh_receipt is None else oh_receipt["frozen_file_count"],
            "pins": pins_block,
            "unfrozen_drivers_overlaid": overlaid_drivers,
            "untracked_derived_inputs": untracked_derived_inputs,
        }
        (root / "BUNDLE-MANIFEST.json").write_text(
            json.dumps(bundle_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

        # Write SHA256SUMS-BUNDLE covering every file in the bundle (excluding SHA256SUMS-BUNDLE itself)
        sum_lines: list[str] = []
        total_bytes = 0
        for p in sorted(root.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(root).as_posix()
            if rel == "SHA256SUMS-BUNDLE":
                continue
            raw = p.read_bytes()
            total_bytes += len(raw)
            sum_lines.append(f"{sha256_bytes(raw)}  {rel}")
        (root / "SHA256SUMS-BUNDLE").write_text("\n".join(sum_lines) + "\n", encoding="utf-8")

        output_tarball.parent.mkdir(parents=True, exist_ok=True)
        print(f"Packing tarball {output_tarball} ({len(sum_lines)} files, {total_bytes/1024/1024:.1f} MiB raw)...", file=sys.stderr, flush=True)
        with tarfile.open(output_tarball, "w:gz") as tf:
            tf.add(root, arcname=arc_top)

        tar_sha = sha256_bytes(output_tarball.read_bytes())
        tar_size = output_tarball.stat().st_size
        return {
            "scope": scope,
            "tarball": str(output_tarball),
            "tarball_sha256": tar_sha,
            "tarball_bytes": tar_size,
            "raw_files": len(sum_lines),
            "raw_bytes": total_bytes,
            "pins": {k: v["commit"] for k, v in bundle_manifest["pins"].items()},
        }
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gamma", required=True, type=Path, help="Path to local gamma Git repository")
    parser.add_argument("--ouroboros", required=True, type=Path, help="Path to local ouroboros Git repository")
    parser.add_argument("--output", required=True, type=Path, help="Destination .tar.gz path")
    parser.add_argument("--scope", choices=("all", "sixbit"), default="all", help="Export full bundle ('all') or standalone Six-Bit release ('sixbit')")
    args = parser.parse_args()
    receipt = build_bundle(args.gamma.resolve(), args.ouroboros.resolve(), args.output.resolve(), scope=args.scope)
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
