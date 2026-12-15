#!/usr/bin/env python3
"""Run the Common Bridge Experiment (SDB1) on the six three.js Storage files (A08, W2_cap160).

Connects Six-Bit exact entry-count minima (K*=72) to Selective Access read cost
using ONE identical encoder, wire format (SDB1), DP parsing policy, and compiled
C11 decoder across:
  - Min-Exact (K=72): published Lean-certified minimum witness (anc/a08-72.json)
  - Min-Alt   (K=72): equal-entry W2_cap160 control selected on the training split
  - Read-Opt  (K=96, 128, Auto): larger W2_cap160 dictionaries selected on the training split

Evaluates strictly on the frozen held-out read split and verifies every dictionary
and the K=71 impossibility certificate directly from raw UTF-8 files in Lean 4.
"""
from __future__ import annotations

import hashlib
import heapq
import json
import statistics
import struct
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
GAMMA = HERE.parent.parent
V3_ROOT = GAMMA / "projects/sixbit-v3"
LEAN_BIN = V3_ROOT / "lean_checker/.lake/build/bin/sixbit-lean-check"
COMPILE_NO_PY = V3_ROOT / "lean_checker/compile_witness.py"
COMPILE_YES_PY = V3_ROOT / "lean_checker/compile_yes_witness.py"
A08_CERT_71 = V3_ROOT / "a08_resolution/a08_cap160_71.cert.json"
C11_BIN = HERE / "sdb1_decode"
RECEIPTS_DIR = HERE / "receipts"

CHUNK_TARGET_BYTES = 256
MAX_CODE_LEN = 16


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def verify_freeze() -> None:
    p = subprocess.run(["shasum", "-a", "256", "-c", "SHA256SUMS-BRIDGE-FREEZE"], cwd=HERE, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"Freeze check failed:\n{p.stdout}\n{p.stderr}")


def check_w2_cap160(dictionary: list[str], progs: list[str]) -> None:
    if len(dictionary) != len(set(dictionary)):
        raise ValueError("Duplicate entries in dictionary")
    for s in dictionary:
        b = s.encode("utf-8")
        if len(b) == 0 or len(b) > 160:
            raise ValueError(f"Entry violates 1..160 byte cap: {s!r} ({len(b)} B)")
        files_with = sum(1 for p in progs if s in p)
        if len(s) == 1:
            if files_with < 1:
                raise ValueError(f"Single char not in corpus: {s!r}")
        else:
            if files_with < 2:
                raise ValueError(f"Multi-char piece not in >=2 files: {s!r}")


# --- Trie-accelerated exact DP parser ---
def build_trie(dictionary: list[str]):
    root: dict = {}
    for idx, s in enumerate(dictionary):
        node = root
        for ch in s:
            nxt = node.get(ch)
            if nxt is None:
                nxt = {}
                node[ch] = nxt
            node = nxt
        node[""] = idx
    return root


def dp_parse(text: str, trie: dict, weights: list[float]) -> list[int]:
    n = len(text)
    INF = 1e18
    dp = [INF] * (n + 1)
    prev = [-1] * (n + 1)
    tok = [-1] * (n + 1)
    dp[0] = 0.0
    for i in range(n):
        base = dp[i]
        if base >= INF:
            continue
        node = trie
        j = i
        while j < n:
            nxt = node.get(text[j])
            if nxt is None:
                break
            node = nxt
            j += 1
            sym = node.get("")
            if sym is not None:
                cand = base + weights[sym]
                if cand < dp[j]:
                    dp[j] = cand
                    prev[j] = i
                    tok[j] = sym
    if dp[n] >= INF:
        raise ValueError("Dictionary cannot spell file without escapes")
    out: list[int] = []
    cur = n
    while cur > 0:
        out.append(tok[cur])
        cur = prev[cur]
    out.reverse()
    return out


