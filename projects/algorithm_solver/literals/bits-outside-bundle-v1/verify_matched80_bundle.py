#!/usr/bin/env python3
"""Zero-Git standalone verifier for Paper 2 (Six-Bit) claims anchored at gamma@59ff0441.

Verifies directly from exported, SHA-256-and-Git-blob-OID-verified files under
pins/gamma_59ff0441/ without requiring a .git directory and without modifying any
frozen SHA256SUMS-pinned scripts:
  1. All 80 compact and 80 canonical matched80 sources match manifest SHA-256 + trailing newline.
  2. Prime-field rank bounds (P=1_000_000_007, B=2):
       - Unrestricted rank U = 79 (compact and canonical)
       - Witness-rule block rank W = 92 (compact: 459/664 blocks, canonical: 386/506 blocks)
       - Stripped trailing-newline sensitivity: compact 79 -> 78, canonical 79 -> 79
  3. Zero-import independent verifier (sixbit-v1/independent-verifier/check.py) on all 6
     compact jobs (a-w, a-u, b-w, b-u, c-w, c-u): exact bounds, LTD1 decode, packet decode,
     75,925 frozen presses on c-w-compact.
  4. Deliberate corruption negative control: swapping two slots in c-w-compact manifest
     vocabulary with packaged dictionary/packets fixed MUST be rejected.
  5. Byte-envelope reconciliation of all four frozen matched80 packages (b-w, b-u, c-w, c-u)
     with 0 B drift.
"""

from __future__ import annotations

import collections
import hashlib
import importlib.util
import json
import struct
import sys
from pathlib import Path
from typing import Any

PIN = "59ff04415ff2afd04ff2ed451340f4f02852bf18"
ROOT_REL = "projects/algorithm_solver/literals"


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def git_blob_sha1(raw: bytes) -> str:
    return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()


class VerifiedPinReader:
    def __init__(self, pin_root: Path):
        self.pin_root = pin_root.resolve()
        mp = self.pin_root / "PIN-MANIFEST.json"
        if not mp.is_file():
            raise FileNotFoundError(f"Missing PIN-MANIFEST.json under {self.pin_root}")
        self.manifest = json.loads(mp.read_text(encoding="utf-8"))
        if self.manifest.get("commit") != PIN:
            raise ValueError(f"Pin mismatch: {self.manifest.get('commit')} != {PIN}")
        self.files = self.manifest["files"]

    def read(self, lit_rel: str) -> bytes:
        full_rel = f"{ROOT_REL}/{lit_rel}"
        if full_rel not in self.files:
            raise KeyError(f"Missing {full_rel} in PIN-MANIFEST.json")
        meta = self.files[full_rel]
        raw = (self.pin_root / full_rel).read_bytes()
        if sha256_bytes(raw) != meta["sha256"] or git_blob_sha1(raw) != meta["git_blob_sha1"]:
            raise ValueError(f"Integrity mismatch on {full_rel}")
        return raw


def field_rank(words: list[bytes], prime: int = 1_000_000_007, base: int = 2) -> int:
    chars = {c: i for i, c in enumerate(sorted(set(b"".join(words))))}
    rows: list[list[int]] = []
    for w in set(words):
        v = [0] * len(chars)
        weight = 1
        for c in w:
            v[chars[c]] = (v[chars[c]] + weight) % prime
            weight = (weight * base) % prime
        rows.append(v)
    r = 0
    for col in range(len(chars)):
        pivot = next((i for i in range(r, len(rows)) if rows[i][col]), None)
        if pivot is None:
            continue
        rows[r], rows[pivot] = rows[pivot], rows[r]
        inv = pow(rows[r][col], prime - 2, prime)
        rows[r] = [(x * inv) % prime for x in rows[r]]
        for i in range(len(rows)):
            if i != r and rows[i][col]:
                f = rows[i][col]
                rows[i] = [(x - f * y) % prime for x, y in zip(rows[i], rows[r])]
        r += 1
    return r


def witness_blocks(texts: list[bytes]) -> list[bytes]:
    bigram_docs: dict[bytes, set[int]] = collections.defaultdict(set)
    for idx, t in enumerate(texts):
        for i in range(len(t) - 1):
            bigram_docs[t[i : i + 2]].add(idx)
    blocks: list[bytes] = []
    for t in texts:
        start = 0
        for i in range(1, len(t)):
            if len(bigram_docs[t[i - 1 : i + 1]]) < 2:
                blocks.append(t[start:i])
                start = i
        if start < len(t):
            blocks.append(t[start:])
    return blocks


def unpack_ltd1(raw: bytes) -> list[str]:
    if raw[:4] != b"LTD1" or len(raw) < 8:
        raise ValueError("Invalid LTD1 header")
    count = struct.unpack_from(">I", raw, 4)[0]
    at = 8
    entries: list[str] = []
    for _ in range(count):
        size = struct.unpack_from(">I", raw, at)[0]
        entries.append(raw[at + 4 : at + 4 + size].decode("utf-8"))
        at += 4 + size
    if at != len(raw):
        raise ValueError("Trailing bytes in LTD1")
    return entries


