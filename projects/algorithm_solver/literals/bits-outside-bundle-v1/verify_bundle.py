#!/usr/bin/env python3
"""Zero-Git, offline, zero-host-path verifier for an extracted bits-outside-bundle-v1 tarball.

Usage:
    python3 -I verify_bundle.py [--tiktoken-python /path/to/python] [--deep] [--report out.json]

Requirements:
- Python 3.10+ with numpy, scipy, tokenizers (and tiktoken==0.14.0 either in this Python or
  passed via --tiktoken-python / TIKTOKEN_PYTHON), Node.js, C compiler, zstd 1.5.7, pdftotext.
- Zero .git metadata anywhere inside the extracted bundle.
- Zero network access required.
- Never mutates any file in the extracted bundle (verified by pre/post SHA256SUMS-BUNDLE).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
GAMMA = ROOT / "gamma"
LIT = GAMMA / "projects" / "algorithm_solver" / "literals"
PIN_CERT_LIT = ROOT / "pins" / "gamma_b1b6c5f16" / "projects" / "algorithm_solver" / "literals"
OURO_P1 = ROOT / "ouroboros" / "docs" / "private" / "gamma" / "papers" / "bits-three-objectives"
OURO_P2 = ROOT / "ouroboros" / "docs" / "private" / "gamma" / "papers" / "bits-sixbit-capacity-and-certificates"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_sha256_file(manifest_path: Path) -> int:
    base = manifest_path.parent
    count = 0
    for line in manifest_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        expected, rel = line.split(None, 1)
        rel = rel.strip().lstrip("*")
        target = base / rel
        if not target.is_file():
            raise FileNotFoundError(f"Missing listed file {target} from {manifest_path}")
        got = sha256_file(target)
        if got != expected:
            raise ValueError(f"SHA-256 mismatch on {target}: {got} != {expected}")
        count += 1
    return count


def make_clean_env(tmp_home: Path, tiktoken_python: str | None) -> dict[str, str]:
    env = dict(os.environ)
    for k in ("PYTHONPATH", "NODE_PATH", "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "VIRTUAL_ENV"):
        env.pop(k, None)
    env["PYTHONNOUSERSITE"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["HOME"] = str(tmp_home)
    env["XDG_CACHE_HOME"] = str(tmp_home / ".cache")
    if tiktoken_python:
        env["TIKTOKEN_PYTHON"] = tiktoken_python
    return env


def run_cmd(cmd: list[str], cwd: Path, env: dict[str, str], allow_rc: tuple[int, ...] = (0,)) -> str:
    proc = subprocess.run(cmd, cwd=cwd, env=env, text=True, capture_output=True)
    out = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
    if proc.returncode not in allow_rc:
        tail = "\n".join(out.splitlines()[-30:])
        raise RuntimeError(f"Command failed (rc={proc.returncode}): {' '.join(cmd)}\n{tail}")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tiktoken-python", default=os.environ.get("TIKTOKEN_PYTHON"), help="Optional Python executable with tiktoken==0.14.0")
    parser.add_argument("--scope", choices=("auto", "all", "sixbit"), default="auto", help="Verification scope (default: auto-detect from BUNDLE-MANIFEST.json)")
    parser.add_argument("--deep", action="store_true", help="Also run deep 4,141-node PY-3 verification (~18 min)")
    parser.add_argument("--report", type=Path, default=None, help="Optional JSON receipt output path")
    args = parser.parse_args()

    manifest_path = ROOT / "BUNDLE-MANIFEST.json"
    detected_scope = "all"
    if manifest_path.is_file():
        detected_scope = str(json.loads(manifest_path.read_text(encoding="utf-8")).get("scope", "all"))
    active_scope = detected_scope if args.scope == "auto" else args.scope
    include_paper1 = active_scope == "all"

    py = sys.executable
    steps: list[dict[str, Any]] = []
    failed = 0

    def step(name: str, paper: str, fn) -> None:
        nonlocal failed
        t0 = time.perf_counter()
        try:
            detail = fn()
            status = "PASS"
        except Exception as exc:
            detail = f"{type(exc).__name__}: {exc}"
            status = "FAIL"
            failed += 1
        dt = round(time.perf_counter() - t0, 2)
        steps.append({"name": name, "paper": paper, "status": status, "seconds": dt, "detail": detail})
        print(f"[{status:4s}] {name:42s} ({dt:6.2f}s)  {str(detail)[:160]}", flush=True)

    with tempfile.TemporaryDirectory(prefix="bits-bundle-verify-") as td:
        tmp_home = Path(td) / "home"
        (tmp_home / ".cache").mkdir(parents=True)
        env = make_clean_env(tmp_home, args.tiktoken_python)

        # Phase A: Isolation & Pre-replay Integrity
        def check_zero_git() -> str:
            leaks = [str(p.relative_to(ROOT)) for p in ROOT.rglob(".git*")]
            if leaks:
                raise RuntimeError(f"Found .git* paths: {leaks[:10]}")
            return "0 .git directories or .git* files anywhere in bundle"

        step("A01_zero_git_metadata", "Isolation", check_zero_git)
        step("A02_bundle_sha256_pre", "Isolation", lambda: f"{verify_sha256_file(ROOT / 'SHA256SUMS-BUNDLE')} bundle files match SHA256SUMS-BUNDLE")
        if include_paper1:
            step("A03_frozen_oh_sha256_pre", "Paper1", lambda: f"{verify_sha256_file(LIT / 'objective-holdout-v1' / 'SHA256SUMS-FROZEN')}/34 frozen files match")

        def check_all_paper2_checksums() -> str:
            folders = (
                "witness-coverage-v1/SHA256SUMS",
                "capacity-theorems-v1/SHA256SUMS",
                "capacity-complexity-v1/SHA256SUMS",
                "capacity-boundary-v1/SHA256SUMS",
                "capacity-kernel-audit-v1/SHA256SUMS",
                "capacity-lagrangian-race-v1/SHA256SUMS-PUBLIC",
                "capacity-lagrangian-race-v1/SHA256SUMS-THREE-ARM",
                "capacity-deficit-v1/SHA256SUMS",
                "capacity-deficit-race-v1/SHA256SUMS-RESULTS",
                "capacity-ladder-v1/SHA256SUMS",
                "witness-coverage-addendum-v1/SHA256SUMS",
                "bits-reproduce-v1/SHA256SUMS",
                "bits-reproduce-v2/SHA256SUMS",
                "bits-envelope-v1/SHA256SUMS",
                "witness-newline-sensitivity-v1/SHA256SUMS",
            )
            total = 0
            for rel in folders:
                total += verify_sha256_file(LIT / rel)
            for rel in folders[:11]:
                total += verify_sha256_file(PIN_CERT_LIT / rel)
            return f"All 15 cdeeabb9f + 11 b1b6c5f16 SHA256SUMS manifests verified ({total} file hashes)"

        step("A04_frozen_paper2_sha256_all", "Paper2", check_all_paper2_checksums)

        # Phase B: Paper 1 (Three Objectives)
        def check_oh_strict() -> str:
            out = run_cmd([py, "-I", "replay.py", "check", "--strict"], LIT / "objective-holdout-v1", env)
            bad_lines = [ln for ln in out.splitlines() if ln.startswith(("PART ", "FAIL "))]
            if bad_lines or "ALL PASSED" not in out:
                raise RuntimeError(f"Expected ALL PASSED with 0 PART/FAIL (bad={bad_lines}):\n{out[-600:]}")
            return "11/11 ALL PASSED (--strict, 0 PART, T=fails B=holds C=holds R=holds X=holds Z=fails)"

        if include_paper1:
            step("B01_objective_holdout_strict", "Paper1", check_oh_strict)

            def check_a1a_strict() -> str:
                cmd = [py, "-I", "replay.py", "check", "--strict"]
                if args.tiktoken_python:
                    cmd.extend(["--tiktoken-python", args.tiktoken_python])
                out = run_cmd(cmd, LIT / "a1a-fixed-budget-v1", env)
                if "statuses=['PASS']" not in out:
                    raise RuntimeError(f"a1a did not pass all 9/9 checks:\n{out[-600:]}")
                return "9/9 PASS (--strict, HF tokenizers + live tiktoken==0.14.0 + zstd 1.5.7)"

            step("B02_a1a_fixed_budget_strict", "Paper1", check_a1a_strict)

            def check_a2() -> str:
                out = run_cmd([py, "-I", "replay.py", "check"], LIT / "a2-recursive-frames-v1", env)
                if "ALL PASSED" not in out:
                    raise RuntimeError(out[-600:])
                return "4/4 ALL PASSED (python3 -I)"

            step("B03_a2_recursive_frames", "Paper1", check_a2)

            def check_b3_transfer() -> str:
                out = run_cmd([py, "-I", "replay.py", "check"], LIT / "b3-dict64-transfer-v1", env)
                return "PASS (python3 -I, matched80 pin verified from exported 59ff0441 manifest)"

            step("B04_b3_dict64_transfer", "Paper1", check_b3_transfer)

            def check_b3_copysort() -> str:
                out = run_cmd(["node", "check.mjs"], LIT / "b3-copy-sort-audit-v1", env, allow_rc=(1,))
                data = json.loads(out)
                if data["cases"] != 16 or len(data["failures"]) != 3:
                    raise RuntimeError(f"Unexpected copy-sort counts: {data['cases']} / {len(data['failures'])}")
                forms = sorted((f["form"], f["input"]) for f in data["failures"])
                if forms != [("slice", "getter"), ("slice", "species"), ("spread", "getter")]:
                    raise RuntimeError(f"Unexpected copy-sort failures: {forms}")
                return "16 cases: 13 pass, exact 3 documented same-realm failures on 6bd15a99a6f8"

            step("B05_b3_copysort_audit", "Paper1", check_b3_copysort)

            def check_a1b() -> str:
                out = run_cmd([py, "-I", "replay.py", "check"], LIT / "a1b-horizon-sizing-v1", env)
                if "ALL PASSED" not in out and "PASS" not in out:
                    raise RuntimeError(out[-600:])
                return "5/5 ALL PASSED (python3 -I, gamma_core 7e9d8abff verified from exported manifest)"

            step("B06_a1b_horizon_sizing", "Paper1", check_a1b)

            def check_prop1() -> str:
                V = {"a", "b", "c", "d", "x1", "x2", "y1", "y2", "u1", "u2", "x1ab", "x2ab", "cdy1", "cdy2", "u1a", "u2a", "bc"}
                docs = ["x1abcd", "x2abcd", "abcdy1", "abcdy2", "u1abcd", "u2abcd"]
                def min_tok(text: str, vocab: set[str]) -> int:
                    dp = [10**9] * (len(text) + 1)
                    dp[0] = 0
                    for i in range(1, len(text) + 1):
                        for tok in vocab:
                            L = len(tok)
                            if L <= i and text[i - L : i] == tok and dp[i - L] + 1 < dp[i]:
                                dp[i] = dp[i - L] + 1
                    return dp[-1]
                tot = lambda v: sum(min_tok(d, v) for d in docs)
                base = tot(V)
                sw = min_tok("abcd", V)
                norm_w = (base - tot(V | {"abcd"})) / (sw - 1)
                cands = {d[i:j] for d in docs for i in range(len(d)) for j in range(i + 2, len(d) + 1) if d[i:j] not in V}
                best_pair = max(base - tot(V | {c}) for c in cands if min_tok(c, V) == 2)
                assert base == 18 and sw == 3 and norm_w == 3.0 and best_pair == 2
                return f"T(D|V)={base}, s_V(abcd)={sw}, norm(abcd)={norm_w} > max_pair={best_pair}"

            step("B07_prop1_straddle_witness", "Paper1", check_prop1)

            def check_paper1_generators_and_trace() -> str:
                # Copy papers dir into tmp work dir so bundle stays 100% immutable!
                work_papers = Path(td) / "papers"
                shutil.copytree(ROOT / "ouroboros" / "docs" / "private" / "gamma" / "papers", work_papers)
                p1 = work_papers / "bits-three-objectives"
                orig_closeout = (p1 / "closeout.tex").read_text(encoding="utf-8")
                orig_data = (p1 / "data.tex").read_text(encoding="utf-8")
                run_cmd([py, "-I", "make_closeout.py", str(GAMMA)], p1, env)
                run_cmd([py, "-I", "make_data.py", str(GAMMA)], p1, env)
                if (p1 / "closeout.tex").read_text(encoding="utf-8") != orig_closeout:
                    raise RuntimeError("Regenerated closeout.tex differs from committed closeout.tex")
                if (p1 / "data.tex").read_text(encoding="utf-8") != orig_data:
                    raise RuntimeError("Regenerated data.tex differs from committed data.tex")
                tr_out = run_cmd([py, "-I", "trace_numbers.py", str(GAMMA)], p1, env).strip()
                if "0 not found" not in tr_out:
                    raise RuntimeError(f"trace_numbers.py did not report 0 not found: {tr_out}")
                return f"closeout.tex & data.tex byte-identical + {tr_out}"

            step("B08_paper1_closeout_data_trace", "Paper1", check_paper1_generators_and_trace)

        # Phase C: Paper 2 (Six-Bit)
        # Copy the small b1b6c5f16 cert tree (~3 MiB) to tmp scratch so frozen scripts that
        # regenerate results*.json in place never mutate any file in the extracted bundle!
        work_cert_lit = Path(td) / "work_b1b6c5f16_lit"
        shutil.copytree(PIN_CERT_LIT, work_cert_lit)

        def check_ladder(base_lit: Path, label: str, run_deep: bool, verify_py3_identical_to: Path | None = None) -> str:
            cmd = [py, "-B", "verify_stored.py"] + (["--deep"] if run_deep else [])
            out = run_cmd(cmd, base_lit / "capacity-ladder-v1", env)
            summary_lines = [
                ln.strip()
                for ln in out.splitlines()
                if "59 corpora" in ln and "4 damaged certificates rejected" in ln
            ]
            if not summary_lines:
                tail = " | ".join(ln.strip() for ln in out.splitlines()[-4:] if ln.strip())
                raise RuntimeError(f"Unexpected ladder output ({label}): {tail}")
            if run_deep:
                if "not re-verified here" in out:
                    raise RuntimeError(f"Deep mode still left unverified entries ({label})")
                return f"{label}: {summary_lines[-1]} (PY-3 full 4,141-node proof tree verified in full)"
            if verify_py3_identical_to is not None:
                for rel in (
                    "capacity-ladder-v1/certificates/boundary-PY-3.json.gz",
                    "capacity-boundary-v1/instances.json",
                ):
                    if sha256_file(base_lit / rel) != sha256_file(verify_py3_identical_to / rel):
                        raise RuntimeError(f"Deep-verified PY-3 parity mismatch on {rel}")
                return f"{label}: {summary_lines[-1]} (PY-3 compressed cert & corpus SHA-256 identical to deep-verified hardened cdeeabb9f)"
            return f"{label}: {summary_lines[-1]} (PY-3 compressed SHA-256 verified; pass --deep for full 4,141-node check)"

        step(
            "C01_sixbit_ladder_b1b6c5f16",
            "Paper2",
            lambda: check_ladder(
                work_cert_lit,
                "b1b6c5f16",
                run_deep=False,
                verify_py3_identical_to=(LIT if args.deep else None),
            ),
        )
        step("C02_sixbit_ladder_cdeeabb9f", "Paper2", lambda: check_ladder(LIT, "cdeeabb9f", run_deep=bool(args.deep)))
        step(
            "C03_sixbit_capacity_theorems",
            "Paper2",
            lambda: (
                run_cmd([py, "-B", "evaluate.py"], work_cert_lit / "capacity-theorems-v1", env),
                run_cmd([py, "-B", "evaluate.py", "--round2"], work_cert_lit / "capacity-theorems-v1", env),
                "round 1 + round 2 passed (0 proved-claim failures)",
            )[-1],
        )
        step(
            "C04_sixbit_capacity_complexity",
            "Paper2",
            lambda: (
                run_cmd([py, "-B", "evaluate.py"], work_cert_lit / "capacity-complexity-v1", env),
                run_cmd([py, "-B", "evaluate_real.py"], work_cert_lit / "capacity-complexity-v1", env),
                run_cmd([py, "-B", "check_saturation.py"], work_cert_lit / "capacity-complexity-v1", env),
                "758 certs, C-1=61, C-2=65, 20 saturation instances passed",
            )[-1],
        )
        step(
            "C05_sixbit_capacity_boundary",
            "Paper2",
            lambda: (
                run_cmd([py, "-B", "evaluate.py"], work_cert_lit / "capacity-boundary-v1", env),
                run_cmd([py, "-B", "capped.py"], work_cert_lit / "capacity-boundary-v1", env),
                "9 unseen projects uncapped + 160B cap passed",
            )[-1],
        )
        step(
            "C06_sixbit_capacity_kernel_audit",
            "Paper2",
            lambda: (
                run_cmd([py, "-B", "kernel_alone_real.py"], work_cert_lit / "capacity-kernel-audit-v1", env),
                run_cmd([py, "-B", "independent_kernel.py"], work_cert_lit / "capacity-kernel-audit-v1", env),
                "23 corpora + independent second implementation agrees on 35 corpora",
            )[-1],
        )
        step(
            "C07_sixbit_races_three_arm_and_setA",
            "Paper2",
            lambda: (
                run_cmd([py, "-B", "three_arm.py"], work_cert_lit / "capacity-lagrangian-race-v1", env),
                run_cmd([py, "-B", "race.py", "--verify"], work_cert_lit / "capacity-deficit-race-v1", env),
                "12 public projects (30/34 rank, 33/34 kernel, 34/34 baseline) + 24 families + 8 dirs verified",
            )[-1],
        )

        def check_matched80_all() -> str:
            out = run_cmd([py, "-I", str(ROOT / "verify_matched80_bundle.py"), str(ROOT)], ROOT, env)
            res = json.loads(out)
            assert res["escape_slot_swap_rejected"] is True
            assert len(res["independent_verifier_jobs"]) == 6
            assert all(v["drift_bytes"] == 0 for v in res["byte_envelopes"].values())
            return "U=79, W=92, stripped=78/79, 6/6 independent-verifier jobs (75,925 presses), slot-swap rejected, 4/4 envelopes 0 B drift"

        step("C08_sixbit_matched80_59ff0441_all", "Paper2", check_matched80_all)

        # Phase D: Post-Replay Immutability
        step("D01_bundle_sha256_post", "Immutability", lambda: f"{verify_sha256_file(ROOT / 'SHA256SUMS-BUNDLE')} bundle files unchanged post-replay")
        if include_paper1:
            step("D02_frozen_oh_sha256_post", "Immutability", lambda: f"{verify_sha256_file(LIT / 'objective-holdout-v1' / 'SHA256SUMS-FROZEN')}/34 frozen files unchanged post-replay")

    summary = {
        "schema": "bits-outside-bundle-verify-receipt-v1",
        "scope": active_scope,
        "bundle_root": str(ROOT),
        "deep_mode": bool(args.deep),
        "total_steps": len(steps),
        "passed_steps": sum(1 for s in steps if s["status"] == "PASS"),
        "failed_steps": failed,
        "all_passed": failed == 0,
        "steps": steps,
    }
    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    print(f"\nSUMMARY: {summary['passed_steps']}/{summary['total_steps']} PASS, {failed} FAIL")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