# --- Length-limited canonical Huffman (<= 16 bits) ---
def huffman_lengths(freqs: list[int], max_len: int = MAX_CODE_LEN) -> list[int]:
    K = len(freqs)
    active = [(f, i) for i, f in enumerate(freqs) if f > 0]
    lens = [0] * K
    if not active:
        return lens
    if len(active) == 1:
        lens[active[0][1]] = 1
        return lens

    # Build standard Huffman tree; if depth exceeds max_len, flatten frequencies softly
    scale = 1.0
    while True:
        heap = []
        uid = 0
        for f, sym in active:
            w = max(1, int(round(f ** scale)))
            heapq.heappush(heap, (w, uid, sym))
            uid += 1
        while len(heap) > 1:
            w1, _, n1 = heapq.heappop(heap)
            w2, _, n2 = heapq.heappop(heap)
            heapq.heappush(heap, (w1 + w2, uid, (n1, n2)))
            uid += 1
        root = heap[0][2]
        tmp = [0] * K

        def walk(node, d: int):
            if isinstance(node, int):
                tmp[node] = d
            else:
                walk(node[0], d + 1)
                walk(node[1], d + 1)

        walk(root, 0)
        if max(tmp) <= max_len:
            return tmp
        scale *= 0.85


def canonical_codes(lens: list[int]) -> dict[int, tuple[int, int]]:
    K = len(lens)
    count = [0] * (MAX_CODE_LEN + 1)
    for l in lens:
        if l > 0:
            count[l] += 1
    first_code = [0] * (MAX_CODE_LEN + 1)
    code = 0
    for l in range(1, MAX_CODE_LEN + 1):
        first_code[l] = code
        code = (code + count[l]) << 1
    next_code = list(first_code)
    codes: dict[int, tuple[int, int]] = {}
    for sym in range(K):
        l = lens[sym]
        if l > 0:
            codes[sym] = (next_code[l], l)
            next_code[l] += 1
    return codes


def encode_chunk_bits(tokens: list[int], codes: dict[int, tuple[int, int]]) -> bytes:
    out = bytearray(struct.pack("<H", len(tokens)))
    buf = 0
    nbits = 0
    for sym in tokens:
        c, l = codes[sym]
        buf = (buf << l) | c
        nbits += l
        while nbits >= 8:
            nbits -= 8
            out.append((buf >> nbits) & 0xFF)
    if nbits > 0:
        out.append((buf << (8 - nbits)) & 0xFF)
    return bytes(out)


def coalesce_ranges(spans: list[tuple[int, int]], gap: int) -> tuple[int, int, int]:
    """Return (wire_bytes, gap_bytes, num_reqs) after coalescing intervals within `gap`."""
    if not spans:
        return 0, 0, 0
    s = sorted(spans)
    # First compute exact union (logical bytes)
    u_lo, u_hi = s[0]
    merged0: list[tuple[int, int]] = []
    for a, b in s[1:]:
        if a <= u_hi:
            if b > u_hi:
                u_hi = b
        else:
            merged0.append((u_lo, u_hi))
            u_lo, u_hi = a, b
    merged0.append((u_lo, u_hi))
    logical = sum(b - a for a, b in merged0)

    if gap == 0:
        return logical, 0, len(merged0)

    c_lo, c_hi = merged0[0]
    merged_g: list[tuple[int, int]] = []
    for a, b in merged0[1:]:
        if a - c_hi <= gap:
            c_hi = b
        else:
            merged_g.append((c_lo, c_hi))
            c_lo, c_hi = a, b
    merged_g.append((c_lo, c_hi))
    wire = sum(b - a for a, b in merged_g)
    return wire, wire - logical, len(merged_g)


