#!/usr/bin/env python3
"""
Independent proof-logging Pseudo-Boolean (RoundingSat + VeriPB) encoder,
qualification harness, and matched single-core 4-GiB / 60-s comparator for W2.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import tempfile
import time

CAP_BYTES = 160
MEM_LIMIT_BYTES = 4 * 1024 * 1024 * 1024
WALL_LIMIT_S = 60.0
REPLAY_LIMIT_S = 30.0
ROUNDINGSAT_BIN = "/tmp/sixbit-pb-race/bin/roundingsat"
VERIPB_BIN = "/tmp/sixbit-pb-race/bin/veripb"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def collect_w2_entries(programs: list[str]) -> list[str]:
    """Enumerate all legal W2 dictionary entries strictly from input strings."""
    if not programs or any(not p for p in programs) or len(set(programs)) != len(programs):
        raise ValueError("W2 requires distinct nonempty programs")
    whole = set(programs)
    owners: dict[str, set[int]] = defaultdict(set)
    for fi, text in enumerate(programs):
        n = len(text)
        for start in range(n):
            byte_len = 0
            for end in range(start + 1, n + 1):
                byte_len += len(text[end - 1].encode("utf-8"))
                if byte_len > CAP_BYTES:
                    break
                sub = text[start:end]
                if sub not in whole:
                    owners[sub].add(fi)
    return sorted(w for w, files in owners.items() if len(w) == 1 or len(files) >= 2)


def encode_w2_opb(programs: list[str], budget: int, out_path: Path) -> dict:
    """Encode W2 path-flow feasibility at `budget` in Pseudo-Boolean OPB format."""
    words = collect_w2_entries(programs)
    n_words = len(words)
    word_idx = {w: i + 1 for i, w in enumerate(words)}
    lengths = sorted({len(w) for w in words})

    # Arc variables start at n_words + 1. Keep adjacency per file & position.
    arcs: list[int] = []  # word var (1..n_words) for each arc
    next_var = n_words + 1
    out_edges: list[list[list[int]]] = []
    in_edges: list[list[list[int]]] = []
    num_constraints = 1  # budget constraint
    num_equalities = 0

    for text in programs:
        n = len(text)
        f_out = [[] for _ in range(n + 1)]
        f_in = [[] for _ in range(n + 1)]
        for start in range(n):
            for width in lengths:
                end = start + width
                if end > n:
                    break
                wvar = word_idx.get(text[start:end])
                if wvar is None:
                    continue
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

    num_constraints += len(arcs)  # coupling: +1 x_w -1 x_a >= 0
    total_vars = next_var - 1

    with out_path.open("w", encoding="ascii", buffering=1024 * 1024) as f:
        f.write(f"* #variable= {total_vars} #constraint= {num_constraints} #equal= {num_equalities} intsize= 32\n")
        # 1. Dictionary cardinality budget: sum(-1 x_w) >= -budget
        if n_words > 0:
            terms = " ".join(f"-1 x{i}" for i in range(1, n_words + 1))
            f.write(f"{terms} >= -{budget} ;\n")
        else:
            f.write(f"0 >= -{budget} ;\n")

        # 2. Path flow conservation per file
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

        # 3. Activation coupling: +1 x_w -1 x_a >= 0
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


def verify_witness_w2(programs: list[str], dictionary: list[str], budget: int) -> tuple[bool, str]:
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
            if len(w.encode("utf-8")) > CAP_BYTES:
                return False, f"entry exceeds {CAP_BYTES} UTF-8 bytes ({len(w.encode('utf-8'))})"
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
    wall_limit_s: float = WALL_LIMIT_S,
    mem_bytes: int = MEM_LIMIT_BYTES,
    replay_limit_s: float = REPLAY_LIMIT_S,
) -> dict:
    opb_path = work_dir / f"{prefix}.opb"
    pbp_path = work_dir / f"{prefix}.pbp"

    t0 = time.perf_counter()
    enc = encode_w2_opb(programs, budget, opb_path)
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
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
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
    usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    peak_rss_bytes = int(max(usage_after.ru_maxrss, usage_before.ru_maxrss) * 1024)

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
            replay_ok, replay_note = verify_witness_w2(programs, dictionary, budget)
        replay_seconds = time.perf_counter() - rp0

    return {
        "budget": budget,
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
    # Two distinct multi-byte blocks right at 160 B (80 x 2-byte chars) and just over (81 x 2-byte chars = 162 B)
    s160 = "".join(chr(0x00C0 + i) for i in range(80))
    s162 = "".join(chr(0x00C0 + i) for i in range(81))
    assert len(s160.encode("utf-8")) == 160
    assert len(s162.encode("utf-8")) == 162

    cases = [
        ("newline-yes", ["a\nbx", "c\nby"], 5, "SAT"),
        ("newline-no", ["a\nbx", "c\nby"], 4, "UNSAT"),
        ("repeated-one-file", ["abab", "cd"], 3, "UNSAT"),
        ("repeated-cross-file-yes", ["abcde", "abcfg"], 5, "SAT"),
        ("repeated-cross-file-no", ["abcde", "abcfg"], 4, "UNSAT"),
        ("whole-input-excluded", ["ab", "abx"], 2, "UNSAT"),
        ("four-string-gap-no", ["axcy", "cyax", "aycx", "cxay"], 3, "UNSAT"),
        ("four-string-gap-yes", ["axcy", "cyax", "aycx", "cxay"], 4, "SAT"),
        ("utf8-at-160-bytes", ["a" + s160 + "b", "c" + s160 + "d"], 5, "SAT"),
        ("utf8-over-160-bytes", ["a" + s162 + "b", "c" + s162 + "d"], 5, "UNSAT"),
    ]

    results = []
    unsat_sample = None
    with tempfile.TemporaryDirectory(prefix="w2-pb-qual-") as tmp:
        wdir = Path(tmp)
        for name, progs, budget, expected in cases:
            r = solve_and_verify_pb(progs, budget, wdir, name, wall_limit_s=20.0)
            assert r["status"] == expected, f"{name}: expected {expected}, got {r['status']} ({r})"
            assert r["replay_ok"] is True, f"{name}: replay failed: {r['replay_note']}"
            if expected == "UNSAT" and unsat_sample is None:
                unsat_sample = (r["opb_path"], r["pbp_path"])
            clean_r = {k: v for k, v in r.items() if k not in ("opb_path", "pbp_path")}
            results.append({"name": name, "expected": expected, **clean_r})

        # Negative test: corrupt a UNSAT proof and ensure VeriPB rejects it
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
        "schema": "bits-pb-qualification/v1",
        "cap_bytes": CAP_BYTES,
        "encoder_sha256": sha256_file(Path(__file__)),
        "roundingsat_sha256": sha256_file(Path(ROUNDINGSAT_BIN)),
        "veripb_sha256": sha256_file(Path(VERIPB_BIN)),
        "all_passed": True,
        "cases": results,
    }


def run_a08_race(instances_path: Path, gamma_root: Path, work_dir: Path) -> dict:
    raw = json.loads(instances_path.read_text(encoding="utf-8"))
    a08 = raw["corpora"]["A08"]
    programs = a08["programs"]
    work_dir.mkdir(parents=True, exist_ok=True)

    pb_res = solve_and_verify_pb(
        programs,
        budget=70,
        work_dir=work_dir,
        prefix="a08_budget70",
        wall_limit_s=WALL_LIMIT_S,
        mem_bytes=MEM_LIMIT_BYTES,
        replay_limit_s=REPLAY_LIMIT_S,
    )
    # Remove large temp OPB/PBP files immediately after measuring
    for key in ("opb_path", "pbp_path"):
        p = Path(pb_res.pop(key))
        if p.exists():
            p.unlink()

    # Arm 2: Frozen Six-Bit worker under the exact same taskset -c 0 + 4 GiB RLIMIT_AS + 60s wall cap
    bits_worker = gamma_root / "projects/algorithm_solver/literals/sixbit-outside-baseline-v1/bits_worker.py"
    check_cert = gamma_root / "projects/algorithm_solver/literals/capacity-ladder-v1/check_certificate.py"
    ckpt_path = work_dir / "bits_a08_checkpoint.json"
    if ckpt_path.exists():
        ckpt_path.unlink()

    req = json.dumps({
        "corpus_id": "A08",
        "programs": programs,
        "arm": "r3_baseline_plus_gated_tree",
        "wall_limit_s": WALL_LIMIT_S,
        "mem_mib": 4096,
        "rule_path": str(gamma_root / "projects/algorithm_solver/literals/capacity-hybrid-certificate-v1/frozen_gating_rule.json"),
    })
    # Run Six-Bit in a separate helper process so its own child ru_maxrss is isolated from RoundingSat's.
    helper_code = """
