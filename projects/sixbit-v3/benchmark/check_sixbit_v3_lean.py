#!/usr/bin/env python3
"""Formally verified raw-UTF-8 checker for Six-Bit v3 answers (both "yes" and "no").

Eliminates JSON parsing and Python checking from the TCB during timed e2e benchmark runs:
- Writes each corpus program to a raw on-disk UTF-8 file inside a temp dir.
- For "yes": compiles `dictionary.json` to an untrusted `.sby` witness via
  `compile_yes_witness.py` and formally verifies it directly against the raw UTF-8 files
  with `sixbit-lean-check --yes-raw` (`SixBitLean.verifyYes_sound`, zero `sorry`,
  axioms `[propext, Classical.choice, Quot.sound]`).
- For "no": compiles `certificate.json` (or `RANK`) to an untrusted `.sbw` witness via
  `compile_witness.py` and formally verifies it directly against the raw UTF-8 files
  with `sixbit-lean-check --raw` (`SixBitLean.verifyTopCert_sound`, zero `sorry`,
  axioms `[propext, Classical.choice, Quot.sound]`).

All raw-file writing, witness compilation, and Lean 4 verification run inside this
process tree, so the caller's cgroup memory/CPU/wall limits charge 100% of checking cost.

Usage:
  python3 check_sixbit_v3_lean.py <question.json> <out_dir> [--keep]
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
V3_ROOT = HERE.parent

SCRATCH_V3 = Path(os.environ.get("SIXBIT_V3_ROOT", "/home/x/deco-scratch/sixbit-v3"))
LEAN_BIN = SCRATCH_V3 / "lean_checker/.lake/build/bin/sixbit-lean-check"
COMPILE_NO_PY = SCRATCH_V3 / "lean_checker/compile_witness.py"
COMPILE_YES_PY = SCRATCH_V3 / "lean_checker/compile_yes_witness.py"
if not LEAN_BIN.exists():
    LEAN_BIN = V3_ROOT / "lean_checker/.lake/build/bin/sixbit-lean-check"
    COMPILE_NO_PY = V3_ROOT / "lean_checker/compile_witness.py"
    COMPILE_YES_PY = V3_ROOT / "lean_checker/compile_yes_witness.py"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    q_path = Path(sys.argv[1])
    out = Path(sys.argv[2])
    keep = "--keep" in sys.argv
    q = json.loads(q_path.read_text(encoding="utf-8"))
    ans = json.loads((out / "answer.json").read_text(encoding="utf-8"))
    K = int(q["budget"])
    rule = str(q["rule"])
    t0 = time.perf_counter()
    res: dict = {
        "answer": ans.get("answer"),
        "evidence": ans.get("evidence"),
        "accepted": False,
        "claim": ans.get("answer") in ("yes", "no"),
    }
    try:
        with tempfile.TemporaryDirectory() as td:
            direct_raw = q.get("raw_files")
            if (
                isinstance(direct_raw, list)
                and len(direct_raw) > 0
                and all(isinstance(p, str) and Path(p).is_file() for p in direct_raw)
            ):
                raw_paths = list(direct_raw)
                res["raw_input_mode"] = "direct_on_disk"
            else:
                raw_paths = []
                for i, txt in enumerate(q["programs"]):
                    rp = Path(td) / f"file_{i}.src"
                    rp.write_bytes(txt.encode("utf-8"))
                    raw_paths.append(str(rp))
                res["raw_input_mode"] = "materialized_from_question_json"

            if ans.get("answer") == "yes":
                dict_path = out / "dictionary.json"
                sby_path = out / "witness.sby"
                t_c0 = time.perf_counter()
                p1 = subprocess.run(
                    [sys.executable, "-B", str(COMPILE_YES_PY), str(q_path), str(dict_path), str(sby_path)],
                    capture_output=True, text=True,
                )
                res["compile_s"] = round(time.perf_counter() - t_c0, 3)
                if p1.returncode != 0 or not sby_path.exists():
                    res["error"] = f"compile_yes_witness failed: {p1.stderr.strip()[:250]}"
                else:
                    p2 = subprocess.run(
                        [str(LEAN_BIN), "--yes-raw", rule, str(K), str(sby_path)] + raw_paths,
                        capture_output=True, text=True,
                    )
                    raw_out = (p2.stdout or "").strip()
                    try:
                        lj = json.loads(raw_out.splitlines()[-1])
                    except Exception:
                        lj = {"accepted": False, "raw": raw_out[:250], "stderr": (p2.stderr or "")[:250]}
                    ok = (
                        p2.returncode == 0
                        and lj.get("accepted") is True
                        and lj.get("mode") == "yes_raw_utf8"
                        and int(lj.get("dict_len", K + 1)) <= K
                    )
                    res.update(
                        accepted=ok,
                        dictionary_len=lj.get("dict_len"),
                        lean_verify_ms=lj.get("verify_ms"),
                        lean_total_ms=lj.get("total_ms"),
                        verifier="sixbit-lean-check --yes-raw (Lean 4.36.0)",
                        witness_bytes=sby_path.stat().st_size,
                        witness_sha256=sha256_file(sby_path),
                    )
                    if not keep and sby_path.exists():
                        sby_path.unlink()

            elif ans.get("answer") == "no":
                cert_path = out / "certificate.json"
                sbw_path = out / "witness.sbw"
                c_arg = "RANK" if ans.get("evidence") == "block_rank" else str(cert_path)
                t_c0 = time.perf_counter()
                p1 = subprocess.run(
                    [sys.executable, "-B", str(COMPILE_NO_PY), str(q_path), c_arg, str(sbw_path)],
                    capture_output=True, text=True,
                )
                res["compile_s"] = round(time.perf_counter() - t_c0, 3)
                if p1.returncode != 0 or not sbw_path.exists():
                    res["error"] = f"compile_witness failed: {p1.stderr.strip()[:250]}"
                else:
                    p2 = subprocess.run(
                        [str(LEAN_BIN), "--raw", rule, str(K), str(sbw_path)] + raw_paths,
                        capture_output=True, text=True,
                    )
                    raw_out = (p2.stdout or "").strip()
                    try:
                        lj = json.loads(raw_out.splitlines()[-1])
                    except Exception:
                        lj = {"accepted": False, "raw": raw_out[:250], "stderr": (p2.stderr or "")[:250]}
                    ok = (
                        p2.returncode == 0
                        and lj.get("accepted") is True
                        and lj.get("mode") == "raw_utf8"
                        and int(lj.get("lower_bound", 0)) > K
                    )
                    res.update(
                        accepted=ok,
                        lower_bound=lj.get("lower_bound"),
                        lean_verify_ms=lj.get("verify_ms"),
                        lean_total_ms=lj.get("total_ms"),
                        verifier="sixbit-lean-check --raw (Lean 4.36.0)",
                        witness_bytes=sbw_path.stat().st_size,
                        witness_sha256=sha256_file(sbw_path),
                    )
                    if cert_path.exists():
                        res["proof_bytes"] = cert_path.stat().st_size
                        res["cert_sha256"] = sha256_file(cert_path)
                    if not keep and sbw_path.exists():
                        sbw_path.unlink()
    except Exception as exc:
        res["error"] = f"{type(exc).__name__}: {exc}"
    res["check_wall_s"] = round(time.perf_counter() - t0, 3)
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
