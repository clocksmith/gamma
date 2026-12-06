#!/usr/bin/env python3
"""Cross-domain fixed-slot (64 / 128 / 256) delivery benchmark using the exact
frozen `sixbit-delivery-v1` encoders, SBX1 random-access archives, and Zstandard
controls (`zstd -3` and `zstd -19`), with 100% byte-for-byte decode checks.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
from typing import Any

HERE = Path(__file__).resolve().parent
LITERALS = HERE.parent
DELIVERY_DIR = LITERALS / "sixbit-delivery-v1"
sys.path.insert(0, str(DELIVERY_DIR))

import archive  # noqa: E402
import method  # noqa: E402

CAPS = (64, 128, 256)
MAX_FILES_PER_SPLIT = 60
MAX_BYTES_PER_SPLIT = 900_000


def load_domain_splits(raw_root: Path) -> list[dict[str, Any]]:
    """Build strictly file/work/family-disjoint train vs unseen splits across 5 domains."""
    domains: list[dict[str, Any]] = []

    def gather(paths: list[Path], limit_files: int = MAX_FILES_PER_SPLIT, limit_bytes: int = MAX_BYTES_PER_SPLIT) -> tuple[list[str], list[bytes]]:
        names, data = [], []
        tot = 0
        for p in sorted(paths):
            raw = p.read_bytes()
            if not raw:
                continue
            if len(names) >= limit_files or (tot + len(raw) > limit_bytes and len(names) >= 4):
                break
            names.append(p.name)
            data.append(raw)
            tot += len(raw)
        return names, data

    # 1. Classic Literature (Shakespeare+P&P+S&S+Candide train vs Emma+MobyDick+Verwandlung+Faust unseen)
    domains.append({
        "domain": "literature",
        "train": gather(list((raw_root / "literature/train").glob("*.txt"))),
        "unseen": gather(list((raw_root / "literature/unseen").glob("*.txt"))),
    })
    # 2. Wikipedia XML (distinct article sets)
    domains.append({
        "domain": "wikipedia_xml",
        "train": gather(list((raw_root / "wikipedia_xml/train").glob("*.xml"))),
        "unseen": gather(list((raw_root / "wikipedia_xml/unseen").glob("*.xml"))),
    })
    # 3. Structured JSON Schemas & HTML Specs (distinct specs)
    domains.append({
        "domain": "json_html",
        "train": gather(list((raw_root / "json_html/train").glob("*"))),
        "unseen": gather(list((raw_root / "json_html/unseen").glob("*"))),
    })
    # 4. IETF RFC Plain-Text Specs (disjoint RFC numbers)
    domains.append({
        "domain": "ietf_rfcs",
        "train": gather(list((raw_root / "ietf_rfcs/train").glob("*.txt"))),
        "unseen": gather(list((raw_root / "ietf_rfcs/unseen").glob("*.txt"))),
    })
    # 5. Bioinformatics FASTA (DNA + Protein families combined across disjoint organisms/families)
    bio_train = list((raw_root / "fasta/dna_train").glob("*.fasta")) + list((raw_root / "fasta/protein_train").glob("*.fasta"))
    bio_unseen = list((raw_root / "fasta/dna_unseen").glob("*.fasta")) + list((raw_root / "fasta/protein_unseen").glob("*.fasta"))
    domains.append({
        "domain": "fasta",
        "train": gather(bio_train),
        "unseen": gather(bio_unseen),
    })
    return domains


def run_domain(spec: dict[str, Any]) -> dict[str, Any]:
    domain = spec["domain"]
    tr_names, tr_raw = spec["train"]
    un_names, un_raw = spec["unseen"]
    tr_bytes = sum(len(x) for x in tr_raw)
    un_bytes = sum(len(x) for x in un_raw)
    print(f"\n=== Delivery domain: {domain} (train {len(tr_raw)} files / {tr_bytes:,} B; unseen {len(un_raw)} files / {un_bytes:,} B) ===", flush=True)

    t0 = time.perf_counter()
    vocab = method.train(tr_raw)
    train_s = round(time.perf_counter() - t0, 3)

    z3 = archive.zstd_score(un_names, un_raw, 3)
    z19 = archive.zstd_score(un_names, un_raw, 19)

    by_cap: dict[str, Any] = {}
    for cap in CAPS:
        frozen_plans = method.fit(tr_raw, vocab, cap)
        adapted_plans = method.fit(un_raw, vocab, cap)

        def eval_plans(plans: dict[str, method.Plan]) -> dict[str, Any]:
            cache: dict[method.Plan, dict[str, Any]] = {}
            out: dict[str, Any] = {}
            for arm_name in ("bpe_exact", "bpe_native", "ordinary_tokens", "sixbit_tokens", "ordinary_bytes", "sixbit_bytes"):
                plan = plans[arm_name]
                if plan not in cache:
                    parses = method.encode(un_raw, vocab, plan)
                    sc = archive.score(un_names, un_raw, vocab.entries, plan.ids, parses)
                    mean_entry_len = round(sum(len(vocab.entries[i]) for i in plan.ids) / max(1, len(plan.ids)), 3)
                    cache[plan] = {
                        "tokens": sc["tokens"],
                        "escaped_bytes": sc["escaped_bytes"],
                        "emitted_pieces": sc["tokens"] - sc["escaped_bytes"],
                        "standalone_bytes": sc["standalone_bytes"],
                        "installed_bytes": sc["installed_bytes"],
                        "raw_bytes": sc["raw_bytes"],
                        "active_entries": len(plan.ids),
                        "mean_entry_bytes": mean_entry_len,
                    }
                out[arm_name] = cache[plan]
            return out

        f_res = eval_plans(frozen_plans)
        a_res = eval_plans(adapted_plans)
        by_cap[str(cap)] = {"frozen": f_res, "adapted": a_res}
        print(
            f"  cap={cap:3d} | frozen: bpe={f_res['bpe_exact']['tokens']:9,d} vs ord={f_res['ordinary_tokens']['tokens']:9,d} vs ord_bytes_tok={f_res['ordinary_bytes']['tokens']:9,d} "
            f"| adapted: ord={a_res['ordinary_tokens']['tokens']:9,d} | ord_bytes_arc={f_res['ordinary_bytes']['standalone_bytes']:7,d} B vs bpe_arc={f_res['bpe_exact']['standalone_bytes']:7,d} B",
            flush=True,
        )

    print(f"  zstd: level3={z3['archive_bytes']:,d} B, level19={z19['archive_bytes']:,d} B (100% decode verified)", flush=True)
    return {
        "domain": domain,
        "train_files": len(tr_raw),
        "train_bytes": tr_bytes,
        "train_seconds": train_s,
        "unseen_files": len(un_raw),
        "unseen_bytes": un_bytes,
        "vocab_size": len(vocab.entries),
        "zstd_3_bytes": z3["archive_bytes"],
        "zstd_19_bytes": z19["archive_bytes"],
        "by_cap": by_cap,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-root", default="/tmp/sixbit-multidomain-raw")
    ap.add_argument("--out", default=str(HERE / "multidomain-delivery-receipt.json"))
    args = ap.parse_args()

    frozen_delivery_sha = {
        p: hashlib.sha256((DELIVERY_DIR / p).read_bytes()).hexdigest()
        for p in ("method.py", "archive.py", "parse.c")
    }
    specs = load_domain_splits(Path(args.raw_root))
    results = [run_domain(s) for s in specs]
    payload = {
        "schema": "sixbit-multidomain-delivery/v1",
        "frozen_delivery_sha256": frozen_delivery_sha,
        "caps": list(CAPS),
        "domains": {r["domain"]: r for r in results},
    }
    Path(args.out).write_text(json.dumps(payload, indent=2) + "\n")
    print("\nWrote", args.out, flush=True)


if __name__ == "__main__":
    main()
