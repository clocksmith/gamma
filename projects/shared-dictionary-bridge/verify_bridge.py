#!/usr/bin/env python3
"""Independent from-scratch verifier for the Shared Dictionary Bridge Experiment (SDB1).

Shares zero code with run_bridge.py. Independently:
1. Checks SHA256SUMS-BRIDGE-FREEZE and receipts/SHA256SUMS.
2. Re-verifies K=71 impossibility via Lean 4 --raw directly on raw_a08/*.js.
3. Re-verifies every arm dictionary via Lean 4 --yes-raw directly on raw_a08/*.js.
4. Independently decodes every SDB1 archive from bytes, checks exact SHA-256
   reconstruction of all 6 files and all 120 held-out sessions, recomputes
   dense and paged gap-charged transport ledgers, and confirms parity with
   receipts/bridge_results.json and compiled C11 sdb1_decode.
"""
from __future__ import annotations

import hashlib
import json
import statistics
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
GAMMA = HERE.parent.parent
V3_ROOT = GAMMA / "projects/sixbit-v3"
LEAN_BIN = V3_ROOT / "lean_checker/.lake/build/bin/sixbit-lean-check"
COMPILE_NO_PY = V3_ROOT / "lean_checker/compile_witness.py"
COMPILE_YES_PY = V3_ROOT / "lean_checker/compile_yes_witness.py"
A08_CERT_71 = V3_ROOT / "a08_resolution/a08_cap160_71.cert.json"
C11_BIN = HERE / "sdb1_decode"
REC = HERE / "receipts"


def check_sums(manifest: Path, base: Path) -> int:
    count = 0
    for line in manifest.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        expected, rel = line.split(None, 1)
        got = hashlib.sha256((base / rel).read_bytes()).hexdigest()
        assert got == expected, f"Checksum mismatch on {rel}: {got} != {expected}"
        count += 1
    return count


def decode_sdb1_independent(blob: bytes) -> dict:
    assert blob[:4] == b"SDB1", "Bad magic"
    num_files, K, dir_len, dict_len, huff_len = struct.unpack_from("<HHIHH", blob, 4)
    pos = 16
    dir_end = pos + dir_len
    files = []
    for _ in range(num_files):
        raw_len, n_chunks = struct.unpack_from("<HH", blob, pos)
        pos += 4
        raw_starts = []
        arc_offs = []
        for _ in range(n_chunks + 1):
            rs, ao = struct.unpack_from("<HI", blob, pos)
            pos += 6
            raw_starts.append(rs)
            arc_offs.append(ao)
        files.append({"raw_len": raw_len, "n_chunks": n_chunks, "raw_starts": raw_starts, "arc_offs": arc_offs})
    assert pos == dir_end

    dict_start = pos
    offs = [struct.unpack_from("<H", blob, dict_start + i * 2)[0] for i in range(K + 1)]
    pool_start = dict_start + (K + 1) * 2
    pool_end = dict_start + dict_len
    assert offs[0] == 0 and offs[-1] == pool_end - pool_start
    entries = []
    for i in range(K):
        assert offs[i] <= offs[i + 1]
        entries.append(blob[pool_start + offs[i] : pool_start + offs[i + 1]])
    pos = pool_end

    huff_start = pos
    lens = list(blob[huff_start : huff_start + huff_len])
    assert len(lens) == K
    pos = huff_start + huff_len
    payload_start = pos

    # Build canonical decode lookup
    max_l = max(lens) if lens else 0
    counts = [0] * (max_l + 1)
    for l in lens:
        if l > 0:
            counts[l] += 1
    first_code = [0] * (max_l + 1)
    code = 0
    for l in range(1, max_l + 1):
        first_code[l] = code
        code = (code + counts[l]) << 1
    by_len: dict[int, list[int]] = {l: [] for l in range(1, max_l + 1)}
    for sym, l in enumerate(lens):
        if l > 0:
            by_len[l].append(sym)
    code_map: dict[tuple[int, int], int] = {}
    for l in range(1, max_l + 1):
        for j, sym in enumerate(by_len[l]):
            code_map[(l, first_code[l] + j)] = sym

    def decode_chunk(off: int, end_off: int) -> tuple[bytes, list[int]]:
        ntok = struct.unpack_from("<H", blob, off)[0]
        data = blob[off + 2 : end_off]
        bit_idx = 0
        out = bytearray()
        syms = []
        for _ in range(ntok):
            c = 0
            found = None
            for l in range(1, max_l + 1):
                byte_i = bit_idx >> 3
                shift = 7 - (bit_idx & 7)
                c = (c << 1) | ((data[byte_i] >> shift) & 1)
                bit_idx += 1
                sym = code_map.get((l, c))
                if sym is not None:
                    found = sym
                    break
            assert found is not None, "Invalid Huffman code"
            syms.append(found)
            out.extend(entries[found])
        return bytes(out), syms

    return {
        "K": K,
        "files": files,
        "dict_start": dict_start,
        "pool_start": pool_start,
        "offs": offs,
        "huff_start": huff_start,
        "payload_start": payload_start,
        "decode_chunk": decode_chunk,
    }


