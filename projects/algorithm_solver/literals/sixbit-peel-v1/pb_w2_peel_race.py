#!/usr/bin/env python3
"""
Independent proof-logging Pseudo-Boolean (RoundingSat + VeriPB 3.0.2) encoder,
qualification harness, and matched single-core comparator supporting both
`W2_cap160` (`cap_bytes=160`) and `W2_uncapped` (`cap_bytes=None`).
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time

DEFAULT_CAP_BYTES = 160
MEM_LIMIT_BYTES = 4 * 1024 * 1024 * 1024
WALL_LIMIT_S = 60.0
REPLAY_LIMIT_S = 30.0
ROUNDINGSAT_BIN = os.environ.get("ROUNDINGSAT_BIN", "/tmp/sixbit-peel-race/bin/roundingsat")
VERIPB_BIN = os.environ.get("VERIPB_BIN", "/tmp/sixbit-peel-race/bin/veripb")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def collect_w2_entries_and_arcs(programs: list[str], cap_bytes: int | None) -> tuple[list[str], list[list[list[tuple[int, int]]]]]:
    """Enumerate all legal W2 dictionary entries strictly from input strings."""
    if not programs or any(not p for p in programs) or len(set(programs)) != len(programs):
        raise ValueError("W2 requires distinct nonempty programs")
    whole = set(programs)
    owners: dict[str, set[int]] = defaultdict(set)
    # Build SA-independent exact owners for <= cap_bytes (if capped) or via suffix-array limit
    if cap_bytes is not None:
        for fi, text in enumerate(programs):
            n = len(text)
            for start in range(n):
                byte_len = 0
                for end in range(start + 1, n + 1):
                    byte_len += len(text[end - 1].encode("utf-8"))
                    if byte_len > cap_bytes:
                        break
                    sub = text[start:end]
                    if sub not in whole:
                        owners[sub].add(fi)
    else:
        # Clean suffix-array max shared length per (fi, start) to avoid O(sum n^2) dict pressure on large uncapped strings
        # Still 100% standalone!
        seq: list[int] = []
        own: list[int] = []
        offs: list[int] = []
        for fi, text in enumerate(programs):
            offs.append(len(seq))
            for ch in text:
                seq.append(ord(ch))
                own.append(fi)
            seq.append(-1 - fi)
            own.append(fi)
        N = len(seq)
        uniq = sorted(set(seq))
        cm = {v: idx for idx, v in enumerate(uniq)}
        rk = [cm[v] for v in seq]
        sa = list(range(N))
        st = 1
        while st < N:
            sa.sort(key=lambda i: (rk[i], rk[i + st] if i + st < N else -1))
            tmp = [0] * N
            for idx in range(1, N):
                a, b = sa[idx - 1], sa[idx]
                pa = (rk[a], rk[a + st] if a + st < N else -1)
                pb = (rk[b], rk[b + st] if b + st < N else -1)
                tmp[b] = tmp[a] + (1 if pb != pa else 0)
            rk = tmp
            if rk[sa[-1]] == N - 1:
                break
            st <<= 1
        rpos = [0] * N
        for pos, suf in enumerate(sa):
            rpos[suf] = pos
        lcp = [0] * N
        h = 0
        for i in range(N):
            pos = rpos[i]
            if pos == 0:
                h = 0
                continue
            j = sa[pos - 1]
            while i + h < N and j + h < N and seq[i + h] == seq[j + h]:
                h += 1
            lcp[pos] = h
            if h > 0:
                h -= 1
        left = [0] * N
        for pos in range(1, N):
            left[pos] = lcp[pos] if own[sa[pos]] != own[sa[pos - 1]] else min(left[pos - 1], lcp[pos])
        right = [0] * N
        for pos in range(N - 2, -1, -1):
            right[pos] = lcp[pos + 1] if own[sa[pos]] != own[sa[pos + 1]] else min(right[pos + 1], lcp[pos + 1])

        shared_words: set[str] = set()
        for fi, text in enumerate(programs):
            bo = offs[fi]
            n = len(text)
            for start in range(n):
                pos = rpos[bo + start]
                ml = min(n - start, max(left[pos], right[pos]))
                # single char always eligible
                shared_words.add(text[start : start + 1])
                for end in range(start + 2, start + ml + 1):
                    sub = text[start:end]
                    if sub not in whole:
                        shared_words.add(sub)
        words = sorted(shared_words)
        word_idx = {w: i + 1 for i, w in enumerate(words)}
        per_file: list[list[list[tuple[int, int]]]] = []
        for fi, text in enumerate(programs):
            bo = offs[fi]
            n = len(text)
            f_starts: list[list[tuple[int, int]]] = [[] for _ in range(n)]
            for start in range(n):
                pos = rpos[bo + start]
                ml = min(n - start, max(left[pos], right[pos]))
                # End=start+1 single char:
                w1 = text[start : start + 1]
                if w1 in word_idx:
                    f_starts[start].append((start + 1, word_idx[w1]))
                for end in range(start + 2, start + ml + 1):
                    widx = word_idx.get(text[start:end])
                    if widx is not None:
                        f_starts[start].append((end, widx))
            per_file.append(f_starts)
        return words, per_file

    # Capped path: build words and direct per_file arcs cleanly
    words = sorted(w for w, files in owners.items() if len(w) == 1 or len(files) >= 2)
    word_idx = {w: i + 1 for i, w in enumerate(words)}
    per_file_cap: list[list[list[tuple[int, int]]]] = []
    for text in programs:
        n = len(text)
        f_starts: list[list[tuple[int, int]]] = [[] for _ in range(n)]
        for start in range(n):
            byte_len = 0
            for end in range(start + 1, n + 1):
                byte_len += len(text[end - 1].encode("utf-8"))
                if byte_len > cap_bytes:
                    break
                widx = word_idx.get(text[start:end])
                if widx is not None:
                    f_starts[start].append((end, widx))
        per_file_cap.append(f_starts)
    return words, per_file_cap


def encode_w2_opb(programs: list[str], budget: int, out_path: Path, cap_bytes: int | None = DEFAULT_CAP_BYTES) -> dict:
    """Encode W2 path-flow feasibility at `budget` in Pseudo-Boolean OPB format."""
    words, per_file_starts = collect_w2_entries_and_arcs(programs, cap_bytes=cap_bytes)
    n_words = len(words)

    arcs: list[int] = []
    next_var = n_words + 1
    out_edges: list[list[list[int]]] = []
    in_edges: list[list[list[int]]] = []
    num_constraints = 1
    num_equalities = 0

    for fi, text in enumerate(programs):
        n = len(text)
        f_out = [[] for _ in range(n + 1)]
        f_in = [[] for _ in range(n + 1)]
        f_starts = per_file_starts[fi]
        for start in range(n):
            for end, wvar in f_starts[start]:
                avar = next_var
                next_var += 1
                arcs.append(wvar)
                f_out[start].append(avar)
                f_in[end].append(avar)
        out_edges.append(f_out)
        in_edges.append(f_in)
        for pos in range(n + 1):
            if pos == 0 or pos == n or f_out[pos] or f_in[pos]:
                num_constraints += 1
                num_equalities += 1

    num_constraints += len(arcs)
    total_vars = next_var - 1

    with out_path.open("w", encoding="ascii", buffering=1024 * 1024) as f:
        f.write(f"* #variable= {total_vars} #constraint= {num_constraints} #equal= {num_equalities} intsize= 32\n")
        if n_words > 0:
            terms = " ".join(f"-1 x{i}" for i in range(1, n_words + 1))
            f.write(f"{terms} >= -{budget} ;\n")
        else:
            f.write(f"0 >= -{budget} ;\n")

        for fi, text in enumerate(programs):
            n = len(text)
            f_out = out_edges[fi]
            f_in = in_edges[fi]
            for pos in range(n + 1):
                outs = f_out[pos]
                ins = f_in[pos]
                if pos == 0:
                    lhs = " ".join(f"+1 x{a}" for a in outs)
                    f.write(f"{lhs} = 1 ;\n")
                elif pos == n:
                    lhs = " ".join(f"+1 x{a}" for a in ins)
                    f.write(f"{lhs} = 1 ;\n")
                elif outs or ins:
                    lhs = " ".join([f"+1 x{a}" for a in ins] + [f"-1 x{a}" for a in outs])
                    f.write(f"{lhs} = 0 ;\n")

        lines = []
        for idx, wvar in enumerate(arcs):
            avar = n_words + 1 + idx
            lines.append(f"+1 x{wvar} -1 x{avar} >= 0 ;\n")
            if len(lines) >= 8192:
                f.writelines(lines)
                lines.clear()
        if lines:
            f.writelines(lines)

    return {
        "words": words,
        "num_words": n_words,
        "num_arcs": len(arcs),
        "num_vars": total_vars,
        "num_constraints": num_constraints,
        "opb_bytes": out_path.stat().st_size,
    }


def parse_roundingsat_solution(stdout: str, words: list[str]) -> list[str] | None:
    true_vars: set[int] = set()
    saw_v = False
    for line in stdout.splitlines():
        if line.startswith("v "):
            saw_v = True
            for tok in line[2:].split():
                if tok.startswith("x"):
                    true_vars.add(int(tok[1:]))
    if not saw_v:
        return None
    return [words[idx - 1] for idx in range(1, len(words) + 1) if idx in true_vars]


def verify_witness_w2(programs: list[str], dictionary: list[str], budget: int, cap_bytes: int | None) -> tuple[bool, str]:
    if len(dictionary) > budget:
        return False, f"dictionary size {len(dictionary)} > budget {budget}"
    if len(set(dictionary)) != len(dictionary):
        return False, "duplicate dictionary entries"
    whole = set(programs)
    by_first: dict[str, list[str]] = defaultdict(list)
    for w in dictionary:
        if not w:
            return False, "empty entry"
        if w in whole:
            return False, f"whole-input entry forbidden: {w!r}"
        if len(w) > 1:
            if cap_bytes is not None and len(w.encode("utf-8")) > cap_bytes:
                return False, f"entry exceeds {cap_bytes} UTF-8 bytes ({len(w.encode('utf-8'))})"
            if sum(1 for p in programs if w in p) < 2:
                return False, f"multi-char entry appears in <2 files: {w!r}"
        by_first[w[0]].append(w)

    for fi, text in enumerate(programs):
        n = len(text)
        dp = [False] * (n + 1)
        dp[n] = True
        for i in range(n - 1, -1, -1):
            for w in by_first.get(text[i], []):
                if text.startswith(w, i) and dp[i + len(w)]:
                    dp[i] = True
                    break
        if not dp[0]:
            return False, f"failed to rebuild file {fi}"
    return True, "ok"


def _limit_child(mem_bytes: int):
    def _preexec():
        resource.setrlimit(resource.RLIMIT_AS, (mem_bytes, mem_bytes))
    return _preexec


def solve_and_verify_pb(
    programs: list[str],
    budget: int,
    work_dir: Path,
    prefix: str,
    cap_bytes: int | None = DEFAULT_CAP_BYTES,
    wall_limit_s: float = WALL_LIMIT_S,
    mem_bytes: int = MEM_LIMIT_BYTES,
    replay_limit_s: float = REPLAY_LIMIT_S,
) -> dict:
    opb_path = work_dir / f"{prefix}.opb"
    pbp_path = work_dir / f"{prefix}.pbp"

    t0 = time.perf_counter()
    enc = encode_w2_opb(programs, budget, opb_path, cap_bytes=cap_bytes)
    t_enc = time.perf_counter() - t0
    remaining_s = max(0.01, wall_limit_s - t_enc)

    cmd = [
        "taskset", "-c", "0",
        ROUNDINGSAT_BIN,
        "--print-sol=1",
        f"--proof-log={pbp_path}",
        str(opb_path),
    ]
    t_s0 = time.perf_counter()
    timed_out = False
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=remaining_s,
            preexec_fn=_limit_child(mem_bytes),
            check=False,
        )
        rc = proc.returncode
        stdout = proc.stdout
        stderr = proc.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        rc = None
        stdout = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
    t_solver = time.perf_counter() - t_s0
    total_wall = time.perf_counter() - t0
    # Caller runs in fresh subprocess per job, so ru_maxrss reflects this single job
    peak_rss_bytes = int(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * 1024)

    status = "TIMEOUT" if timed_out else "UNKNOWN"
    for line in stdout.splitlines():
        if line.startswith("s "):
            tag = line[2:].strip()
            if tag == "UNSATISFIABLE":
                status = "UNSAT"
            elif tag == "SATISFIABLE":
                status = "SAT"
            else:
                status = tag
            break
    if not timed_out and status == "UNKNOWN" and rc not in (0, 10, 20):
        status = f"ERROR_RC_{rc}"

    proof_bytes = pbp_path.stat().st_size if pbp_path.exists() else 0
    replay_ok = None
    replay_seconds = None
    replay_note = None
    dictionary = None

    if status == "UNSAT" and pbp_path.exists():
        rp0 = time.perf_counter()
        try:
            vp = subprocess.run(
                [VERIPB_BIN, str(opb_path), str(pbp_path)],
                capture_output=True,
                text=True,
                timeout=replay_limit_s,
                check=False,
            )
            replay_seconds = time.perf_counter() - rp0
            replay_ok = vp.returncode == 0
            replay_note = (vp.stdout + vp.stderr).strip()[-300:]
        except subprocess.TimeoutExpired:
            replay_seconds = time.perf_counter() - rp0
            replay_ok = False
            replay_note = f"veripb exceeded {replay_limit_s}s"
    elif status == "SAT":
        rp0 = time.perf_counter()
        dictionary = parse_roundingsat_solution(stdout, enc["words"])
        if dictionary is None:
            replay_ok = False
            replay_note = "no assignment line"
        else:
            replay_ok, replay_note = verify_witness_w2(programs, dictionary, budget, cap_bytes=cap_bytes)
        replay_seconds = time.perf_counter() - rp0

    return {
        "budget": budget,
        "cap_bytes": cap_bytes,
        "status": status,
        "returncode": rc,
        "model_seconds": round(t_enc, 6),
        "solver_wall_seconds": round(t_solver, 6),
        "total_wall_seconds": round(total_wall, 6),
        "peak_rss_bytes": peak_rss_bytes,
        "opb_bytes": enc["opb_bytes"],
        "num_words": enc["num_words"],
        "num_arcs": enc["num_arcs"],
        "num_vars": enc["num_vars"],
        "num_constraints": enc["num_constraints"],
        "proof_bytes": proof_bytes,
        "replay_ok": replay_ok,
        "replay_seconds": None if replay_seconds is None else round(replay_seconds, 6),
        "replay_note": replay_note,
        "dictionary_len": None if dictionary is None else len(dictionary),
        "stderr_tail": stderr.strip()[-300:],
        "opb_path": str(opb_path),
        "pbp_path": str(pbp_path),
    }


def qualify() -> dict:
    s160 = "".join(chr(0x00C0 + i) for i in range(80))
    s162 = "".join(chr(0x00C0 + i) for i in range(81))
    assert len(s160.encode("utf-8")) == 160
    assert len(s162.encode("utf-8")) == 162

    cases = [
        ("newline-yes", ["a\nbx", "c\nby"], 5, 160, "SAT"),
        ("newline-no", ["a\nbx", "c\nby"], 4, 160, "UNSAT"),
        ("repeated-one-file", ["abab", "cd"], 3, 160, "UNSAT"),
        ("repeated-cross-file-yes", ["abcde", "abcfg"], 5, 160, "SAT"),
        ("repeated-cross-file-no", ["abcde", "abcfg"], 4, 160, "UNSAT"),
        ("whole-input-excluded", ["ab", "abx"], 2, 160, "UNSAT"),
        ("four-string-gap-no", ["axcy", "cyax", "aycx", "cxay"], 3, 160, "UNSAT"),
        ("four-string-gap-yes", ["axcy", "cyax", "aycx", "cxay"], 4, 160, "SAT"),
        ("utf8-at-160-bytes", ["a" + s160 + "b", "c" + s160 + "d"], 5, 160, "SAT"),
        ("utf8-over-160-bytes", ["a" + s162 + "b", "c" + s162 + "d"], 5, 160, "UNSAT"),
        ("utf8-over-160-uncapped-sat", ["a" + s162 + "b", "c" + s162 + "d"], 5, None, "SAT"),
        ("uncapped-four-string-no", ["axcy", "cyax", "aycx", "cxay"], 3, None, "UNSAT"),
    ]

    results = []
    unsat_sample = None
    with tempfile.TemporaryDirectory(prefix="w2-pb-peel-qual-") as tmp:
        wdir = Path(tmp)
        for name, progs, budget, cap_b, expected in cases:
            r = solve_and_verify_pb(progs, budget, wdir, name, cap_bytes=cap_b, wall_limit_s=20.0)
            assert r["status"] == expected, f"{name}: expected {expected}, got {r['status']} ({r})"
            assert r["replay_ok"] is True, f"{name}: replay failed: {r['replay_note']}"
            if expected == "UNSAT" and unsat_sample is None:
                unsat_sample = (r["opb_path"], r["pbp_path"])
            clean_r = {k: v for k, v in r.items() if k not in ("opb_path", "pbp_path")}
            results.append({"name": name, "expected": expected, **clean_r})

        opb_s, pbp_s = unsat_sample
        bad_pbp = wdir / "corrupted.pbp"
        lines = Path(pbp_s).read_text(encoding="utf-8").splitlines()
        assert len(lines) >= 2
        lines[-1] = "u >= 999999 ;"
        bad_pbp.write_text("\n".join(lines) + "\n", encoding="utf-8")
        vp_bad = subprocess.run([VERIPB_BIN, opb_s, str(bad_pbp)], capture_output=True, text=True, check=False)
        assert vp_bad.returncode != 0, "VeriPB failed to reject corrupted proof!"
        results.append({
            "name": "corrupted-proof-rejected",
            "expected": "REJECT",
            "status": "REJECTED",
            "returncode": vp_bad.returncode,
            "replay_ok": False,
        })

    return {
        "schema": "bits-pb-peel-qualification/v1",
        "encoder_sha256": sha256_file(Path(__file__)),
        "roundingsat_sha256": sha256_file(Path(ROUNDINGSAT_BIN)),
        "veripb_sha256": sha256_file(Path(VERIPB_BIN)),
        "all_passed": True,
        "cases": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--qualify", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.qualify:
        res = qualify()
        if args.out:
            args.out.write_text(json.dumps(res, indent=2), encoding="utf-8")
        print(json.dumps(res, indent=2))
        return 0
    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