class EncodedArchive:
    def __init__(self, dictionary: list[str], progs: list[str]):
        self.dictionary = list(dictionary)
        self.K = len(dictionary)
        self.dict_bytes_list = [s.encode("utf-8") for s in dictionary]
        trie = build_trie(dictionary)

        # Pass 1: minimum-token DP parse
        unit_w = [1.0] * self.K
        parses1 = [dp_parse(p, trie, unit_w) for p in progs]
        freqs1 = [0] * self.K
        for toks in parses1:
            for t in toks:
                freqs1[t] += 1
        lens1 = huffman_lengths(freqs1)

        # Pass 2: minimum Huffman bit-cost DP parse (identical policy for all arms)
        bit_w = [float(lens1[i]) if lens1[i] > 0 else 16.0 for i in range(self.K)]
        self.parses = [dp_parse(p, trie, bit_w) for p in progs]
        freqs2 = [0] * self.K
        for toks in self.parses:
            for t in toks:
                freqs2[t] += 1
        self.huff_lens = huffman_lengths(freqs2)
        self.codes = canonical_codes(self.huff_lens)

        # Verify exact whole-file reconstruction in Python
        for fi, (p, toks) in enumerate(zip(progs, self.parses)):
            rec = "".join(dictionary[t] for t in toks)
            if rec != p:
                raise AssertionError(f"Python reconstruction mismatch on file {fi}")

        # Chunk each file at token boundaries targeting CHUNK_TARGET_BYTES
        self.file_chunks: list[list[tuple[int, int, list[int]]]] = []  # (raw_start, raw_end, tokens)
        for toks in self.parses:
            chunks = []
            cur_toks: list[int] = []
            raw_start = 0
            cur_bytes = 0
            for t in toks:
                cur_toks.append(t)
                cur_bytes += len(self.dict_bytes_list[t])
                if cur_bytes >= CHUNK_TARGET_BYTES:
                    chunks.append((raw_start, raw_start + cur_bytes, cur_toks))
                    raw_start += cur_bytes
                    cur_bytes = 0
                    cur_toks = []
            if cur_toks:
                chunks.append((raw_start, raw_start + cur_bytes, cur_toks))
            self.file_chunks.append(chunks)

        # Serialize dictionary table: (K+1) u16 offsets + literal byte pool
        pool = bytearray()
        offs = [0]
        for db in self.dict_bytes_list:
            pool.extend(db)
            offs.append(len(pool))
        self.dict_offs = offs
        dict_blob = bytearray()
        for o in offs:
            dict_blob.extend(struct.pack("<H", o))
        dict_blob.extend(pool)
        self.dict_blob = bytes(dict_blob)
        self.dict_pool_bytes = len(pool)

        # Huffman length table (K bytes)
        self.huff_blob = bytes(self.huff_lens)

        # Compute directory length and chunk payload offsets
        dir_len = sum(4 + (len(ch) + 1) * 6 for ch in self.file_chunks)
        self.dict_start = 16 + dir_len
        self.dict_pool_start = self.dict_start + (self.K + 1) * 2
        self.huff_start = self.dict_start + len(self.dict_blob)
        self.payload_start = self.huff_start + len(self.huff_blob)

        # Encode all chunks and record archive offsets
        payload = bytearray()
        self.chunk_arc_spans: list[list[tuple[int, int]]] = []
        dir_blob = bytearray()
        cur_off = self.payload_start
        for fi, chunks in enumerate(self.file_chunks):
            raw_len = len(progs[fi].encode("utf-8"))
            dir_blob.extend(struct.pack("<HH", raw_len, len(chunks)))
            spans = []
            for rs, re_, toks in chunks:
                dir_blob.extend(struct.pack("<HI", rs, cur_off))
                cbytes = encode_chunk_bits(toks, self.codes)
                payload.extend(cbytes)
                spans.append((cur_off, cur_off + len(cbytes)))
                cur_off += len(cbytes)
            dir_blob.extend(struct.pack("<HI", raw_len, cur_off))
            self.chunk_arc_spans.append(spans)

        header = struct.pack(
            "<4sHHIHH",
            b"SDB1",
            len(progs),
            self.K,
            len(dir_blob),
            len(self.dict_blob),
            len(self.huff_blob),
        )
        self.archive = header + bytes(dir_blob) + self.dict_blob + self.huff_blob + bytes(payload)
        self.total_tokens = sum(len(t) for t in self.parses)
        self.payload_bytes = len(payload)
        self.preamble_bytes = self.payload_start

    def eval_sessions(self, sessions: list[dict]) -> dict:
        def empty_acc():
            return {"logical": [], "wire_g0": [], "wire_g64": [], "gap_g64": [], "reqs_g0": [], "reqs_g64": [], "eff_dc": []}

        dense = empty_acc()
        paged = empty_acc()
        by_bucket_dense: dict[str, dict] = {}
        by_bucket_paged: dict[str, dict] = {}

        for sess in sessions:
            bkt = sess["bucket"]
            by_bucket_dense.setdefault(bkt, empty_acc())
            by_bucket_paged.setdefault(bkt, empty_acc())

            # Dense reads: full preamble [0, payload_start) + touched chunks
            d_spans = [(0, self.payload_start)]
            # Paged reads: header+dir [0, dict_start) + huff [huff_start, payload_start) + referenced dict entries + touched chunks
            p_spans = [(0, self.dict_start), (self.huff_start, self.payload_start)]
            used_syms: set[int] = set()

            for rq in sess["reads"]:
                fi, s0, e0 = rq["file"], rq["start"], rq["end"]
                for ci, (rs, re_, toks) in enumerate(self.file_chunks[fi]):
                    if re_ <= s0 or rs >= e0:
                        continue
                    cspan = self.chunk_arc_spans[fi][ci]
                    d_spans.append(cspan)
                    p_spans.append(cspan)
                    used_syms.update(toks)

            for sym in used_syms:
                # offset pair [sym, sym+1] -> 4 bytes in offset table
                p_spans.append((self.dict_start + sym * 2, self.dict_start + (sym + 2) * 2))
                # literal string bytes in dict pool
                p_spans.append((self.dict_pool_start + self.dict_offs[sym], self.dict_pool_start + self.dict_offs[sym + 1]))

            for spans, acc, b_acc in ((d_spans, dense, by_bucket_dense[bkt]), (p_spans, paged, by_bucket_paged[bkt])):
                w0, _, r0 = coalesce_ranges(spans, 0)
                w64, g64, r64 = coalesce_ranges(spans, 64)
                eff = w64 + 64 * r64
                for target in (acc, b_acc):
                    target["logical"].append(w0)
                    target["wire_g0"].append(w0)
                    target["wire_g64"].append(w64)
                    target["gap_g64"].append(g64)
                    target["reqs_g0"].append(r0)
                    target["reqs_g64"].append(r64)
                    target["eff_dc"].append(eff)

        def summarize(acc: dict) -> dict:
            return {k: round(statistics.mean(v), 2) for k, v in acc.items()}

        return {
            "dense": summarize(dense),
            "paged": summarize(paged),
            "dense_by_bucket": {k: summarize(v) for k, v in sorted(by_bucket_dense.items())},
            "paged_by_bucket": {k: summarize(v) for k, v in sorted(by_bucket_paged.items())},
        }


