#!/usr/bin/env python3
"""Standalone replay entrypoint for the Three Objectives manuscript (`three-objectives-reproduce-v1`).

Usage:
    python3 -B reproduce.py            # quick mode: checksums, claim checks, Prop. 1, unit tests, A1a check (~25 s)
    python3 -B reproduce.py --full     # adds Study 1 strict replay + isolated Study 2 C retrain (~3 min)

Zero network access; never mutates any frozen or git-tracked file.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
LITERALS = HERE.parent
OH = LITERALS / "objective-holdout-v1"
CL = LITERALS / "closure-holdout-v1"
SC = LITERALS / "scaling-v1"
FJ = LITERALS / "frozen-js-transfer-v1"
A1A = LITERALS / "a1a-fixed-budget-v1"
PY = [sys.executable, "-B"]


def _need(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


def _find_paired(rows: list[dict[str, Any]], cap: int, a: str, b: str) -> dict[str, Any]:
    for row in rows:
        if row["cap"] == cap and row["a"] == a and row["b"] == b:
            return row
    raise KeyError(f"Missing paired row cap={cap} {a} vs {b}")


def verify_core_claims() -> str:
    """Recompute and assert headline reversal, archive-byte, scaling, and fresh-repo numbers from JSON."""
    # 1. Study 1 (objective-holdout-v1): budget-dependent unseen reversal + zstd beats every static dict
    s1_train = json.loads((OH / "out" / "results-train.json").read_text(encoding="utf-8"))
    s1_fresh = json.loads((OH / "out" / "results-fresh.json").read_text(encoding="utf-8"))
    s1_proj = json.loads((OH / "out" / "results-project.json").read_text(encoding="utf-8"))

    tr_large = _find_paired(s1_train["paired"], 4096, "token", "bpe")
    fr_small = _find_paired(s1_fresh["paired"], 256, "token", "bpe")
    fr_large = _find_paired(s1_fresh["paired"], 4096, "token", "bpe")
    pr_small = _find_paired(s1_proj["paired"], 256, "token", "bpe")
    pr_large = _find_paired(s1_proj["paired"], 4096, "token", "bpe")

    _need(round(tr_large["tokens"]["a_vs_b_percent"], 1) == -22.0, f"train large: {tr_large}")
    _need(round(fr_small["tokens"]["a_vs_b_percent"], 1) == -12.3, f"fresh small: {fr_small}")
    _need(round(fr_large["tokens"]["a_vs_b_percent"], 1) == 7.7, f"fresh large: {fr_large}")
    _need(round(pr_small["tokens"]["a_vs_b_percent"], 1) == 5.1, f"project small: {pr_small}")
    _need(round(pr_large["tokens"]["a_vs_b_percent"], 1) == 19.9, f"project large: {pr_large}")

    # Fewer tokens != fewer archive bytes: zstd beats every static dictionary on fresh & Express
    fr_bytes_large = _find_paired(s1_fresh["paired"], 4096, "bytes", "bpe")
    fr_zstd_per_file = s1_fresh["zstd"]["rows"]["zstd-19 per file, trained 8 KiB dictionary"]["complete"]
    fr_zstd_stream = s1_fresh["zstd"]["rows"]["zstd-19 one stream, no dictionary"]["complete"]
    _need(fr_zstd_per_file == 90271 and fr_zstd_stream == 60841, "unexpected fresh zstd bytes")
    _need(fr_zstd_per_file < fr_bytes_large["complete_bytes"]["a"] < fr_bytes_large["complete_bytes"]["b"],
          "expected zstd < bytes-K4096 < bpe-K4096 on fresh 255 KB")
    _need(fr_bytes_large["tokens"]["a_vs_b_percent"] > 18.0 and fr_bytes_large["complete_bytes"]["a_vs_b_percent"] < -12.0,
          "expected bytes-K4096 to use more tokens yet smaller archive than BPE on 255 KB due to smaller header")

    # 2. Study 2 (closure-holdout-v1): reversal reproduces + all 7 preregistered rules hold + exact survives
    cl = json.loads((CL / "out" / "results.json").read_text(encoding="utf-8"))
    _need(len(cl["rules"]) == 7 and all(cl["rules"].values()), f"Study 2 rules failed: {cl['rules']}")
    f2_256 = cl["sets"]["fresh2"]["caps"]["256"]["token_vs_bpe"]["percent"]
    f2_4096 = cl["sets"]["fresh2"]["caps"]["4096"]["token_vs_bpe"]["percent"]
    _need(round(f2_256, 1) == -12.1 and round(f2_4096, 1) == 7.9, (f2_256, f2_4096))

    ex = json.loads((CL / "out" / "posthoc-exact-sets.json").read_text(encoding="utf-8"))
    for split, exp_open, exp_closed in (("fresh", 7.2, -1.4), ("fresh2", 7.5, -1.3)):
        bpe_n = ex["tokens"][split]["bpe"][-1]
        open_n = ex["tokens"][split]["open-exact"][-1]
        closed_n = ex["tokens"][split]["closed-exact"][-1]
        _need(round((open_n / bpe_n - 1.0) * 100.0, 1) == exp_open, f"exact open {split}")
        _need(round((closed_n / bpe_n - 1.0) * 100.0, 1) == exp_closed, f"exact closed {split}")

    anp = json.loads((CL / "out" / "audit-norm-pairs-summary.json").read_text(encoding="utf-8"))
    _need(anp["steps_audited"] == 3925 and anp["challenger_beats_pairs"] == 0 and anp["chain_entry_equals_best_pair"],
          f"unexpected audit-norm-pairs: {anp}")

    # 3. Scaling study (scaling-v1): preregistered onset predictor missed 20% tolerance on sealed test
    sc = json.loads((SC / "out" / "test-results.json").read_text(encoding="utf-8"))
    _need(sc["passed"] is False, "expected scaling preregistered predictor to fail")
    _need([sc["sizes"][n]["onset"]["error_pct"] for n in ("800", "1600", "2269")] == [-18.3, -39.3, -47.8],
          f"unexpected scaling errors: {sc['sizes']}")

    # 4. Fresh repository panels (frozen-js-transfer-v1 + a1a-fixed-budget-v1):
    #    At matched large DAG header budget, exact-closed beats open on tokens & bits, yet BPE makes smallest archive!
    fj = json.loads((FJ / "result_a1a.json").read_text(encoding="utf-8"))
    _need(all(fj["gates"].values()), f"frozen-js-transfer gates failed: {fj['gates']}")
    fj_open = fj["cell_records"]["open@4095"]["groups"]["@pooled"]["dag_complete_bits"]
    fj_closed = fj["cell_records"]["exact-closed@8318"]["groups"]["@pooled"]["dag_complete_bits"]
    fj_bpe = fj["cell_records"]["bpe@8318"]["groups"]["@pooled"]["dag_complete_bits"]
    _need(fj_bpe < fj_closed < fj_open, (fj_bpe, fj_closed, fj_open))

    a1a = json.loads((A1A / "sealed_summary.json").read_text(encoding="utf-8"))
    large_arms = a1a["budgets"]["dag_header_large"]["arms"]
    for corpus in ("fresh-js-24repos", "fresh-py-12repos"):
        o = large_arms["open"]["corpora"][corpus]
        c = large_arms["exact-closed"]["corpora"][corpus]
        b = large_arms["bpe"]["corpora"][corpus]
        _need(c["min_dp_tokens"] < b["min_dp_tokens"] < o["min_dp_tokens"], f"token order mismatch on {corpus}")
        _need(b["dag_complete_bits"] < c["dag_complete_bits"] < o["dag_complete_bits"],
              f"archive-bit order mismatch on {corpus}: BPE must be smallest despite more tokens than exact-closed")

    return (
        "Study 1 (-12.3%->+7.7%; zstd<dicts), Study 2 (-12.1%->+7.9%; 7/7 rules; exact +7.2%/+7.5%; "
        "3925/3925 pairs), Scaling negative (-18.3/-39.3/-47.8%), 3 fresh repo panels (BPE smallest archive)"
    )


def verify_scaling_algebra() -> str:
    """Re-derive scaling-v1/out/test-results.json algebraically from dev-scaling-*-confirm.json & predictions.json."""
    pred = json.loads((SC / "out" / "predictions.json").read_text(encoding="utf-8"))["sizes"]
    test_m = json.loads((SC / "out" / "dev-scaling-test-confirm.json").read_text(encoding="utf-8"))["sizes"]
    dev_m = json.loads((SC / "out" / "dev-scaling-dev-confirm.json").read_text(encoding="utf-8"))["sizes"]
    committed = json.loads((SC / "out" / "test-results.json").read_text(encoding="utf-8"))
    tol = 0.20
    errs: dict[str, list[float]] = {"onset": [], "B1": [], "B2": []}
    for n in ("800", "1600", "2269"):
        k_test = test_m[n]["k_star"]
        k_dev = dev_m[n]["k_star"]
        _need(committed["sizes"][n]["test_k_star"] == k_test, f"test_k_star mismatch at {n}")
        _need(committed["sizes"][n]["dev_k_star"] == k_dev, f"dev_k_star mismatch at {n}")
        for p in ("onset", "B1", "B2"):
            v = pred[n][f"{p}_prediction"]
            err_pct = round(100.0 * (v / k_test - 1.0), 1)
            _need(committed["sizes"][n][p]["error_pct"] == err_pct, f"error_pct mismatch {n} {p}")
            errs[p].append(abs(math.log(v / k_test)))
    for p in ("onset", "B1", "B2"):
        mean_e = round(sum(errs[p]) / len(errs[p]), 4)
        _need(committed["mean_abs_log_error"][p] == mean_e, f"mean_abs_log_error mismatch {p}")
    _need(committed["criteria"]["onset_within_tolerance_at_every_size"] is False, "expected onset tolerance False")
    _need(committed["passed"] is False, "expected scaling passed False")
    return "scaling-v1/out/test-results.json re-derived identically from predictions + sealed test measurements"


def verify_closure_retrain_isolated() -> str:
    """Recompile closure-holdout-v1/engine_closed.c in a temp dir and verify byte-exact dictionaries."""
    sys.path.insert(0, str(OH))
    import bits_oh as B  # noqa: E402

    cc = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
    _need(cc is not None, "C compiler required for --full Study 2 retrain")
    train_files = json.loads((OH / "frozen" / "sets" / "train.json").read_text(encoding="utf-8"))["files"]
    docs: list[bytes] = []
    for f in train_files:
        raw = (LITERALS / f["path"]).read_bytes()
        _need(hashlib.sha256(raw).hexdigest() == f["sha256"], f"train file hash mismatch: {f['path']}")
        docs.append(raw)
    singles = [bytes([b]) for b in sorted({b for raw in docs for b in raw})]
    frozen_dicts = json.loads((CL / "frozen" / "dictionaries.json").read_text(encoding="utf-8"))["dictionaries"]

    with tempfile.TemporaryDirectory(prefix="three_obj_cl_retrain_") as td:
        tdir = Path(td)
        eng_closed = tdir / "engine_closed"
        src = CL / "engine_closed.c"
        subprocess.run(
            [cc, "-O3", "-Wall", "-Wno-unused-function", "-o", str(eng_closed), str(src), "-lm"],
            cwd=CL,
            check=True,
        )
        flist = tdir / "train.list"
        flist.write_text("\n".join(str(LITERALS / f["path"]) for f in train_files) + "\n", encoding="utf-8")
        env = os.environ.copy()
        codenet_sha = hashlib.sha256((LITERALS / "codenet-replication-v1" / "manifest.json").read_bytes()).hexdigest()
        env["FSV3_RECEIPT"] = (
            f"manifest={codenet_sha} split=primary pool=both cuts=none "
            f"impl={hashlib.sha256(src.read_bytes()).hexdigest()} run=closure-holdout-v1"
        )
        env.pop("FSV3_CUTS", None)
        env.pop("FSV3_GROUPS", None)

        modes = {"bpe": "bpe", "token": "greedy-entry", "closed": "greedy-closed"}
        for arm, mode in modes.items():
            out_txt = tdir / f"{arm}.txt"
            subprocess.run(
                [str(eng_closed), mode, "s1-whole", "16", "4096", "300", str(flist), str(out_txt)],
                env=env,
                check=True,
            )
            entries_all = [
                bytes.fromhex(ln.split()[5])
                for ln in out_txt.read_text(encoding="utf-8").splitlines()
                if ln.split() and ln.split()[0] == "E"
            ]
            _need(entries_all[: len(singles)] == singles, f"{arm}: chain alphabet mismatch")
            order = entries_all[len(singles) :]
            for cap in (256, 4096):
                budget = cap - len(singles) - 1
                entries = singles + order[:budget]
                _need(
                    [e.hex() for e in entries] == frozen_dicts[f"{arm}-K{cap}"],
                    f"{arm}-K{cap} retrain diverged from closure-holdout-v1/frozen/dictionaries.json",
                )
                if arm in ("bpe", "token"):
                    header = (OH / "frozen" / f"{arm}-K{cap}.boh").read_bytes()
                    oh_entries, _, _ = B.parse_header(header)
                    _need(list(oh_entries) == entries, f"{arm}-K{cap} mismatch vs Study 1 .boh header")
    return "engine_closed.c retrained all 3 arms in temp dir: 6/6 dictionaries & Study 1 headers 100% byte-exact"


def _run_cmd(cmd: list[str], cwd: Path) -> str:
    res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if res.returncode != 0:
        tail = (res.stdout + "\n" + res.stderr)[-1800:]
        raise RuntimeError(f"exit {res.returncode}: {tail}")
    lines = [ln.strip() for ln in (res.stdout + "\n" + res.stderr).splitlines() if ln.strip()]
    return lines[-1] if lines else "ok"


def main() -> int:
    full = "--full" in sys.argv
    a1a_command = PY + ["replay.py", "check"] + (["--strict"] if full else [])
    steps: list[tuple[str, bool, Any]] = [
        ("checksums objective-holdout-v1/SHA256SUMS-FROZEN", False, lambda: _run_cmd(["shasum", "-a", "256", "-c", "SHA256SUMS-FROZEN"], OH)),
        ("checksums scaling-v1/SHA256SUMS-FROZEN", False, lambda: _run_cmd(["shasum", "-a", "256", "-c", "SHA256SUMS-FROZEN"], SC)),
        ("checksums three-objectives-reproduce-v1/SHA256SUMS", False, lambda: _run_cmd(["shasum", "-a", "256", "-c", "SHA256SUMS"], HERE)),
        ("recompute core reversal, archive-byte, scaling & fresh-repo claims", False, verify_core_claims),
        ("re-derive scaling-v1/out/test-results.json algebra", False, verify_scaling_algebra),
        ("Proposition 1 expansion-defect check (3,000 corpora + counterexample)", False, lambda: _run_cmd(PY + ["check_normalized_pairs.py"], CL)),
        ("Study 1 unit tests (test_bits_oh.py)", False, lambda: _run_cmd(PY + ["test_bits_oh.py"], OH)),
        ("Study 1 replay negative controls (test_replay.py)", False, lambda: _run_cmd(PY + ["test_replay.py"], OH)),
        ("A1a matched-header & native-encoder check (a1a-fixed-budget-v1/replay.py check)", False, lambda: _run_cmd(a1a_command, A1A)),
        ("Study 1 strict full replay (objective-holdout-v1/replay.py all --strict)", True, lambda: _run_cmd(PY + ["replay.py", "all", "--strict"], OH)),
        ("Study 2 isolated C-engine retrain & byte-exact dictionary diff", True, verify_closure_retrain_isolated),
    ]

    passed = failed = skipped = 0
    for label, slow, fn in steps:
        if slow and not full:
            skipped += 1
            print(f"SKIP    0.0s  {label} (pass --full)")
            continue
        t0 = time.perf_counter()
        try:
            detail = fn()
            dt = time.perf_counter() - t0
            passed += 1
            print(f"PASS  {dt:5.1f}s  {label}\n              -> {detail}", flush=True)
        except Exception as exc:
            dt = time.perf_counter() - t0
            failed += 1
            print(f"FAIL  {dt:5.1f}s  {label}\n              -> {exc}", flush=True)

    print(f"\nSummary: {passed} passed, {failed} failed, {skipped} skipped")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