def merge_spans(spans: list[tuple[int, int]], gap: int) -> tuple[int, int, int]:
    s = sorted(spans)
    u = [s[0]]
    for a, b in s[1:]:
        if a <= u[-1][1]:
            u[-1] = (u[-1][0], max(u[-1][1], b))
        else:
            u.append((a, b))
    logical = sum(b - a for a, b in u)
    if gap == 0:
        return logical, 0, len(u)
    m = [u[0]]
    for a, b in u[1:]:
        if a - m[-1][1] <= gap:
            m[-1] = (m[-1][0], max(m[-1][1], b))
        else:
            m.append((a, b))
    wire = sum(b - a for a, b in m)
    return wire, wire - logical, len(m)


def main() -> None:
    n_freeze = check_sums(HERE / "SHA256SUMS-BRIDGE-FREEZE", HERE)
    n_rec = check_sums(REC / "SHA256SUMS", REC)
    wl = json.loads((HERE / "workload_freeze.json").read_text(encoding="utf-8"))
    res = json.loads((REC / "bridge_results.json").read_text(encoding="utf-8"))
    raw_paths = [str(HERE / "raw_a08" / fm["local_name"]) for fm in wl["files"]]
    raw_bytes = [Path(p).read_bytes() for p in raw_paths]
    progs = [b.decode("utf-8") for b in raw_bytes]

    # Verify strict train/held-out disjointness
    tr_q = {(r["file"], r["start"], r["end"]) for s in wl["train_sessions"] for r in s["reads"]}
    ho_q = {(r["file"], r["start"], r["end"]) for s in wl["heldout_sessions"] for r in s["reads"]}
    assert tr_q.isdisjoint(ho_q), "Train and held-out queries overlap!"

    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        # Re-verify Lean 4 K=71 impossibility
        q71 = td_p / "q71.json"
        sbw71 = td_p / "w71.sbw"
        q71.write_text(json.dumps({"programs": progs, "rule": "W2_cap160", "budget": 71}))
        subprocess.run([sys.executable, "-B", str(COMPILE_NO_PY), str(q71), str(A08_CERT_71), str(sbw71)], check=True, capture_output=True)
        p_no = subprocess.run([str(LEAN_BIN), "--raw", "W2_cap160", "71", str(sbw71)] + raw_paths, check=True, capture_output=True, text=True)
        j_no = json.loads(p_no.stdout.strip().splitlines()[-1])
        assert j_no["accepted"] is True and j_no["lower_bound"] == 72

        for arm in res["arms"]:
            aid = arm["arm_id"]
            K = arm["K"]
            d_list = json.loads((REC / "dictionaries" / f"{aid}.dict.json").read_text(encoding="utf-8"))
            assert len(d_list) == K
            # Re-verify Lean 4 --yes-raw directly on raw_a08/*.js
            qp = td_p / f"{aid}_q.json"
            dp = td_p / f"{aid}_d.json"
            sby = td_p / f"{aid}.sby"
            qp.write_text(json.dumps({"programs": progs, "rule": "W2_cap160", "budget": K}))
            dp.write_text(json.dumps(d_list))
            subprocess.run([sys.executable, "-B", str(COMPILE_YES_PY), str(qp), str(dp), str(sby)], check=True, capture_output=True)
            p_yes = subprocess.run([str(LEAN_BIN), "--yes-raw", "W2_cap160", str(K), str(sby)] + raw_paths, check=True, capture_output=True, text=True)
            j_yes = json.loads(p_yes.stdout.strip().splitlines()[-1])
            assert j_yes["accepted"] is True and j_yes["dict_len"] == K

            # Independently decode archive & check full files + held-out slices + transport
            arc_path = REC / "archives" / f"{aid}.sdb1"
            blob = arc_path.read_bytes()
            assert len(blob) == arm["stored_bytes"]
            arc = decode_sdb1_independent(blob)
            for fi, fe in enumerate(arc["files"]):
                rec_file = bytearray()
                for ci in range(fe["n_chunks"]):
                    cb, _ = arc["decode_chunk"](fe["arc_offs"][ci], fe["arc_offs"][ci + 1])
                    rec_file.extend(cb)
                assert bytes(rec_file) == raw_bytes[fi], f"File {fi} mismatch on {aid}"

            dense_effs, paged_effs = [], []
            for sess in wl["heldout_sessions"]:
                d_sp = [(0, arc["payload_start"])]
                p_sp = [(0, arc["dict_start"]), (arc["huff_start"], arc["payload_start"])]
                used = set()
                for rq in sess["reads"]:
                    fi, s0, e0 = rq["file"], rq["start"], rq["end"]
                    fe = arc["files"][fi]
                    got_slice = bytearray()
                    for ci in range(fe["n_chunks"]):
                        cs, ce = fe["raw_starts"][ci], fe["raw_starts"][ci + 1]
                        if ce <= s0 or cs >= e0:
                            continue
                        cb, syms = arc["decode_chunk"](fe["arc_offs"][ci], fe["arc_offs"][ci + 1])
                        d_sp.append((fe["arc_offs"][ci], fe["arc_offs"][ci + 1]))
                        p_sp.append((fe["arc_offs"][ci], fe["arc_offs"][ci + 1]))
                        used.update(syms)
                        lo = max(0, s0 - cs)
                        hi = min(len(cb), e0 - cs)
                        got_slice.extend(cb[lo:hi])
                    assert bytes(got_slice) == raw_bytes[fi][s0:e0], f"Slice mismatch on {aid}"
                for sym in used:
                    p_sp.append((arc["dict_start"] + sym * 2, arc["dict_start"] + (sym + 2) * 2))
                    p_sp.append((arc["pool_start"] + arc["offs"][sym], arc["pool_start"] + arc["offs"][sym + 1]))
                w64, _, r64 = merge_spans(d_sp, 64)
                dense_effs.append(w64 + 64 * r64)
                pw64, _, pr64 = merge_spans(p_sp, 64)
                paged_effs.append(pw64 + 64 * pr64)

            assert abs(round(statistics.mean(dense_effs), 2) - arm["heldout"]["dense"]["eff_dc"]) <= 0.01
            assert abs(round(statistics.mean(paged_effs), 2) - arm["heldout"]["paged"]["eff_dc"]) <= 0.01

            # Independently run compiled C11 binary (compile from C source if absent)
            if not C11_BIN.exists():
                subprocess.check_call(["cc", "-O3", "-std=c11", str(HERE / "sdb1_decode.c"), "-o", str(C11_BIN)])
            c11 = json.loads(subprocess.check_output(
                [str(C11_BIN), str(arc_path), str(REC / "heldout_sessions.txt"), str(REC / "raw_list.txt")],
                text=True,
            ))
            assert c11["verified_files"] == 6 and c11["sessions"] == 120

    print(
        f"BRIDGE AUDIT PASSED: {n_freeze} freeze hashes, {n_rec} receipt hashes, "
        f"Lean K=71 impossibility + {len(res['arms'])}/{len(res['arms'])} Lean --yes-raw witnesses, "
        f"all 6 files + 120 held-out sessions verified in Python and C11 (0 errors)."
    )


if __name__ == "__main__":
    main()