def build_min_alt_72(progs: list[str], train_sessions: list[dict]) -> tuple[list[str], list[dict]]:
    """Construct an equal-entry (K=72) W2_cap160 alternative selected strictly on train_sessions.

    All K=72 dictionaries that keep the 70 single characters outside {G, P, J} and cover
    {G, P, J} with 2 shared W2_cap160 pieces (one covering all 12 GPU occurrences, one
    covering both 'CPU via JavaScript' occurrences plus optional shared comment extension).
    """
    alpha = sorted(set("".join(progs)))
    base_70 = [c for c in alpha if c not in ("G", "P", "J")]
    assert len(base_70) == 70

    # Candidate extensions for the GPU piece (must cover every 'G' and every non-JavaScript 'P'):
    # Every 'G' in the corpus is followed by 'PU' (12/12 occurrences across 5/6 files),
    # and the only shorter/equal choices are 'GP' and 'GPU'.
    gpu_cands = ["GP", "GPU"]

    # Candidate extensions for the 'CPU via JavaScript' piece (appears in StorageBufferAttribute & StorageInstancedBufferAttribute)
    p3 = progs[3]
    p4 = progs[4]
    j_pos = p3.find("CPU via JavaScript")
    assert j_pos >= 0
    # Find maximal shared block around j_pos between p3 and p4 up to 160 bytes
    js_cands = [
        "PU via J",
        "CPU via J",
        "CPU via JavaScript",
        "on the CPU via JavaScript and then",
    ]
    # Also grow maximal common substrings containing "CPU via JavaScript" of lengths ~40, 80, 120, 155
    for target_len in (48, 96, 150):
        half = target_len // 2
        s = max(0, j_pos - half)
        e = min(len(p3), s + target_len)
        sub = p3[s:e]
        while len(sub.encode("utf-8")) > 160:
            sub = sub[:-1]
        if sub in p4 and "CPU via JavaScript" in sub and sub not in js_cands:
            js_cands.append(sub)

    best_dict = None
    best_eff = 1e18
    tried = []
    for gc in gpu_cands:
        for jc in js_cands:
            cand = sorted(base_70 + [gc, jc])
            if len(cand) != 72:
                continue
            try:
                check_w2_cap160(cand, progs)
                enc = EncodedArchive(cand, progs)
            except Exception:
                continue
            ev = enc.eval_sessions(train_sessions)
            eff = ev["dense"]["eff_dc"]
            tried.append({"gpu": gc, "js_len": len(jc), "stored": len(enc.archive), "train_dense_eff_dc": eff})
            if eff < best_eff:
                best_eff = eff
                best_dict = cand
    assert best_dict is not None and len(best_dict) == 72
    return best_dict, tried


