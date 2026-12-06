#!/usr/bin/env python3
"""Fetch and hash-pin a five-domain non-code benchmark suite into --out-raw."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

UA = "Deco-SixBit-Research/1.0 (+https://github.com/clocksmith/gamma)"

GUTENBERG_BOOKS = [
    ("shakespeare", "https://www.gutenberg.org/cache/epub/100/pg100.txt", "en"),
    ("pride_and_prejudice", "https://www.gutenberg.org/cache/epub/1342/pg1342.txt", "en"),
    ("emma", "https://www.gutenberg.org/cache/epub/158/pg158.txt", "en"),
    ("sense_and_sensibility", "https://www.gutenberg.org/cache/epub/161/pg161.txt", "en"),
    ("moby_dick", "https://www.gutenberg.org/cache/epub/2701/pg2701.txt", "en"),
    ("candide_fr", "https://www.gutenberg.org/cache/epub/4650/pg4650.txt", "fr"),
    ("verwandlung_de", "https://www.gutenberg.org/cache/epub/22367/pg22367.txt", "de"),
    ("faust_de", "https://www.gutenberg.org/cache/epub/2229/pg2229.txt", "de"),
]

WIKI_ARTICLES_TRAIN = [
    "Thermodynamics", "Plate_tectonics", "Photosynthesis", "Cellular_respiration",
    "Renaissance", "Roman_Empire", "Periodic_table", "Quantum_mechanics",
    "Mississippi_River", "Symphony", "Botany", "Oceanography", "Silk_Road",
    "Evolution", "Euclidean_geometry", "Optics", "Astronomy", "Paleontology",
    "Industrial_Revolution", "French_Revolution",
]

WIKI_ARTICLES_UNSEEN = [
    "Byzantine_Empire", "Architecture", "Agriculture", "Antarctica",
    "Mediterranean_Sea", "Volcano", "Typography", "Glacier", "Tectonic_uplift",
    "Gothic_architecture", "Printing_press", "Atmospheric_pressure",
    "Continental_drift", "Magnetism", "Osmosis", "Mitosis",
]

RFC_TRAIN = [791, 793, 1034, 1035, 2119, 3629, 3986, 4648, 5280, 5322, 6749, 7230, 7231, 7540, 8259]
RFC_UNSEEN = [8446, 9000, 9110, 9111, 9112, 9113, 9114, 9293]

SCHEMA_JSON_NAMES_TRAIN = [
    "package.json", "tsconfig.json", "github-workflow.json", "dependabot-2.0.json",
    "eslintrc.json", "prettierrc.json", "compose-spec.json", "openapi-3.0.json",
    "openapi-3.1.json", "asyncapi-2.6.0.json", "sarif-2.1.0.json", "citationcff.json",
    "prometheus.json", "grafana-dashboard-5.x.json", "azure-pipelines.json",
    "gitlab-ci.json",
]

SCHEMA_JSON_NAMES_UNSEEN = [
    "cargo.json", "pyproject.json", "renovate.json", "helmfile.json",
    "json-patch.json", "vega-5.json", "geojson.json", "swagger-2.0.json",
    "vcpkg.json", "codecov.json", "pre-commit-config.json", "markdownlint.json",
]

UNIPROT_FAMILIES = {
    "globin_train": "reviewed:true AND family:globin",
    "kinase_train": "reviewed:true AND keyword:KW-0418 AND organism_id:9606",
    "ribosomal_train": "reviewed:true AND keyword:KW-0689 AND organism_id:9606",
    "cytochrome_unseen": "reviewed:true AND family:\"cytochrome P450\" AND organism_id:9606",
    "homeobox_unseen": "reviewed:true AND keyword:KW-0371 AND organism_id:9606",
}

NCBI_DNA_ACCESSIONS = {
    "train": [
        ("phix174", "NC_001422.1"),
        ("lambda_phage", "NC_001416.1"),
        ("human_mtdna", "NC_012920.1"),
        ("sars_cov2", "NC_045512.2"),
        ("tmv_rna_cdna", "NC_001367.1"),
    ],
    "unseen": [
        ("t7_phage", "NC_001604.1"),
        ("ebv_segment", "NC_007605.1"),
        ("mouse_mtdna", "NC_005089.1"),
        ("yeast_mtdna", "NC_001224.1"),
    ],
}


def http_get(url: str, timeout: int = 45) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as resp:
        return resp.read()


def http_post(url: str, data: dict[str, str], timeout: int = 60) -> bytes:
    encoded = urllib.parse.urlencode(data).encode("utf-8")
    req = urllib.request.Request(url, data=encoded, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as resp:
        return resp.read()


def strip_gutenberg_boilerplate(text: str) -> str:
    start_m = re.search(r"\*\*\* START OF (?:THE|THIS) PROJECT GUTENBERG EBOOK .*?\*\*\*", text, re.S)
    end_m = re.search(r"\*\*\* END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK .*?\*\*\*", text, re.S)
    if start_m and end_m and start_m.end() < end_m.start():
        return text[start_m.end():end_m.start()].strip()
    return text.strip()


def split_novel_chapters(body: str, max_parts: int = 200, min_bytes: int = 1500) -> list[bytes]:
    parts = re.split(r"\n(?=(?:CHAPTER|Chapter|CHAPITRE|KAPITEL|ACT\s+[IVX]+|THE\s+(?:TRAGEDY|COMEDY|HISTORY)\s+OF)\b)", body)
    chunks: list[bytes] = []
    for p in parts:
        b = p.strip().encode("utf-8")
        if len(b) >= min_bytes:
            chunks.append(b)
    if len(chunks) < 6:
        raw = body.encode("utf-8")
        step = max(4096, len(raw) // min(max_parts, 18))
        chunks = [raw[i:i + step] for i in range(0, len(raw), step) if len(raw[i:i + step]) >= min_bytes]
    return chunks[:max_parts]


def parse_fasta_entries(raw_fasta: bytes) -> tuple[list[tuple[str, bytes]], list[tuple[str, bytes]]]:
    """Return (with_headers, pure_sequence_only) per entry."""
    text = raw_fasta.decode("utf-8", errors="replace")
    with_hdr: list[tuple[str, bytes]] = []
    seq_only: list[tuple[str, bytes]] = []
    hdr = None
    lines: list[str] = []
    for line in text.splitlines():
        if line.startswith(">"):
            if hdr is not None and lines:
                seq = "".join(lines).encode("ascii", errors="ignore")
                if len(seq) >= 40:
                    name = re.sub(r"[^A-Za-z0-9_.-]+", "_", hdr[1:].split()[0])[:48]
                    with_hdr.append((name, (hdr + "\n" + "\n".join(lines) + "\n").encode("utf-8")))
                    seq_only.append((name, seq))
            hdr = line.strip()
            lines = []
        elif line.strip():
            lines.append(line.strip())
    if hdr is not None and lines:
        seq = "".join(lines).encode("ascii", errors="ignore")
        if len(seq) >= 40:
            name = re.sub(r"[^A-Za-z0-9_.-]+", "_", hdr[1:].split()[0])[:48]
            with_hdr.append((name, (hdr + "\n" + "\n".join(lines) + "\n").encode("utf-8")))
            seq_only.append((name, seq))
    return with_hdr, seq_only


def fetch_all(out_raw: Path) -> dict:
    out_raw.mkdir(parents=True, exist_ok=True)
    manifest: dict = {"schema": "sixbit-multidomain-sources/v1", "domains": {}}

    # 1. Classic Literature (Project Gutenberg)
    lit_dir = out_raw / "literature"
    lit_dir.mkdir(exist_ok=True)
    lit_records = []
    for slug, url, lang in GUTENBERG_BOOKS:
        try:
            raw = http_get(url)
            text = strip_gutenberg_boilerplate(raw.decode("utf-8", errors="replace"))
            chapters = split_novel_chapters(text)
            split = "train" if slug in {"shakespeare", "pride_and_prejudice", "sense_and_sensibility", "candide_fr"} else "unseen"
            split_dir = lit_dir / split
            split_dir.mkdir(exist_ok=True)
            part_files = []
            for idx, ch in enumerate(chapters):
                fname = f"{slug}_{idx:02d}.txt"
                p = split_dir / fname
                p.write_bytes(ch)
                part_files.append({"path": f"literature/{split}/{fname}", "bytes": len(ch), "sha256": hashlib.sha256(ch).hexdigest()})
            lit_records.append({"slug": slug, "lang": lang, "split": split, "url": url, "source_sha256": hashlib.sha256(raw).hexdigest(), "source_bytes": len(raw), "parts": len(part_files), "files": part_files})
            print(f"[lit] {slug} ({split}): {len(part_files)} parts, {sum(x['bytes'] for x in part_files):,} B")
        except Exception as exc:
            print(f"[lit] WARN {slug} failed: {exc}")
        time.sleep(0.1)
    manifest["domains"]["literature"] = lit_records

    # 2. Wikipedia Special:Export XML
    xml_dir = out_raw / "wikipedia_xml"
    xml_dir.mkdir(exist_ok=True)
    xml_records = []
    for split, titles in (("train", WIKI_ARTICLES_TRAIN), ("unseen", WIKI_ARTICLES_UNSEEN)):
        split_dir = xml_dir / split
        split_dir.mkdir(exist_ok=True)
        for batch_idx in range(0, len(titles), 5):
            chunk = titles[batch_idx:batch_idx + 5]
            export_url = "https://en.wikipedia.org/w/index.php?title=Special:Export&action=submit"
            try:
                raw_xml = http_post(export_url, {"pages": "\n".join(chunk), "curonly": "1", "action": "submit"})
                root = ET.fromstring(raw_xml)
                ns = ""
                if root.tag.startswith("{"):
                    ns = root.tag.split("}")[0] + "}"
                siteinfo = root.find(f"{ns}siteinfo")
                siteinfo_xml = ET.tostring(siteinfo, encoding="unicode") if siteinfo is not None else ""
                for page in root.findall(f"{ns}page"):
                    title_el = page.find(f"{ns}title")
                    title_str = title_el.text if title_el is not None and title_el.text else f"page_{batch_idx}"
                    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", title_str)
                    page_xml = (
                        f'<mediawiki xmlns="http://www.mediawiki.org/xml/export-0.11/" xml:lang="en">\n'
                        f"{siteinfo_xml}\n"
                        f"{ET.tostring(page, encoding='unicode')}\n</mediawiki>\n"
                    ).encode("utf-8")
                    p = split_dir / f"{safe}.xml"
                    p.write_bytes(page_xml)
                    xml_records.append({"title": title_str, "split": split, "url": export_url, "path": f"wikipedia_xml/{split}/{safe}.xml", "bytes": len(page_xml), "sha256": hashlib.sha256(page_xml).hexdigest()})
                print(f"[wiki] {split} batch {batch_idx}: fetched {len(chunk)} titles")
            except Exception as exc:
                print(f"[wiki] WARN batch {chunk} failed: {exc}")
            time.sleep(0.2)
    manifest["domains"]["wikipedia_xml"] = xml_records

    # 3. Structured JSON Schemas & HTML RFCs
    jh_dir = out_raw / "json_html"
    jh_dir.mkdir(exist_ok=True)
    jh_records = []
    for split, names in (("train", SCHEMA_JSON_NAMES_TRAIN), ("unseen", SCHEMA_JSON_NAMES_UNSEEN)):
        split_dir = jh_dir / split
        split_dir.mkdir(exist_ok=True)
        for name in names:
            raw = None
            used_url = None
            for url in (
                f"https://json.schemastore.org/{name}",
                f"https://raw.githubusercontent.com/SchemaStore/schemastore/master/src/schemas/json/{name}",
            ):
                try:
                    raw = http_get(url)
                    used_url = url
                    break
                except Exception:
                    continue
            if raw is not None and used_url is not None:
                p = split_dir / name
                p.write_bytes(raw)
                jh_records.append({"kind": "json_schema", "name": name, "split": split, "url": used_url, "path": f"json_html/{split}/{name}", "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
            else:
                print(f"[json] WARN {name} failed on all SchemaStore URLs")
        # Add HTML specs from rfc-editor alongside JSON schemas in json_html
        html_rfcs = RFC_TRAIN[:8] if split == "train" else RFC_UNSEEN[:6]
        for num in html_rfcs:
            url = f"https://www.rfc-editor.org/rfc/rfc{num}.html"
            try:
                raw = http_get(url)
                fname = f"rfc{num}.html"
                (split_dir / fname).write_bytes(raw)
                jh_records.append({"kind": "html", "name": fname, "split": split, "url": url, "path": f"json_html/{split}/{fname}", "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
            except Exception as exc:
                print(f"[html] WARN rfc{num}.html failed: {exc}")
    print(f"[json_html] total files={len(jh_records)}, total_bytes={sum(x['bytes'] for x in jh_records):,}")
    manifest["domains"]["json_html"] = jh_records

    # 4. IETF RFC Plain-Text Specs
    rfc_dir = out_raw / "ietf_rfcs"
    rfc_dir.mkdir(exist_ok=True)
    rfc_records = []
    for split, nums in (("train", RFC_TRAIN), ("unseen", RFC_UNSEEN)):
        split_dir = rfc_dir / split
        split_dir.mkdir(exist_ok=True)
        for num in nums:
            url = f"https://www.rfc-editor.org/rfc/rfc{num}.txt"
            try:
                raw = http_get(url)
                fname = f"rfc{num}.txt"
                (split_dir / fname).write_bytes(raw)
                rfc_records.append({"rfc": num, "split": split, "url": url, "path": f"ietf_rfcs/{split}/{fname}", "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
            except Exception as exc:
                print(f"[rfc] WARN rfc{num} failed: {exc}")
    print(f"[ietf_rfcs] total files={len(rfc_records)}, total_bytes={sum(x['bytes'] for x in rfc_records):,}")
    manifest["domains"]["ietf_rfcs"] = rfc_records

    # 5. Bioinformatics (NCBI DNA FASTA + UniProt Protein FASTA)
    bio_dir = out_raw / "fasta"
    bio_dir.mkdir(exist_ok=True)
    bio_records = []
    for split, accs in NCBI_DNA_ACCESSIONS.items():
        dna_dir = bio_dir / f"dna_{split}"
        dna_seq_dir = bio_dir / f"dna_seq_{split}"
        dna_dir.mkdir(parents=True, exist_ok=True)
        dna_seq_dir.mkdir(parents=True, exist_ok=True)
        for slug, acc in accs:
            url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=nuccore&id={acc}&rettype=fasta&retmode=text"
            try:
                raw = http_get(url)
                with_h, seq_only = parse_fasta_entries(raw)
                (dna_dir / f"{slug}.fasta").write_bytes(raw)
                if seq_only:
                    pure = seq_only[0][1]
                    (dna_seq_dir / f"{slug}.seq").write_bytes(pure)
                    bio_records.append({"kind": "dna", "slug": slug, "split": split, "url": url, "fasta_path": f"fasta/dna_{split}/{slug}.fasta", "fasta_bytes": len(raw), "seq_path": f"fasta/dna_seq_{split}/{slug}.seq", "seq_bytes": len(pure), "sha256": hashlib.sha256(raw).hexdigest()})
                print(f"[dna] {slug} ({split}): {len(raw):,} B fasta")
            except Exception as exc:
                print(f"[dna] WARN {slug} failed: {exc}")
            time.sleep(0.35)

    for fam_key, query in UNIPROT_FAMILIES.items():
        split = "train" if fam_key.endswith("_train") else "unseen"
        prot_dir = bio_dir / f"protein_{split}"
        prot_seq_dir = bio_dir / f"protein_seq_{split}"
        prot_dir.mkdir(parents=True, exist_ok=True)
        prot_seq_dir.mkdir(parents=True, exist_ok=True)
        url = f"https://rest.uniprot.org/uniprotkb/stream?compressed=false&format=fasta&query={urllib.parse.quote(query)}"
        try:
            raw = http_get(url)
            with_h, seq_only = parse_fasta_entries(raw)
            kept = 0
            for idx, ((name, f_bytes), (_, s_bytes)) in enumerate(zip(with_h[:120], seq_only[:120])):
                fname = f"{fam_key}_{idx:03d}_{name}.fasta"
                sname = f"{fam_key}_{idx:03d}_{name}.seq"
                (prot_dir / fname).write_bytes(f_bytes)
                (prot_seq_dir / sname).write_bytes(s_bytes)
                kept += 1
            bio_records.append({"kind": "protein", "family": fam_key, "split": split, "url": url, "entries": kept, "raw_bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
            print(f"[prot] {fam_key} ({split}): {kept} entries, {len(raw):,} B")
        except Exception as exc:
            print(f"[prot] WARN {fam_key} failed: {exc}")
        time.sleep(0.25)
    manifest["domains"]["fasta"] = bio_records

    return manifest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-raw", default="/tmp/sixbit-multidomain-raw")
    ap.add_argument("--out-manifest", default=str(Path(__file__).resolve().parent / "source-manifest.json"))
    args = ap.parse_args()
    manifest = fetch_all(Path(args.out_raw))
    Path(args.out_manifest).write_text(json.dumps(manifest, indent=2) + "\n")
    print("Wrote", args.out_manifest)


if __name__ == "__main__":
    main()
