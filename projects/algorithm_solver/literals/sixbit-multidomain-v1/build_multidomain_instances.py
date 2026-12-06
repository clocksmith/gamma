#!/usr/bin/env python3
"""Measure block-rank saturation across multi-MB non-code domains and extract
small non-code d >= 2 test groups purely by structural invariants (zero solver
peeking).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
LITERALS = HERE.parent
sys.path.insert(0, str(LITERALS / "sixbit-peel-v1"))

from peel_solver import FIELDS, compute_rank_kernel, forced_blocks_w2  # noqa: E402


def measure_corpus(label: str, domain: str, texts: list[str]) -> dict[str, Any]:
    t0 = time.perf_counter()
    if len(texts) < 2:
        return {"label": label, "domain": domain, "files": len(texts), "skipped": "need >= 2 files"}
    letters = sorted(set("".join(texts)))
    blocks = forced_blocks_w2(texts)
    best_r = -1
    for prime, base in FIELDS:
        r, _ = compute_rank_kernel(blocks, letters, prime, base)
        if r > best_r:
            best_r = r
    elapsed = time.perf_counter() - t0
    total_bytes = sum(len(t.encode("utf-8")) for t in texts)
    d = len(letters) - best_r
    print(f"[sat] {label:26s} | files={len(texts):4d} | bytes={total_bytes:10,d} | |Sigma|={len(letters):4d} | r={best_r:4d} | d={d:3d} | blocks={len(blocks):6d} | {elapsed:.2f}s", flush=True)
    return {
        "label": label,
        "domain": domain,
        "files": len(texts),
        "total_bytes": total_bytes,
        "alphabet": len(letters),
        "block_rank": best_r,
        "nullity": d,
        "forced_blocks": len(blocks),
        "saturated": d == 0,
        "elapsed_seconds": round(elapsed, 4),
    }


def load_texts(paths: list[Path]) -> list[tuple[str, str, int]]:
    out: list[tuple[str, str, int]] = []
    for p in sorted(paths):
        raw = p.read_bytes()
        try:
            txt = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        out.append((p.name, txt, len(raw)))
    return out


def extract_structural_groups(
    domain_key: str,
    format_name: str,
    items: list[tuple[str, str, int]],
    max_groups: int = 4,
    min_file_bytes: int = 200,
    max_file_bytes: int = 12000,
    max_total_bytes: int = 22000,
) -> list[dict[str, Any]]:
    eligible = [it for it in items if min_file_bytes <= it[2] <= max_file_bytes and len(it[1]) >= 2]
    found: list[dict[str, Any]] = []
    seen_sets: set[frozenset[str]] = set()
    # Search diverse file tuples monotonically using structural invariants only
    for k in (4, 5, 3, 6):
        if len(eligible) < k:
            continue
        step = 1 if len(eligible) <= 80 else max(1, len(eligible) // 60)
        for i in range(0, len(eligible) - k + 1, step):
            if len(found) >= max_groups:
                return found
            win = eligible[i : i + k]
            texts = [x[1] for x in win]
            if len(set(texts)) != len(texts):
                continue
            tot = sum(x[2] for x in win)
            if not (1000 <= tot <= max_total_bytes):
                continue
            letters = sorted(set("".join(texts)))
            if len(letters) > 180:
                continue
            blocks = forced_blocks_w2(texts)
            best_r = -1
            for prime, base in FIELDS:
                r, _ = compute_rank_kernel(blocks, letters, prime, base)
                if r > best_r:
                    best_r = r
            d = len(letters) - best_r
            if d < 2 or best_r < 2:
                continue
            fhashes = frozenset(hashlib.sha256(t.encode("utf-8")).hexdigest() for t in texts)
            if fhashes in seen_sets or any(fhashes & s for s in seen_sets):
                continue
            seen_sets.add(fhashes)
            found.append({
                "domain": domain_key,
                "format": format_name,
                "file_names": [x[0] for x in win],
                "programs": texts,
                "total_bytes": tot,
                "alphabet": len(letters),
                "block_rank": best_r,
                "nullity": d,
                "forced_blocks": len(blocks),
            })
    return found


def split_sections_for_long_files(items: list[tuple[str, str, int]], target_min: int = 1200, target_max: int = 6000) -> list[tuple[str, str, int]]:
    out: list[tuple[str, str, int]] = []
    for name, txt, _ in items:
        if len(txt.encode("utf-8")) <= target_max:
            out.append((name, txt, len(txt.encode("utf-8"))))
            continue
        raw = txt.encode("utf-8")
        # Deterministically slice prefix/section windows (not solver-guided)
        step = 3500
        for idx in range(0, min(len(raw), 3500 * 6), step):
            chunk = raw[idx : idx + step].decode("utf-8", errors="ignore")
            b = len(chunk.encode("utf-8"))
            if target_min <= b <= target_max:
                out.append((f"{name}#s{idx // step}", chunk, b))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-root", default="/tmp/sixbit-multidomain-raw")
    ap.add_argument("--out-sat", default=str(HERE / "saturation-map.json"))
    ap.add_argument("--out-instances", default=str(HERE / "instances-multidomain.json"))
    ap.add_argument("--max-groups", type=int, default=2)
    ap.add_argument("--skip-sat", action="store_true")
    args = ap.parse_args()
    root = Path(args.raw_root)

    sat_rows = []
    # 1. Literature
    lit_all = load_texts(list((root / "literature").rglob("*.txt")))
    lit_en = load_texts([p for p in (root / "literature").rglob("*.txt") if not any(x in p.name for x in ("candide", "verwandlung", "faust"))])
    lit_multi = load_texts([p for p in (root / "literature").rglob("*.txt") if any(x in p.name for x in ("candide", "verwandlung", "faust"))])

    # 2. Wikipedia XML
    wiki_all = load_texts(list((root / "wikipedia_xml").rglob("*.xml")))

    # 3. JSON Schemas & HTML Specs
    json_all = load_texts(list((root / "json_html").rglob("*.json")))
    html_all = load_texts(list((root / "json_html").rglob("*.html")))

    # 4. IETF RFC Plain Text
    rfc_all = load_texts(list((root / "ietf_rfcs").rglob("*.txt")))

    # 5. FASTA DNA & Protein (both pure sequence and full FASTA with headers)
    dna_fasta = load_texts(list((root / "fasta").rglob("dna_*/*.fasta")))
    dna_seq = load_texts(list((root / "fasta").rglob("dna_seq_*/*.seq")))
    prot_fasta = load_texts(list((root / "fasta").rglob("protein_*/*.fasta")))
    prot_seq = load_texts(list((root / "fasta").rglob("protein_seq_*/*.seq")))

    if not args.skip_sat:
        sat_rows.append(measure_corpus("literature_english", "literature", [x[1] for x in lit_en]))
        sat_rows.append(measure_corpus("literature_fr_de", "literature", [x[1] for x in lit_multi]))
        sat_rows.append(measure_corpus("literature_all", "literature", [x[1] for x in lit_all]))
        sat_rows.append(measure_corpus("wikipedia_xml", "wikipedia_xml", [x[1] for x in wiki_all]))
        sat_rows.append(measure_corpus("json_schemas", "json_schemas", [x[1] for x in json_all]))
        sat_rows.append(measure_corpus("rfc_html", "html_specs", [x[1] for x in html_all]))
        sat_rows.append(measure_corpus("ietf_rfcs", "ietf_rfcs", [x[1] for x in rfc_all]))
        sat_rows.append(measure_corpus("fasta_dna_seq_only", "fasta", [x[1] for x in dna_seq]))
        sat_rows.append(measure_corpus("fasta_dna_full", "fasta", [x[1] for x in dna_fasta]))
        sat_rows.append(measure_corpus("fasta_protein_seq_only", "fasta", [x[1] for x in prot_seq]))
        sat_rows.append(measure_corpus("fasta_protein_full", "fasta", [x[1] for x in prot_fasta]))
        Path(args.out_sat).write_text(json.dumps({"schema": "sixbit-saturation-map/v1", "corpora": sat_rows}, indent=2) + "\n")
        print("Wrote", args.out_sat, flush=True)

    # Extract small d >= 2 structural groups across domains
    extraction_specs = [
        ("literature_multi", "txt_multilang", lit_multi),
        ("literature_en", "txt_en", lit_en),
        ("wikipedia_xml", "xml", split_sections_for_long_files(wiki_all)),
        ("json_schemas", "json", split_sections_for_long_files(json_all)),
        ("rfc_html", "html", split_sections_for_long_files(html_all)),
        ("ietf_rfcs", "txt_rfc", split_sections_for_long_files(rfc_all)),
        ("fasta_dna_full", "fasta_dna", split_sections_for_long_files(dna_fasta)),
        ("fasta_protein_seq", "seq_protein", prot_seq),
        ("fasta_protein_full", "fasta_protein", prot_fasta),
    ]

    groups: dict[str, dict[str, Any]] = {}
    summary_scan: dict[str, int] = {}
    gid = 1
    for dkey, fmt, items in extraction_specs:
        found = extract_structural_groups(dkey, fmt, items, max_groups=args.max_groups)
        summary_scan[dkey] = len(found)
        print(f"[extract] {dkey:20s}: found {len(found)} non-saturated (d >= 2) groups", flush=True)
        for g in found:
            cid = f"M{gid:02d}"
            gid += 1
            r = g["block_rank"]
            sigma = g["alphabet"]
            budgets = [b for b in (r, r + 1, r + 2) if 1 <= b < sigma]
            g["corpus_id"] = cid
            g["budgets"] = budgets
            groups[cid] = g

    total_qs = sum(len(g["budgets"]) for g in groups.values())
    payload = {
        "schema": "sixbit-multidomain-instances/v1",
        "scan_counts": summary_scan,
        "corpus_count": len(groups),
        "question_count": total_qs,
        "corpora": groups,
    }
    Path(args.out_instances).write_text(json.dumps(payload, indent=2) + "\n")
    print(f"Wrote {args.out_instances}: {len(groups)} groups, {total_qs} budget questions", flush=True)


if __name__ == "__main__":
    main()