def enumerate_w2_candidates(progs: list[str], train_sessions: list[dict], top_n: int = 320) -> list[str]:
    """Enumerate W2_cap160 shared substrings (len 2..160, files >= 2, freq >= 3)
    combining high-frequency short pieces and high-coverage medium pieces."""
    file_subs: list[Counter] = []
    for p in progs:
        c: Counter = Counter()
        n = len(p)
        for L in range(2, 17):
            for i in range(n - L + 1):
                c[p[i : i + L]] += 1
        for line in p.splitlines(keepends=True):
            if 2 <= len(line.encode("utf-8")) <= 160:
                c[line] += 1
            stripped = line.strip()
            if 2 <= len(stripped.encode("utf-8")) <= 160:
                c[stripped] += 1
        file_subs.append(c)

    doc_freq: Counter = Counter()
    tot_freq: Counter = Counter()
    for c in file_subs:
        for s, cnt in c.items():
            doc_freq[s] += 1
            tot_freq[s] += cnt

    # Compute how many times each substring occurs in the training read slices
    train_texts = [progs[r["file"]][r["start"] : r["end"]] for sess in train_sessions for r in sess["reads"]]
    n_sess = max(1, len(train_sessions))

    by_density = []
    by_total = []
    for s, df in doc_freq.items():
        if df < 2:
            continue
        tf = tot_freq[s]
        if tf < 4:
            continue
        blen = len(s.encode("utf-8"))
        if blen < 2 or blen > 160:
            continue
        # High-frequency compact pieces (short BPE units) shine on selective reads
        density = (tf * (blen - 1)) / (blen + 3.0)
        by_density.append((density, tf, -blen, s))
        by_total.append((tf * (blen - 1) - (blen + 3), tf, -blen, s))

    by_density.sort(reverse=True)
    by_total.sort(reverse=True)
    merged: list[str] = []
    seen: set[str] = set()
    for pool in (by_density[:240], by_total[:160]):
        for item in pool:
            s = item[3]
            if s not in seen:
                seen.add(s)
                merged.append(s)

    # Re-score merged pool by actual occurrence count inside training sessions
    rescored = []
    for s in merged:
        blen = len(s.encode("utf-8"))
        tr_occ = sum(t.count(s) for t in train_texts) / n_sess
        # Dense cold-read marginal heuristic: ~0.68 B saved per replaced char minus (blen+3) dict cost
        score = tr_occ * (blen - 1) * 0.68 - (blen + 3.0)
        rescored.append((score, tr_occ * (blen - 1), -blen, s))
    rescored.sort(reverse=True)
    return [x[3] for x in rescored[:top_n]]