def verify_all(bundle_root: Path) -> dict[str, Any]:
    pin_root = bundle_root / "pins" / "gamma_59ff0441"
    reader = VerifiedPinReader(pin_root)

    # 1. Load & verify matched80 compact + canonical sources
    ids = sorted(json.loads(reader.read("matched80-v1/labels/ids.json")))
    assert len(ids) == 80, f"Expected 80 IDs, got {len(ids)}"
    wanted = set(ids)
    manifest_rows = json.loads(reader.read("scale-v2/generated/manifest.json"))["rows"]

    sources: dict[str, dict[int, bytes]] = {"compact": {}, "canonical": {}}
    for row in manifest_rows:
        if row["id"] in wanted and row["variant"] in sources:
            raw = reader.read(f"scale-v2/generated/{row['file']}")
            assert sha256_bytes(raw) == row["sha256"], f"SHA mismatch on {row['file']}"
            assert raw.endswith(b"\n"), f"Missing trailing newline on {row['file']}"
            sources[row["variant"]][row["id"]] = raw

    assert len(sources["compact"]) == 80 and len(sources["canonical"]) == 80

    # 2. Rank & stripped-newline sensitivity checks
    rank_report: dict[str, Any] = {}
    for variant, expected_blocks_total, expected_blocks_unique, expected_stripped in (
        ("compact", 664, 459, 78),
        ("canonical", 506, 386, 79),
    ):
        texts = [sources[variant][pid] for pid in ids]
        u_rank = field_rank(texts)
        blocks = witness_blocks(texts)
        w_rank = field_rank(blocks)
        stripped = [t[:-1] for t in texts]
        s_rank = field_rank(stripped)
        assert u_rank == 79, f"{variant}: expected U=79, got {u_rank}"
        assert w_rank == 92, f"{variant}: expected W=92, got {w_rank}"
        assert len(blocks) == expected_blocks_total and len(set(blocks)) == expected_blocks_unique, (
            f"{variant}: block counts {len(set(blocks))}/{len(blocks)} != {expected_blocks_unique}/{expected_blocks_total}"
        )
        assert s_rank == expected_stripped, f"{variant}: stripped rank {s_rank} != {expected_stripped}"
        rank_report[variant] = {
            "unrestricted_rank": u_rank,
            "witness_rank": w_rank,
            "unique_blocks": len(set(blocks)),
            "total_blocks": len(blocks),
            "stripped_newline_rank": s_rank,
        }

    # 3. Independent zero-import verifier on all 6 compact jobs + slot-swap corruption control
    iv_path = bundle_root / "gamma" / ROOT_REL / "sixbit-v1" / "independent-verifier" / "check.py"
    spec = importlib.util.spec_from_file_location("sixbit_iv_check", iv_path)
    assert spec is not None and spec.loader is not None
    iv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(iv)

    data = iv.Frozen(str(pin_root))
    language = iv.Language(iv.compact_sources(data))
    stored = iv.claims(data)
    dec_size = data.size("sixbit-v1/escape6_decoder.py")
    iv_rows = [iv.check_job(data, language, job, stored[job], data.packet_ids, dec_size) for job in iv.JOBS]
    assert len(iv_rows) == 6
    cw = next(r for r in iv_rows if r["job"] == "c-w-compact")
    assert cw["frozen_presses"] == 75925 and cw["bound"] == 75925 and cw["tight"], cw

    # Deliberate escape-slot-swap negative control on c-w-compact
    def swapped_read(path: str) -> bytes:
        raw = data(path)
        if path == "sixbit-v1/run-v1/c-w-compact/manifest.json":
            obj = json.loads(raw)
            obj["vocabulary"][0], obj["vocabulary"][1] = obj["vocabulary"][1], obj["vocabulary"][0]
            return json.dumps(obj).encode("utf-8")
        return raw

    swap_rejected = False
    try:
        iv.check_job(swapped_read, language, "c-w-compact", stored["c-w-compact"], data.packet_ids, dec_size)
    except iv.Invalid:
        swap_rejected = True
    assert swap_rejected, "Slot-swap corruption on c-w-compact was NOT rejected!"

    # 4. Byte-envelope reconciliation on all 4 frozen compact packages (0 B drift)
    envelope_jobs = (
        ("b-w-compact", "run-v1", False),
        ("b-u-compact", "run-jupiter-v1", False),
        ("c-w-compact", "run-v1", True),
        ("c-u-compact", "run-v1", True),
    )
    envelopes: dict[str, Any] = {}
    for job, run_dir, is_escape in envelope_jobs:
        base = f"sixbit-v1/{run_dir}/{job}"
        m = json.loads(reader.read(f"{base}/manifest.json"))
        pkg = m if is_escape else m["package"]
        ext = ".lte" if is_escape else ".ltv"
        dict_raw = reader.read(f"{base}/dictionary.ltd")
        assert unpack_ltd1(dict_raw) == m["vocabulary"]
        assert len(dict_raw) == pkg["dictionary_bytes"]
        pkt_bytes = 0
        for pid, prow in pkg["programs"].items():
            pkt_raw = reader.read(f"{base}/packets/{pid}{ext}")
            assert len(pkt_raw) == prow["packet_bytes"]
            assert sha256_bytes(pkt_raw) == prow["packet_sha256"]
            pkt_bytes += len(pkt_raw)
        assert pkt_bytes == pkg["packet_bytes"]
        expected_total = len(dict_raw) + pkt_bytes + (m["decoder_bytes"] if is_escape else 0)
        assert expected_total == pkg["package_bytes"], f"Envelope drift on {job}: {expected_total} != {pkg['package_bytes']}"
        envelopes[job] = {
            "dictionary_bytes": len(dict_raw),
            "packet_bytes": pkt_bytes,
            "decoder_bytes": m["decoder_bytes"] if is_escape else 0,
            "package_bytes": pkg["package_bytes"],
            "drift_bytes": 0,
        }

    return {
        "pin": PIN,
        "matched80_ranks": rank_report,
        "independent_verifier_jobs": iv_rows,
        "escape_slot_swap_rejected": swap_rejected,
        "byte_envelopes": envelopes,
    }


def main() -> int:
    bundle_root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent
    res = verify_all(bundle_root)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