import json, os, resource, subprocess, sys, time
req, bits_worker, ckpt_path, wall_s, mem_bytes = sys.argv[1:]
wall_s = float(wall_s); mem_bytes = int(mem_bytes)
env = dict(os.environ, W2_CHECKPOINT=ckpt_path)
t0 = time.perf_counter()
timed_out = False
try:
    p = subprocess.run(
        ['taskset', '-c', '0', sys.executable, bits_worker, '--worker'],
        input=req, capture_output=True, text=True, env=env, timeout=wall_s,
        preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_AS, (mem_bytes, mem_bytes)),
        check=False,
    )
    rc, out, err = p.returncode, p.stdout, p.stderr
except subprocess.TimeoutExpired as exc:
    timed_out = True; rc = None
    out = (exc.stdout.decode('utf-8', 'replace') if isinstance(exc.stdout, bytes) else exc.stdout) or ''
    err = (exc.stderr.decode('utf-8', 'replace') if isinstance(exc.stderr, bytes) else exc.stderr) or ''
wall = time.perf_counter() - t0
rss = int(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * 1024)
print(json.dumps({'rc': rc, 'timed_out': timed_out, 'wall': wall, 'rss': rss, 'stdout': out, 'stderr': err}))
"""
    hp = subprocess.run(
        [sys.executable, "-c", helper_code, req, str(bits_worker), str(ckpt_path), str(WALL_LIMIT_S), str(MEM_LIMIT_BYTES)],
        capture_output=True,
        text=True,
        check=True,
    )
    hres = json.loads(hp.stdout)
    bits_rc = hres["rc"]
    bits_timed_out = hres["timed_out"]
    bits_wall = hres["wall"]
    bits_rss = hres["rss"]
    bits_stdout = hres["stdout"]
    bits_stderr = hres["stderr"]

    ckpt = json.loads(ckpt_path.read_text(encoding="utf-8")) if ckpt_path.exists() else None
    out_rec = json.loads(bits_stdout) if (not bits_timed_out and bits_stdout.strip().startswith("{")) else None

    # Save standalone A08 cert (with Refutes=70) from checkpoint or final output and time independent replay
    cert = (out_rec or {}).get("certificate") or (ckpt or {}).get("certificate")
    dictionary = (out_rec or {}).get("dictionary") or (ckpt or {}).get("dictionary")
    cert_bytes = len(json.dumps(cert).encode("utf-8")) if cert else 0

    replay_ok = None
    replay_seconds = None
    replay_info = None
    if cert:
        cert_file = work_dir / "bits_a08_cert.json"
        prog_file = work_dir / "bits_a08_programs.json"
        cert_file.write_text(json.dumps(cert), encoding="utf-8")
        prog_file.write_text(json.dumps({"programs": programs}), encoding="utf-8")
        # Independent check via repo's verify_independent.py
        vi_path = gamma_root / "projects/algorithm_solver/literals/capacity-hybrid-certificate-v1/verify_independent.py"
        rt0 = time.perf_counter()
        vp = subprocess.run(
            [sys.executable, "-c", (
                f"import json, sys; sys.path.insert(0, {str(vi_path.parent)!r}); "
                "import verify_independent as vi; "
                f"progs=json.load(open({str(prog_file)!r}))['programs']; "
                f"cert=json.load(open({str(cert_file)!r})); "
                "res = vi.verify_certificate(progs, cert, enforce_caps=True); "
                "print(json.dumps(res)); "
                "sys.exit(0 if (res.get('valid') and int(res.get('certified_lower_bound', 0)) >= 71) else 1)"
            )],
            capture_output=True,
            text=True,
            timeout=REPLAY_LIMIT_S,
            check=False,
        )
        replay_seconds = time.perf_counter() - rt0
        replay_ok = vp.returncode == 0
        replay_info = json.loads(vp.stdout) if (replay_ok and vp.stdout.strip().startswith("{")) else None
        cert_file.unlink(missing_ok=True)
        prog_file.unlink(missing_ok=True)

    return {
        "schema": "bits-a08-budget70-race/v1",
        "host": {
            "node": platform.node(),
            "machine": platform.machine(),
            "release": platform.release(),
            "python": platform.python_version(),
        },
        "limits": {
            "cores": 1,
            "taskset": "0",
            "mem_limit_bytes": MEM_LIMIT_BYTES,
            "wall_limit_seconds": WALL_LIMIT_S,
            "replay_limit_seconds": REPLAY_LIMIT_S,
        },
        "encoder_sha256": sha256_file(Path(__file__)),
        "roundingsat_sha256": sha256_file(Path(ROUNDINGSAT_BIN)),
        "veripb_sha256": sha256_file(Path(VERIPB_BIN)),
        "roundingsat_veripb": pb_res,
        "sixbit": {
            "returncode": bits_rc,
            "wall_seconds": round(bits_wall, 6),
            "timed_out": bits_timed_out,
            "first_checked_no_seconds": (ckpt or {}).get("solver_elapsed_seconds"),
            "certified_interval": (out_rec or ckpt or {}).get("certified_interval"),
            "certified_lb_source": (out_rec or ckpt or {}).get("certified_lb_source"),
            "peak_rss_bytes": (out_rec or {}).get("peak_rss_bytes") or bits_rss,
            "certificate_json_bytes": cert_bytes,
            "canonical_json_bytes": (replay_info or {}).get("canonical_json_bytes"),
            "nodes": (replay_info or {}).get("nodes"),
            "replay_ok": replay_ok,
            "replay_seconds": None if replay_seconds is None else round(replay_seconds, 6),
            "dict_len": len(dictionary) if dictionary else None,
            "stderr_tail": bits_stderr.strip()[-300:],
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--qualify", action="store_true")
    ap.add_argument("--race", action="store_true")
    ap.add_argument("--instances", type=Path)
    ap.add_argument("--gamma-root", type=Path, default=Path("/home/clocksmith/deco/gamma"))
    ap.add_argument("--work-dir", type=Path, default=Path("/tmp/sixbit-pb-race"))
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()

    if args.qualify:
        q = qualify()
        out_text = json.dumps(q, indent=2) + "\n"
        if args.out:
            args.out.write_text(out_text, encoding="utf-8")
        print(out_text)
    if args.race:
        if not args.instances:
            ap.error("--instances required with --race")
        r = run_a08_race(args.instances, args.gamma_root, args.work_dir)
        out_text = json.dumps(r, indent=2) + "\n"
        if args.out:
            args.out.write_text(out_text, encoding="utf-8")
        print(out_text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