def fit_read_opt_curve(progs: list[str], train_sessions: list[dict], max_k: int = 180) -> dict[str, list[str]]:
    """Greedily grow a W2_cap160 dictionary starting from the 73 single characters
    to minimize dense eff_dc strictly on train_sessions.
    """
    alpha = sorted(set("".join(progs)))
    current = list(alpha)  # K = 73
    candidates = enumerate_w2_candidates(progs, train_sessions, top_n=280)
    cand_set = [c for c in candidates if c not in current]

    # Precompute training slice texts for fast dynamic shortlist scoring
    train_texts = [progs[r["file"]][r["start"] : r["end"]] for sess in train_sessions for r in sess["reads"]]
    n_sess = max(1, len(train_sessions))
    cand_tr_occ = {s: sum(t.count(s) for t in train_texts) / n_sess for s in cand_set}

    enc = EncodedArchive(current, progs)
    cur_eff = enc.eval_sessions(train_sessions)["dense"]["eff_dc"]
    print(f"  [fit] start K={len(current)} stored={len(enc.archive)}B train_eff_dc={cur_eff:.2f}B")

    snapshots: dict[str, list[str]] = {}
    best_auto_dict = list(current)
    best_auto_eff = cur_eff
    stale_steps = 0

    while len(current) < max_k:
        # Score remaining candidates using live residual frequency (penalize substrings already inside added pieces)
        added_multi = current[73:]
        shortlist = []
        for s in cand_set:
            blen = len(s.encode("utf-8"))
            overlap = sum(1 for ex in added_multi if s in ex or ex in s)
            damp = 1.0 / (1.0 + 0.6 * overlap)
            est = damp * cand_tr_occ[s] * (blen - 1) * 0.68 - (blen + 3.0)
            shortlist.append((est, -blen, s))
        shortlist.sort(reverse=True)
        top_cands = [s for _, _, s in shortlist[:28]]

        step_best_s = None
        step_best_eff = 1e18
        for s in top_cands:
            trial = current + [s]
            t_enc = EncodedArchive(trial, progs)
            t_eff = t_enc.eval_sessions(train_sessions)["dense"]["eff_dc"]
            if t_eff < step_best_eff:
                step_best_eff = t_eff
                step_best_s = s

        if step_best_s is None:
            break
        current.append(step_best_s)
        cand_set.remove(step_best_s)
        cur_eff = step_best_eff
        K = len(current)
        if cur_eff < best_auto_eff - 0.05:
            best_auto_eff = cur_eff
            best_auto_dict = list(current)
            stale_steps = 0
        else:
            stale_steps += 1

        if K in (96, 128):
            snapshots[f"read_opt_{K}"] = list(current)
            print(f"  [fit] snapshot K={K} train_eff_dc={cur_eff:.2f}B (added {step_best_s!r})")
        if K >= 128 and stale_steps >= 10:
            print(f"  [fit] converged at best K={len(best_auto_dict)} train_eff_dc={best_auto_eff:.2f}B")
            break

    snapshots["read_opt_auto"] = best_auto_dict
    return snapshots


def lean_verify_no_71(raw_paths: list[str], work_dir: Path) -> dict:
    # Compile a08_cap160_71.cert.json -> .sbw and run sixbit-lean-check --raw
    q_path = work_dir / "a08_q71.json"
    progs = [Path(rp).read_text(encoding="utf-8") for rp in raw_paths]
    q_path.write_text(json.dumps({"programs": progs, "rule": "W2_cap160", "budget": 71}), encoding="utf-8")
    sbw = work_dir / "a08_71.sbw"
    p1 = subprocess.run([sys.executable, "-B", str(COMPILE_NO_PY), str(q_path), str(A08_CERT_71), str(sbw)], capture_output=True, text=True)
    if p1.returncode != 0:
        raise RuntimeError(f"compile_witness failed: {p1.stderr}")
    p2 = subprocess.run([str(LEAN_BIN), "--raw", "W2_cap160", "71", str(sbw)] + raw_paths, capture_output=True, text=True)
    lj = json.loads(p2.stdout.strip().splitlines()[-1])
    if p2.returncode != 0 or not lj.get("accepted"):
        raise RuntimeError(f"Lean --raw verification failed: {p2.stdout} {p2.stderr}")
    return lj


def lean_verify_yes(dictionary: list[str], raw_paths: list[str], work_dir: Path, tag: str) -> dict:
    K = len(dictionary)
    progs = [Path(rp).read_text(encoding="utf-8") for rp in raw_paths]
    q_path = work_dir / f"{tag}_q.json"
    d_path = work_dir / f"{tag}_d.json"
    sby = work_dir / f"{tag}.sby"
    q_path.write_text(json.dumps({"programs": progs, "rule": "W2_cap160", "budget": K}), encoding="utf-8")
    d_path.write_text(json.dumps(dictionary), encoding="utf-8")
    p1 = subprocess.run([sys.executable, "-B", str(COMPILE_YES_PY), str(q_path), str(d_path), str(sby)], capture_output=True, text=True)
    if p1.returncode != 0:
        raise RuntimeError(f"compile_yes_witness failed for {tag}: {p1.stderr}")
    p2 = subprocess.run([str(LEAN_BIN), "--yes-raw", "W2_cap160", str(K), str(sby)] + raw_paths, capture_output=True, text=True)
    lj = json.loads(p2.stdout.strip().splitlines()[-1])
    if p2.returncode != 0 or not lj.get("accepted"):
        raise RuntimeError(f"Lean --yes-raw failed for {tag}: {p2.stdout} {p2.stderr}")
    return lj


def run_c11_bench(arc_path: Path, sess_txt: Path, raw_list: Path) -> dict:
    p = subprocess.run([str(C11_BIN), str(arc_path), str(sess_txt), str(raw_list)], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"C11 decode failed for {arc_path.name}: {p.stderr}")
    return json.loads(p.stdout.strip())


def main() -> None:
    verify_freeze()
    workload = json.loads((HERE / "workload_freeze.json").read_text(encoding="utf-8"))
    raw_paths = [str(HERE / "raw_a08" / fm["local_name"]) for fm in workload["files"]]
    progs = [Path(rp).read_text(encoding="utf-8") for rp in raw_paths]
    train_sessions = workload["train_sessions"]
    heldout_sessions = workload["heldout_sessions"]

    RECEIPTS_DIR.mkdir(parents=True, exist_ok=True)
    dict_dir = RECEIPTS_DIR / "dictionaries"
    arc_dir = RECEIPTS_DIR / "archives"
    dict_dir.mkdir(exist_ok=True)
    arc_dir.mkdir(exist_ok=True)

    # Write C11 input lists for held-out evaluation
    raw_list = RECEIPTS_DIR / "raw_list.txt"
    raw_list.write_text("\n".join(raw_paths) + "\n", encoding="utf-8")
    sess_txt = RECEIPTS_DIR / "heldout_sessions.txt"
    sess_lines = []
    for s in heldout_sessions:
        parts = [str(len(s["reads"]))]
        for r in s["reads"]:
            parts.extend([str(r["file"]), str(r["start"]), str(r["end"])])
        sess_lines.append(" ".join(parts))
    sess_txt.write_text("\n".join(sess_lines) + "\n", encoding="utf-8")

    # 1. Verify K=71 impossibility in Lean 4 directly on raw_a08/*.js
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        print("Verifying A08 K=71 impossibility in Lean 4 --raw...")
        lean_no_71 = lean_verify_no_71(raw_paths, td_path)
        print(f"  Lean --raw K=71 refuted: lower_bound={lean_no_71['lower_bound']}, verify_ms={lean_no_71['verify_ms']}")

        # 2. Construct all arms strictly on train_sessions (never touching heldout_sessions)
        min_exact = json.loads((HERE / "min_exact_72.dict.json").read_text(encoding="utf-8"))
        print("Fitting equal-entry Min-Alt (K=72) on train split...")
        min_alt, min_alt_search = build_min_alt_72(progs, train_sessions)
        print("Fitting Read-Opt curve on train split...")
        ro_snaps = fit_read_opt_curve(progs, train_sessions, max_k=200)

        arms_order = [
            ("min_exact_72", "Min-Exact (K=72)", min_exact),
            ("min_alt_72", "Min-Alt (K=72, equal-entry)", min_alt),
            ("read_opt_96", "Read-Opt (K=96)", ro_snaps["read_opt_96"]),
            ("read_opt_128", "Read-Opt (K=128)", ro_snaps["read_opt_128"]),
            ("read_opt_auto", f"Read-Opt-Auto (K={len(ro_snaps['read_opt_auto'])})", ro_snaps["read_opt_auto"]),
        ]

        results = []
        for arm_id, label, dictionary in arms_order:
            check_w2_cap160(dictionary, progs)
            lean_yes = lean_verify_yes(dictionary, raw_paths, td_path, arm_id)
            enc = EncodedArchive(dictionary, progs)

            d_file = dict_dir / f"{arm_id}.dict.json"
            d_file.write_text(json.dumps(dictionary, indent=2) + "\n", encoding="utf-8")
            a_file = arc_dir / f"{arm_id}.sdb1"
            a_file.write_bytes(enc.archive)

            train_ev = enc.eval_sessions(train_sessions)
            held_ev = enc.eval_sessions(heldout_sessions)
            c11 = run_c11_bench(a_file, sess_txt, raw_list)

            row = {
                "arm_id": arm_id,
                "label": label,
                "K": len(dictionary),
                "dict_pool_bytes": enc.dict_pool_bytes,
                "dict_table_bytes": len(enc.dict_blob),
                "preamble_bytes": enc.preamble_bytes,
                "payload_bytes": enc.payload_bytes,
                "stored_bytes": len(enc.archive),
                "total_tokens": enc.total_tokens,
                "archive_sha256": sha256_bytes(enc.archive),
                "dict_sha256": sha256_bytes(d_file.read_bytes()),
                "lean_yes": lean_yes,
                "train": train_ev,
                "heldout": held_ev,
                "c11_heldout": c11,
            }
            results.append(row)
            d = held_ev["dense"]
            p = held_ev["paged"]
            print(
                f"  {label:30s} | K={len(dictionary):3d} | stored={len(enc.archive):5d}B "
                f"(dict={enc.dict_pool_bytes:4d}B) | dense wire64={d['wire_g64']:6.1f}B eff={d['eff_dc']:6.1f}B r64={d['reqs_g64']:.2f} "
                f"| paged eff={p['eff_dc']:6.1f}B (gap={p['gap_g64']:.1f}B) "
                f"| C11 cold={c11['cold_p50_us']:.2f}us warm={c11['warm_p50_us']:.2f}us | Lean={lean_yes['accepted']}"
            )

    summary = {
        "schema": "sdb1.bridge_results.v1",
        "corpus": workload["corpus"],
        "rule": workload["rule"],
        "raw_bytes": sum(fm["bytes"] for fm in workload["files"]),
        "workload_sha256": sha256_bytes((HERE / "workload_freeze.json").read_bytes()),
        "lean_impossibility_71": lean_no_71,
        "min_alt_search_log": min_alt_search,
        "arms": results,
    }
    res_path = RECEIPTS_DIR / "bridge_results.json"
    res_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    # Hash all receipts
    rec_files = sorted(
        [p.relative_to(RECEIPTS_DIR).as_posix() for p in RECEIPTS_DIR.rglob("*") if p.is_file() and p.name != "SHA256SUMS"]
    )
    (RECEIPTS_DIR / "SHA256SUMS").write_text(
        "\n".join(f"{sha256_bytes((RECEIPTS_DIR / rel).read_bytes())}  {rel}" for rel in rec_files) + "\n",
        encoding="utf-8",
    )
    print(f"\nWrote {res_path} and receipts/SHA256SUMS ({len(rec_files)} files).")


if __name__ == "__main__":
    main()
