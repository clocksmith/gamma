"""Run SR04 selective-access evaluation:
  - Primary candidate: sr04-core-dense (NOT presumed winner)
  - Pure layout isolation: Codec 6 (composed DAG) vs Codec 8 (flat literal pool)
    built from the EXACT same SharedPlan with bit-identical chunk payloads
  - Per-file local-only control: Codec 9 (zero shared bank)
  - Strong zstd -19 baselines across comparable archive sizes (plain 256..8192 + trained)
  - Symmetric gap-charged transport accounting (gap = 0, 64, 256 B; req overhead = 0, 64, 256 B)
  - Compiled C11 decoder vs native C libzstd on real git commit review sessions
    (short k=1 visits and cold starts intact; reporting p50, p95, p99 latency)
  - Rung 4 pre-session format selection scored on ACTUAL transferred bytes and e2e latency
    vs Always-Dense, Always-Tuned-Zstd (dev & oracle), Simple Dev Lookup, and Session Oracle.

Usage:
  python3 run_v4.py dev      # build/eval dev traces (pytest + sphinx), freeze lookup model
  python3 run_v4.py holdout  # run ONLY after SHA256SUMS-FREEZE is verified and committed
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from statistics import mean

from audit import (
    verify_archive_full,
    verify_c_decoder_parity,
    verify_layout_isolation,
    verify_session_ledger,
)
from predict import (
    PROFILE_DC,
    PROFILE_LOCAL,
    PROFILE_WAN,
    ArchiveProfileV4,
    DevLookupSelector,
    TransportProfile,
    ZeroParamSelector,
    evaluate_selector_costs,
)
from reader import Reader
from trace import extract_git_review_trace, write_sessions_tsv
from writer import encode, encode_isolated_pair

ROOT = Path(__file__).resolve().parent
CACHE_DIR = ROOT / ".cache"
RECEIPTS_DIR = ROOT / "receipts"

# Pre-registered dev repositories (already used in SR01..SR03 dev)
DEV_REPOS = [
    {
        "name": "py_pytest",
        "lang": "python",
        "url": "https://github.com/pytest-dev/pytest.git",
        "refs": ["8.4.0", "8.3.5"],
        "extensions": (".py",),
        "path_prefixes": ("src/_pytest/",),
        "exclude_substrings": (),
    },
    {
        "name": "py_sphinx",
        "lang": "python",
        "url": "https://github.com/sphinx-doc/sphinx.git",
        "refs": ["v8.0.2", "v7.4.7"],
        "extensions": (".py",),
        "path_prefixes": ("sphinx/",),
        "exclude_substrings": (),
    },
]

# Pre-registered UNTOUCHED holdout repositories (NEVER cloned or inspected before freeze!)
HOLDOUT_REPOS = [
    {
        "name": "ts_hono",
        "lang": "typescript",
        "url": "https://github.com/honojs/hono.git",
        "refs": ["v4.6.0", "v4.5.0", "v4.4.0"],
        "extensions": (".ts",),
        "path_prefixes": ("src/",),
        "exclude_substrings": (".test.", ".spec."),
    },
    {
        "name": "rs_ripgrep",
        "lang": "rust",
        "url": "https://github.com/BurntSushi/ripgrep.git",
        "refs": ["14.1.1", "14.1.0", "14.0.3"],
        "extensions": (".rs",),
        "path_prefixes": ("crates/",),
        "exclude_substrings": (),
        "fallback": {
            "name": "rs_bat",
            "lang": "rust",
            "url": "https://github.com/sharkdp/bat.git",
            "refs": ["v0.24.0", "v0.23.0"],
            "extensions": (".rs",),
            "path_prefixes": ("src/",),
            "exclude_substrings": (),
        },
    },
    {
        "name": "go_fzf",
        "lang": "go",
        "url": "https://github.com/junegunn/fzf.git",
        "refs": ["v0.56.0", "v0.55.0", "v0.54.0"],
        "extensions": (".go",),
        "path_prefixes": ("src/",),
        "exclude_substrings": ("_test.go",),
        "fallback": {
            "name": "go_cobra",
            "lang": "go",
            "url": "https://github.com/spf13/cobra.git",
            "refs": ["v1.8.1", "v1.8.0"],
            "extensions": (".go",),
            "path_prefixes": (),
            "exclude_substrings": ("_test.go",),
        },
    },
    {
        "name": "c_curl",
        "lang": "c",
        "url": "https://github.com/curl/curl.git",
        "refs": ["curl-8_11_0", "curl-8_10_1"],
        "extensions": (".c",),
        "path_prefixes": ("lib/",),
        "exclude_substrings": (),
    },
]

# All evaluated arms: (arm_name, archive_key, dense)
EVAL_ARMS = [
    ("direct", "direct", True),
    ("zstd-256", "zstd-256", True),
    ("zstd-512", "zstd-512", True),
    ("zstd-1024", "zstd-1024", True),
    ("zstd-2048", "zstd-2048", True),
    ("zstd-4096", "zstd-4096", True),
    ("zstd-8192", "zstd-8192", True),
    ("trained-256", "trained-256", True),
    ("trained-512-d256", "trained-512-d256", True),
    ("trained-512", "trained-512", True),
    ("trained-256-d1024", "trained-256-d1024", True),
    ("trained-1024", "trained-1024", True),
    ("sr04-local-only-dense", "sr04-local-only", True),
    ("sr04-core-dense", "sr04-core", True),
    ("sr04-flat-iso-dense", "sr04-flat-iso", True),
    ("sr04-core-local-dense", "sr04-core-local", True),
    ("sr04-flat-iso-local-dense", "sr04-flat-iso-local", True),
    # Secondary demand-paged diagnostics (to compare gap-charged ranges vs dense)
    ("sr04-core-ranges", "sr04-core", False),
    ("sr04-flat-iso-ranges", "sr04-flat-iso", False),
]

ZSTD_ARMS = [
    "zstd-256",
    "zstd-512",
    "zstd-1024",
    "zstd-2048",
    "zstd-4096",
    "zstd-8192",
    "trained-256",
    "trained-512-d256",
    "trained-512",
    "trained-256-d1024",
    "trained-1024",
]

COMPRESSED_SELECTOR_MENU = [
    "zstd-256",
    "zstd-512",
    "zstd-1024",
    "zstd-2048",
    "trained-256",
    "trained-512-d256",
    "trained-512",
    "trained-1024",
    "sr04-local-only-dense",
    "sr04-core-dense",
    "sr04-core-local-dense",
]

FULL_SELECTOR_MENU = ["direct"] + COMPRESSED_SELECTOR_MENU

BENCH_REPEATS = 7
MIN_INTACT_SESSIONS = 25


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def percentile(xs: list[float], p: float) -> float:
    if not xs:
        return 0.0
    s = sorted(xs)
    idx = p * (len(s) - 1)
    lo = int(idx)
    hi = min(lo + 1, len(s) - 1)
    frac = idx - lo
    return s[lo] * (1.0 - frac) + s[hi] * frac


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def compile_c_decoder(build_dir: Path) -> Path:
    """Compile sr04_decode.c with -O3 -std=c11 against native libzstd."""
    build_dir.mkdir(parents=True, exist_ok=True)
    src = ROOT / "sr04_decode.c"
    src_hash = sha256_hex(src.read_bytes())[:12]
    out_bin = build_dir / f"sr04_bench_{src_hash}"
    if out_bin.exists():
        return out_bin

    cc = shutil.which("clang") or shutil.which("cc") or shutil.which("gcc")
    if not cc:
        raise RuntimeError("no C compiler found")
    cmd = [cc, "-O3", "-std=c11", "-Wall", "-Wextra", "-Werror"]

    # Detect Homebrew libzstd on macOS or pkg-config on Linux
    if Path("/opt/homebrew/include/zstd.h").exists():
        cmd += [
            "-I/opt/homebrew/include",
            "-L/opt/homebrew/lib",
            "-Wl,-rpath,/opt/homebrew/lib",
        ]
    elif Path("/usr/local/include/zstd.h").exists():
        cmd += ["-I/usr/local/include", "-L/usr/local/lib"]
    elif shutil.which("pkg-config"):
        pc = subprocess.run(
            ["pkg-config", "--cflags", "--libs", "libzstd"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        if pc.returncode == 0:
            cmd += pc.stdout.split()

    cmd += [str(src), "-lzstd", "-o", str(out_bin)]
    subprocess.run(cmd, check=True)
    return out_bin


def ensure_git_repo(spec: dict, cache_dir: Path) -> tuple[Path, str]:
    """Shallow-clone a pinned tag/ref into cache_dir (bare/no-checkout for speed)."""
    repos_dir = cache_dir / "repos"
    repos_dir.mkdir(parents=True, exist_ok=True)
    last_err: Exception | None = None
    for ref in spec["refs"]:
        safe_ref = ref.replace("/", "_")
        dst = repos_dir / f"{spec['name']}_{safe_ref}.git"
        if dst.exists() and (dst / "HEAD").exists():
            return dst, ref
        tmp = repos_dir / f".tmp_{spec['name']}_{safe_ref}_{os.getpid()}"
        if tmp.exists():
            shutil.rmtree(tmp)
        try:
            subprocess.run(
                [
                    "git",
                    "clone",
                    "--bare",
                    "--single-branch",
                    "--depth=360",
                    "--branch",
                    ref,
                    spec["url"],
                    str(tmp),
                ],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            tmp.rename(dst)
            return dst, ref
        except subprocess.CalledProcessError as exc:
            last_err = exc
            if tmp.exists():
                shutil.rmtree(tmp)
    raise RuntimeError(f"failed to clone {spec['name']} refs={spec['refs']}: {last_err}")


def build_all_archives(files: dict[str, bytes]) -> dict[str, bytes]:
    """Build every SR04 archive variant for one repository snapshot.
    Guaranteed pure layout isolation: sr04-core & sr04-flat-iso share ONE SharedPlan,
    and sr04-core-local & sr04-flat-iso-local share ONE SharedPlan."""
    archives: dict[str, bytes] = {}
    archives["direct"] = encode(files, 0, "direct")
    for M in (256, 512, 1024, 2048, 4096, 8192):
        archives[f"zstd-{M}"] = encode(files, M, "zstd")
    archives["trained-256"] = encode(files, 256, "trained-256")
    archives["trained-512-d256"] = encode(files, 512, "trained-256")
    archives["trained-512"] = encode(files, 512, "trained-512")
    archives["trained-256-d1024"] = encode(files, 256, "trained-1024")
    archives["trained-1024"] = encode(files, 1024, "trained-1024")
    archives["sr04-local-only"] = encode(files, 256, "sr04-local-only")

    c6_core, c8_flat = encode_isolated_pair(files, block_size=256, core_cap=160, local_cap=0)
    archives["sr04-core"] = c6_core
    archives["sr04-flat-iso"] = c8_flat

    c6_cl, c8_fl = encode_isolated_pair(
        files, block_size=256, core_cap=144, local_cap=16, local_min_freq=8
    )
    archives["sr04-core-local"] = c6_cl
    archives["sr04-flat-iso-local"] = c8_fl
    return archives


def run_c_calibrate(c_bin: Path, archive_path: Path, dense: bool, repeats: int = 9) -> dict:
    proc = subprocess.run(
        [str(c_bin), "calibrate", str(archive_path), "1" if dense else "0", str(repeats)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    for line in proc.stdout.splitlines():
        if line.strip():
            return json.loads(line)
    raise RuntimeError("empty calibrate output")


def run_c_bench(
    c_bin: Path,
    archive_path: Path,
    dense: bool,
    sessions_tsv: Path,
    repeats: int,
    *,
    warm: bool = False,
) -> tuple[dict[str, float], dict]:
    cmd = [str(c_bin), "bench", str(archive_path), "1" if dense else "0", str(sessions_tsv), str(repeats)]
    if warm:
        cmd.append("--warm")
    proc = subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    per_sess: dict[str, float] = {}
    summary: dict = {}
    for line in proc.stdout.splitlines():
        if not line.strip():
            continue
        obj = json.loads(line)
        if obj["type"] == "session":
            per_sess[obj["session_id"]] = float(obj["us"])
        elif obj["type"] == "summary":
            summary = obj
    return per_sess, summary


def evaluate_repo(
    spec: dict,
    c_bin: Path,
    cache_dir: Path,
    *,
    repeats: int = BENCH_REPEATS,
) -> dict:
    repo_dir, used_ref = ensure_git_repo(spec, cache_dir)
    files, sessions, trace_meta = extract_git_review_trace(
        repo_dir,
        used_ref,
        extensions=spec["extensions"],
        path_prefixes=spec.get("path_prefixes", ()),
        exclude_substrings=spec.get("exclude_substrings", ()),
        max_commits=350,
        min_file_bytes=512,
        max_file_bytes=16384,
        max_archive_files=48,
        max_sessions=150,
        context_lines=3,
    )
    if len(sessions) < MIN_INTACT_SESSIONS and "fallback" in spec:
        return evaluate_repo(spec["fallback"], c_bin, cache_dir, repeats=repeats)

    print(
        f"  [{spec['name']}] ref={used_ref} sha={trace_meta['resolved_sha'][:10]} "
        f"files={trace_meta['n_files']} raw={trace_meta['total_raw_bytes']:,}B "
        f"sessions={trace_meta['n_sessions']} (k=1:{trace_meta['n_k1_sessions']}, "
        f"k=2..4:{trace_meta['n_k2_4_sessions']}, k>=5:{trace_meta['n_k5p_sessions']})",
        flush=True,
    )

    archives = build_all_archives(files)

    # 1. Independent from-scratch audit: full-archive coverage + pure layout isolation
    iso_core = verify_layout_isolation(archives["sr04-core"], archives["sr04-flat-iso"])
    iso_core_local = verify_layout_isolation(archives["sr04-core-local"], archives["sr04-flat-iso-local"])
    full_audits = {k: verify_archive_full(blob, files) for k, blob in archives.items()}

    with tempfile.TemporaryDirectory(prefix=f"sr04_{spec['name']}_") as tmp_str:
        tmp = Path(tmp_str)
        arch_paths: dict[str, Path] = {}
        for k, blob in archives.items():
            p = tmp / f"{k}.sr04"
            p.write_bytes(blob)
            arch_paths[k] = p
        sessions_tsv = tmp / "sessions.tsv"
        write_sessions_tsv(sessions_tsv, sessions)

        # 2. Verify C11 parity + calibrate + bench + transport ledger for every arm
        profiles: dict[str, ArchiveProfileV4] = {}
        arm_session_records: dict[str, list[dict]] = {}
        arm_summaries: dict[str, dict] = {}
        c_parity_reports: dict[str, dict] = {}
        cal_reports: dict[str, dict] = {}

        for arm_name, arch_key, dense in EVAL_ARMS:
            blob = archives[arch_key]
            ap = arch_paths[arch_key]

            # Bit-exact C decoder parity on EVERY session
            c_parity_reports[arm_name] = verify_c_decoder_parity(
                c_bin, ap, dense, sessions_tsv, files, sessions
            )

            # Build-time C latency self-calibration (ZERO query leakage!)
            cal = run_c_calibrate(c_bin, ap, dense, repeats=9)
            cal_reports[arm_name] = cal
            profiles[arm_name] = ArchiveProfileV4(
                blob,
                dense=dense,
                cal_t_init_us=cal["t_init_us"],
                cal_t_per_block_us=cal["t_per_block_us"],
                cal_t_per_kb_us=cal["t_per_kb_us"],
            )

            # Compiled C benchmark with cold starts intact (primary) and warm (secondary)
            cold_by_sid, cold_sum = run_c_bench(c_bin, ap, dense, sessions_tsv, repeats, warm=False)
            warm_by_sid, warm_sum = run_c_bench(c_bin, ap, dense, sessions_tsv, repeats, warm=True)

            # Exact symmetric gap-charged transport accounting + independent audit check
            recs: list[dict] = []
            for s_idx, sess in enumerate(sessions):
                sid = sess["session_id"]
                rdr = Reader(blob, dense=dense)
                for fn, st, en in sess["visits"]:
                    got = rdr.read(fn, st, en)
                    if got != files[fn][st:en]:
                        raise AssertionError(f"reader mismatch {arm_name} {sid} {fn}[{st}:{en}]")

                t0 = rdr.io.transport_metrics(gap=0, req_overhead=0)
                t64 = rdr.io.transport_metrics(gap=64, req_overhead=0)
                t64_o64 = rdr.io.transport_metrics(gap=64, req_overhead=64)
                t256 = rdr.io.transport_metrics(gap=256, req_overhead=0)
                t256_o256 = rdr.io.transport_metrics(gap=256, req_overhead=256)
                s_rounds = rdr.serial_rounds()

                # Independently verify transport accounting on every session!
                verify_session_ledger(
                    blob,
                    files,
                    sess["visits"],
                    dense=dense,
                    expected_by_gap={0: t0, 64: t64, 256: t256},
                )

                c_cold = cold_by_sid[sid]
                c_warm = warm_by_sid[sid]
                e2e_dc = PROFILE_DC.e2e_us(t64["wire_bytes"], t64["requests"], s_rounds, c_cold)
                e2e_wan = PROFILE_WAN.e2e_us(t256["wire_bytes"], t256["requests"], s_rounds, c_cold)

                recs.append(
                    {
                        "session_id": sid,
                        "k_files": sess["k_files"],
                        "n_hunks": sess["n_hunks"],
                        "raw_bytes": sess["raw_bytes"],
                        "logical_bytes": t0["logical_bytes"],
                        "requests_g0": t0["requests"],
                        "gap_bytes_g64": t64["gap_bytes"],
                        "wire_bytes_g64": t64["wire_bytes"],
                        "requests_g64": t64["requests"],
                        "effective_bytes_dc": t64_o64["effective_bytes"],
                        "gap_bytes_g256": t256["gap_bytes"],
                        "wire_bytes_g256": t256["wire_bytes"],
                        "requests_g256": t256["requests"],
                        "effective_bytes_wan": t256_o256["effective_bytes"],
                        "serial_rounds": s_rounds,
                        "cold_us": round(c_cold, 3),
                        "warm_us": round(c_warm, 3),
                        "e2e_dc_us": round(e2e_dc, 3),
                        "e2e_wan_us": round(e2e_wan, 3),
                    }
                )
            arm_session_records[arm_name] = recs

            # Stratified aggregates (all, k=1 short visits, k>=2 multi-file)
            def _agg(sub: list[dict]) -> dict:
                if not sub:
                    return {}
                return {
                    "n": len(sub),
                    "mean_logical_B": round(mean(r["logical_bytes"] for r in sub), 2),
                    "mean_gap_g64_B": round(mean(r["gap_bytes_g64"] for r in sub), 2),
                    "mean_wire_g64_B": round(mean(r["wire_bytes_g64"] for r in sub), 2),
                    "total_wire_g64_B": sum(r["wire_bytes_g64"] for r in sub),
                    "mean_reqs_g0": round(mean(r["requests_g0"] for r in sub), 2),
                    "mean_reqs_g64": round(mean(r["requests_g64"] for r in sub), 2),
                    "mean_eff_dc_B": round(mean(r["effective_bytes_dc"] for r in sub), 2),
                    "total_eff_dc_B": sum(r["effective_bytes_dc"] for r in sub),
                    "mean_gap_g256_B": round(mean(r["gap_bytes_g256"] for r in sub), 2),
                    "mean_wire_g256_B": round(mean(r["wire_bytes_g256"] for r in sub), 2),
                    "mean_reqs_g256": round(mean(r["requests_g256"] for r in sub), 2),
                    "mean_eff_wan_B": round(mean(r["effective_bytes_wan"] for r in sub), 2),
                    "total_eff_wan_B": sum(r["effective_bytes_wan"] for r in sub),
                    "mean_rounds": round(mean(r["serial_rounds"] for r in sub), 2),
                    "cold_p50_us": round(percentile([r["cold_us"] for r in sub], 0.50), 3),
                    "cold_p95_us": round(percentile([r["cold_us"] for r in sub], 0.95), 3),
                    "cold_p99_us": round(percentile([r["cold_us"] for r in sub], 0.99), 3),
                    "cold_mean_us": round(mean(r["cold_us"] for r in sub), 3),
                    "warm_p50_us": round(percentile([r["warm_us"] for r in sub], 0.50), 3),
                    "e2e_dc_p50_us": round(percentile([r["e2e_dc_us"] for r in sub], 0.50), 3),
                    "e2e_dc_p95_us": round(percentile([r["e2e_dc_us"] for r in sub], 0.95), 3),
                    "total_e2e_dc_us": round(sum(r["e2e_dc_us"] for r in sub), 2),
                    "e2e_wan_p50_us": round(percentile([r["e2e_wan_us"] for r in sub], 0.50), 3),
                    "e2e_wan_p95_us": round(percentile([r["e2e_wan_us"] for r in sub], 0.95), 3),
                    "total_e2e_wan_us": round(sum(r["e2e_wan_us"] for r in sub), 2),
                }

            k1_sub = [r for r in recs if r["k_files"] == 1]
            k2p_sub = [r for r in recs if r["k_files"] >= 2]
            k5p_sub = [r for r in recs if r["k_files"] >= 5]
            arm_summaries[arm_name] = {
                "arm": arm_name,
                "archive_key": arch_key,
                "dense": dense,
                "archive_bytes": len(blob),
                "archive_sha256": sha256_hex(blob),
                "all": _agg(recs),
                "k1": _agg(k1_sub),
                "k2p": _agg(k2p_sub),
                "k5p": _agg(k5p_sub),
                "c_bench_cold": cold_sum,
                "c_bench_warm": warm_sum,
            }

    # 3. Comparable archive size comparison: identify best zstd with archive_bytes <= 1.05 * sr04-core-dense
    dense_sz = len(archives["sr04-core"])
    size_matched_zstd = [a for a in ZSTD_ARMS if arm_summaries[a]["archive_bytes"] <= int(round(1.05 * dense_sz))]
    if not size_matched_zstd:
        # Fallback to smallest zstd archive strictly above dense_sz if all zstd arms are larger
        size_matched_zstd = [min(ZSTD_ARMS, key=lambda a: arm_summaries[a]["archive_bytes"])]

    best_matched_zstd_dc = min(size_matched_zstd, key=lambda a: arm_summaries[a]["all"]["total_eff_dc_B"])
    best_overall_zstd_dc = min(ZSTD_ARMS, key=lambda a: arm_summaries[a]["all"]["total_eff_dc_B"])

    return {
        "name": spec["name"],
        "lang": spec["lang"],
        "url": spec["url"],
        "ref": used_ref,
        "trace_meta": trace_meta,
        "sessions": sessions,
        "profiles": profiles,
        "arm_session_records": arm_session_records,
        "arm_summaries": arm_summaries,
        "layout_isolation": {
            "core_vs_flat_iso": iso_core,
            "core_local_vs_flat_iso_local": iso_core_local,
        },
        "audit": {
            "full_archives_ok": all(v["full_coverage_ok"] for v in full_audits.values()),
            "n_archives_audited": len(full_audits),
            "c_parity_ok": all(v["c_parity_ok"] for v in c_parity_reports.values()),
            "n_arm_session_checks": len(EVAL_ARMS) * len(sessions),
            "layout_isolation_ok": bool(
                iso_core["chunks_sha256_match"] and iso_core_local["chunks_sha256_match"]
            ),
        },
        "comparable_storage": {
            "sr04_core_dense_bytes": dense_sz,
            "size_matched_zstd_arms": size_matched_zstd,
            "best_matched_zstd_dc": best_matched_zstd_dc,
            "best_overall_zstd_dc": best_overall_zstd_dc,
        },
        "cal_reports": cal_reports,
    }


def fit_dev_models(dev_results: list[dict]) -> dict:
    """Fit ONLY dev-derived baselines (DevLookupSelector 2D/1D and dev_best_zstd)
    strictly on dev repos, to be saved and frozen before holdout evaluation."""
    pooled_sessions: list[dict] = []
    for r in dev_results:
        pooled_sessions.extend(r["sessions"])

    objectives = [
        ("wire_bytes_g64", PROFILE_LOCAL, "wire_bytes"),
        ("effective_bytes_dc", PROFILE_DC, "effective_bytes"),
        ("effective_bytes_wan", PROFILE_WAN, "effective_bytes"),
        ("e2e_dc_us", PROFILE_DC, "e2e_us"),
        ("e2e_wan_us", PROFILE_WAN, "e2e_us"),
    ]

    fitted: dict = {}
    for obj_key, _, _ in objectives:
        costs_by_arm: dict[str, list[float]] = {a: [] for a in FULL_SELECTOR_MENU}
        for r in dev_results:
            for a in FULL_SELECTOR_MENU:
                costs_by_arm[a].extend(float(rec[obj_key]) for rec in r["arm_session_records"][a])

        dev_best_zstd = min(
            [a for a in COMPRESSED_SELECTOR_MENU if a in ZSTD_ARMS],
            key=lambda a: sum(costs_by_arm[a]),
        )
        two_arm_menu = ["sr04-core-dense", dev_best_zstd]

        lkp_comp_2d = DevLookupSelector(use_2d=True).fit(pooled_sessions, costs_by_arm, COMPRESSED_SELECTOR_MENU)
        lkp_comp_1d = DevLookupSelector(use_2d=False).fit(pooled_sessions, costs_by_arm, COMPRESSED_SELECTOR_MENU)
        lkp_full_2d = DevLookupSelector(use_2d=True).fit(pooled_sessions, costs_by_arm, FULL_SELECTOR_MENU)
        lkp_full_1d = DevLookupSelector(use_2d=False).fit(pooled_sessions, costs_by_arm, FULL_SELECTOR_MENU)
        lkp_2arm_2d = DevLookupSelector(use_2d=True).fit(pooled_sessions, costs_by_arm, two_arm_menu)
        lkp_2arm_1d = DevLookupSelector(use_2d=False).fit(pooled_sessions, costs_by_arm, two_arm_menu)

        fitted[obj_key] = {
            "dev_best_zstd": dev_best_zstd,
            "two_arm_menu": two_arm_menu,
            "lookup_comp_2d": lkp_comp_2d.to_dict(),
            "lookup_comp_1d": lkp_comp_1d.to_dict(),
            "lookup_full_2d": lkp_full_2d.to_dict(),
            "lookup_full_1d": lkp_full_1d.to_dict(),
            "lookup_2arm_2d": lkp_2arm_2d.to_dict(),
            "lookup_2arm_1d": lkp_2arm_1d.to_dict(),
        }
    return fitted


def _load_lookup_from_dict(d: dict) -> DevLookupSelector:
    sel = DevLookupSelector(use_2d=d["use_2d"])
    sel.global_best = d["global_best"]
    sel.table_1d = dict(d["table_1d"])
    sel.table_2d = {}
    for k, v in d["table_2d"].items():
        kb, rb = k.split("|", 1)
        sel.table_2d[(kb, rb)] = v
    return sel


def evaluate_selectors_on_suite(results: list[dict], dev_models: dict) -> dict:
    """Run pre-session ZeroParamSelector vs DevLookupSelector vs Always-Dense vs Always-Tuned-Zstd
    on every repo individually AND pooled across the suite."""
    objectives: list[tuple[str, TransportProfile, str]] = [
        ("wire_bytes_g64", PROFILE_LOCAL, "wire_bytes"),
        ("effective_bytes_dc", PROFILE_DC, "effective_bytes"),
        ("effective_bytes_wan", PROFILE_WAN, "effective_bytes"),
        ("e2e_dc_us", PROFILE_DC, "e2e_us"),
        ("e2e_wan_us", PROFILE_WAN, "e2e_us"),
    ]

    report: dict = {"per_repo": {}, "pooled": {}}
    for obj_key, prof, pred_key in objectives:
        dm = dev_models[obj_key]
        dev_best_zstd = dm["dev_best_zstd"]
        two_arm_menu = dm["two_arm_menu"]

        lkp_comp_2d = _load_lookup_from_dict(dm["lookup_comp_2d"])
        lkp_comp_1d = _load_lookup_from_dict(dm["lookup_comp_1d"])
        lkp_full_2d = _load_lookup_from_dict(dm["lookup_full_2d"])
        lkp_full_1d = _load_lookup_from_dict(dm["lookup_full_1d"])
        lkp_2arm_2d = _load_lookup_from_dict(dm["lookup_2arm_2d"])
        lkp_2arm_1d = _load_lookup_from_dict(dm["lookup_2arm_1d"])

        report["per_repo"].setdefault(obj_key, {})

        # Accumulators for pooled suite evaluation
        pooled_sessions: list[dict] = []
        pooled_costs_full: dict[str, list[float]] = {a: [] for a in FULL_SELECTOR_MENU}
        pooled_sel_comp: list[str] = []
        pooled_lkp_comp_2d: list[str] = []
        pooled_lkp_comp_1d: list[str] = []
        pooled_sel_full: list[str] = []
        pooled_lkp_full_2d: list[str] = []
        pooled_lkp_full_1d: list[str] = []
        pooled_sel_2arm: list[str] = []
        pooled_lkp_2arm_2d: list[str] = []
        pooled_lkp_2arm_1d: list[str] = []

        # Also track prediction RMSE vs actual for sr04-core-dense and dev_best_zstd
        sq_errs_dense: list[float] = []
        sq_errs_zstd: list[float] = []

        for r in results:
            zsel = ZeroParamSelector(r["profiles"])
            sessions = r["sessions"]
            costs_full = {
                a: [float(rec[obj_key]) for rec in r["arm_session_records"][a]]
                for a in FULL_SELECTOR_MENU
            }

            sel_comp: list[str] = []
            lkp_c2: list[str] = []
            lkp_c1: list[str] = []
            sel_full: list[str] = []
            lkp_f2: list[str] = []
            lkp_f1: list[str] = []
            sel_2a: list[str] = []
            lkp_22: list[str] = []
            lkp_21: list[str] = []

            for i, sess in enumerate(sessions):
                vis = sess["visits"]
                ch_f, preds_f = zsel.choose(vis, FULL_SELECTOR_MENU, objective=pred_key, profile=prof)
                ch_c = min(COMPRESSED_SELECTOR_MENU, key=lambda n: (preds_f[n][pred_key], n))
                ch_2 = min(two_arm_menu, key=lambda n: (preds_f[n][pred_key], n))

                sel_comp.append(ch_c)
                lkp_c2.append(lkp_comp_2d.choose(vis))
                lkp_c1.append(lkp_comp_1d.choose(vis))
                sel_full.append(ch_f)
                lkp_f2.append(lkp_full_2d.choose(vis))
                lkp_f1.append(lkp_full_1d.choose(vis))
                sel_2a.append(ch_2)
                lkp_22.append(lkp_2arm_2d.choose(vis))
                lkp_21.append(lkp_2arm_1d.choose(vis))

                sq_errs_dense.append((preds_f["sr04-core-dense"][pred_key] - costs_full["sr04-core-dense"][i]) ** 2)
                sq_errs_zstd.append((preds_f[dev_best_zstd][pred_key] - costs_full[dev_best_zstd][i]) ** 2)

            zstd_in_menu = [a for a in COMPRESSED_SELECTOR_MENU if a in ZSTD_ARMS]
            eval_comp = evaluate_selector_costs(
                sessions,
                {a: costs_full[a] for a in COMPRESSED_SELECTOR_MENU},
                sel_comp,
                lkp_c2,
                lkp_c1,
                candidates=COMPRESSED_SELECTOR_MENU,
                dense_arm="sr04-core-dense",
                dev_best_zstd_arm=dev_best_zstd,
                zstd_candidates=zstd_in_menu,
            )
            eval_full = evaluate_selector_costs(
                sessions,
                costs_full,
                sel_full,
                lkp_f2,
                lkp_f1,
                candidates=FULL_SELECTOR_MENU,
                dense_arm="sr04-core-dense",
                dev_best_zstd_arm=dev_best_zstd,
                zstd_candidates=zstd_in_menu,
            )
            eval_2arm = evaluate_selector_costs(
                sessions,
                {a: costs_full[a] for a in two_arm_menu},
                sel_2a,
                lkp_22,
                lkp_21,
                candidates=two_arm_menu,
                dense_arm="sr04-core-dense",
                dev_best_zstd_arm=dev_best_zstd,
                zstd_candidates=[dev_best_zstd],
            )
            report["per_repo"][obj_key][r["name"]] = {
                "compressed_menu": eval_comp,
                "two_arm_menu": eval_2arm,
                "full_menu_with_direct": eval_full,
            }

            pooled_sessions.extend(sessions)
            for a in FULL_SELECTOR_MENU:
                pooled_costs_full[a].extend(costs_full[a])
            pooled_sel_comp.extend(sel_comp)
            pooled_lkp_comp_2d.extend(lkp_c2)
            pooled_lkp_comp_1d.extend(lkp_c1)
            pooled_sel_full.extend(sel_full)
            pooled_lkp_full_2d.extend(lkp_f2)
            pooled_lkp_full_1d.extend(lkp_f1)
            pooled_sel_2arm.extend(sel_2a)
            pooled_lkp_2arm_2d.extend(lkp_22)
            pooled_lkp_2arm_1d.extend(lkp_21)

        zstd_in_menu = [a for a in COMPRESSED_SELECTOR_MENU if a in ZSTD_ARMS]
        report["pooled"][obj_key] = {
            "compressed_menu": evaluate_selector_costs(
                pooled_sessions,
                {a: pooled_costs_full[a] for a in COMPRESSED_SELECTOR_MENU},
                pooled_sel_comp,
                pooled_lkp_comp_2d,
                pooled_lkp_comp_1d,
                candidates=COMPRESSED_SELECTOR_MENU,
                dense_arm="sr04-core-dense",
                dev_best_zstd_arm=dev_best_zstd,
                zstd_candidates=zstd_in_menu,
            ),
            "two_arm_menu": evaluate_selector_costs(
                pooled_sessions,
                {a: pooled_costs_full[a] for a in two_arm_menu},
                pooled_sel_2arm,
                pooled_lkp_2arm_2d,
                pooled_lkp_2arm_1d,
                candidates=two_arm_menu,
                dense_arm="sr04-core-dense",
                dev_best_zstd_arm=dev_best_zstd,
                zstd_candidates=[dev_best_zstd],
            ),
            "full_menu_with_direct": evaluate_selector_costs(
                pooled_sessions,
                pooled_costs_full,
                pooled_sel_full,
                pooled_lkp_full_2d,
                pooled_lkp_full_1d,
                candidates=FULL_SELECTOR_MENU,
                dense_arm="sr04-core-dense",
                dev_best_zstd_arm=dev_best_zstd,
                zstd_candidates=zstd_in_menu,
            ),
            "pred_rmse_sr04_core_dense": round((mean(sq_errs_dense)) ** 0.5, 2) if sq_errs_dense else 0.0,
            "pred_rmse_dev_zstd": round((mean(sq_errs_zstd)) ** 0.5, 2) if sq_errs_zstd else 0.0,
        }
    return report


def save_suite_receipts(suite_name: str, results: list[dict], selector_report: dict, dev_models: dict) -> None:
    out_dir = RECEIPTS_DIR / suite_name
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Summary CSV across all repos and arms
    summary_rows: list[dict] = []
    for r in results:
        for arm_name, _, _ in EVAL_ARMS:
            s = r["arm_summaries"][arm_name]
            a = s["all"]
            k1 = s["k1"]
            k2 = s["k2p"]
            summary_rows.append(
                {
                    "repo": r["name"],
                    "lang": r["lang"],
                    "arm": arm_name,
                    "dense": int(s["dense"]),
                    "archive_bytes": s["archive_bytes"],
                    "n_sessions": a["n"],
                    "mean_logical_B": a["mean_logical_B"],
                    "mean_gap_g64_B": a["mean_gap_g64_B"],
                    "mean_wire_g64_B": a["mean_wire_g64_B"],
                    "total_wire_g64_B": a["total_wire_g64_B"],
                    "mean_reqs_g0": a["mean_reqs_g0"],
                    "mean_reqs_g64": a["mean_reqs_g64"],
                    "mean_eff_dc_B": a["mean_eff_dc_B"],
                    "total_eff_dc_B": a["total_eff_dc_B"],
                    "mean_wire_g256_B": a["mean_wire_g256_B"],
                    "mean_reqs_g256": a["mean_reqs_g256"],
                    "mean_eff_wan_B": a["mean_eff_wan_B"],
                    "mean_rounds": a["mean_rounds"],
                    "cold_p50_us": a["cold_p50_us"],
                    "cold_p95_us": a["cold_p95_us"],
                    "cold_p99_us": a["cold_p99_us"],
                    "warm_p50_us": a["warm_p50_us"],
                    "e2e_dc_p50_us": a["e2e_dc_p50_us"],
                    "e2e_dc_p95_us": a["e2e_dc_p95_us"],
                    "e2e_wan_p50_us": a["e2e_wan_p50_us"],
                    "k1_mean_eff_dc_B": k1.get("mean_eff_dc_B", ""),
                    "k2p_mean_eff_dc_B": k2.get("mean_eff_dc_B", ""),
                }
            )
    write_csv(out_dir / "summary.csv", summary_rows)

    # 2. Pure layout isolation CSV
    iso_rows: list[dict] = []
    for r in results:
        for pair_name, comp_arm, flat_arm, iso_key in [
            ("core_dense", "sr04-core-dense", "sr04-flat-iso-dense", "core_vs_flat_iso"),
            ("core_local_dense", "sr04-core-local-dense", "sr04-flat-iso-local-dense", "core_local_vs_flat_iso_local"),
            ("core_ranges", "sr04-core-ranges", "sr04-flat-iso-ranges", "core_vs_flat_iso"),
        ]:
            c_s = r["arm_summaries"][comp_arm]
            f_s = r["arm_summaries"][flat_arm]
            iso = r["layout_isolation"][iso_key]
            iso_rows.append(
                {
                    "repo": r["name"],
                    "pair": pair_name,
                    "n_chunks_identical": iso["n_chunks_identical"],
                    "chunks_sha256_match": int(iso["chunks_sha256_match"]),
                    "composed_archive_B": c_s["archive_bytes"],
                    "flat_iso_archive_B": f_s["archive_bytes"],
                    "archive_delta_B": f_s["archive_bytes"] - c_s["archive_bytes"],
                    "composed_wire_g64_B": c_s["all"]["mean_wire_g64_B"],
                    "flat_iso_wire_g64_B": f_s["all"]["mean_wire_g64_B"],
                    "wire_g64_delta_B": round(f_s["all"]["mean_wire_g64_B"] - c_s["all"]["mean_wire_g64_B"], 2),
                    "composed_eff_dc_B": c_s["all"]["mean_eff_dc_B"],
                    "flat_iso_eff_dc_B": f_s["all"]["mean_eff_dc_B"],
                    "eff_dc_delta_B": round(f_s["all"]["mean_eff_dc_B"] - c_s["all"]["mean_eff_dc_B"], 2),
                    "composed_reqs_g64": c_s["all"]["mean_reqs_g64"],
                    "flat_iso_reqs_g64": f_s["all"]["mean_reqs_g64"],
                    "composed_cold_p50_us": c_s["all"]["cold_p50_us"],
                    "flat_iso_cold_p50_us": f_s["all"]["cold_p50_us"],
                    "composed_cold_p95_us": c_s["all"]["cold_p95_us"],
                    "flat_iso_cold_p95_us": f_s["all"]["cold_p95_us"],
                }
            )
    write_csv(out_dir / "layout_isolation.csv", iso_rows)

    # 3. Manifest, audit, selector decisions, and dev lookup model
    manifest = {
        "suite": suite_name,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": sys.version.split()[0],
        "bench_repeats": BENCH_REPEATS,
        "repos": [
            {
                "name": r["name"],
                "lang": r["lang"],
                "url": r["url"],
                "ref": r["ref"],
                "trace_meta": r["trace_meta"],
                "comparable_storage": r["comparable_storage"],
                "layout_isolation": r["layout_isolation"],
                "audit": r["audit"],
            }
            for r in results
        ],
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (out_dir / "selector_report.json").write_text(json.dumps(selector_report, indent=2) + "\n")
    if suite_name == "dev":
        (out_dir / "dev_lookup_models.json").write_text(json.dumps(dev_models, indent=2) + "\n")

    # 4. Compact per-session CSV for independent auditing
    sess_rows: list[dict] = []
    for r in results:
        for arm_name in FULL_SELECTOR_MENU + ["sr04-flat-iso-dense", "sr04-core-ranges", "sr04-flat-iso-ranges"]:
            for rec in r["arm_session_records"][arm_name]:
                sess_rows.append({"repo": r["name"], "arm": arm_name, **rec})
    write_csv(out_dir / "sessions.csv", sess_rows)


def print_console_digest(suite_name: str, results: list[dict], selector_report: dict) -> None:
    print(f"\n=== SR04 {suite_name.upper()} DIGEST ===")
    for r in results:
        cs = r["comparable_storage"]
        d = r["arm_summaries"]["sr04-core-dense"]
        f = r["arm_summaries"]["sr04-flat-iso-dense"]
        zm = r["arm_summaries"][cs["best_matched_zstd_dc"]]
        zo = r["arm_summaries"][cs["best_overall_zstd_dc"]]
        print(
            f"\nRepo {r['name']} ({r['lang']}, {r['trace_meta']['n_sessions']} sessions, "
            f"k=1:{r['trace_meta']['n_k1_sessions']}, k>=2:{r['trace_meta']['n_sessions']-r['trace_meta']['n_k1_sessions']}):"
        )
        print(
            f"  Layout iso (chunks identical={r['layout_isolation']['core_vs_flat_iso']['n_chunks_identical']}): "
            f"composed={d['archive_bytes']}B vs flat-iso={f['archive_bytes']}B "
            f"(+{f['archive_bytes']-d['archive_bytes']}B), "
            f"eff_dc={d['all']['mean_eff_dc_B']} vs {f['all']['mean_eff_dc_B']}B, "
            f"cold p50/p95={d['all']['cold_p50_us']}/{d['all']['cold_p95_us']} vs "
            f"{f['all']['cold_p50_us']}/{f['all']['cold_p95_us']} us"
        )
        print(
            f"  vs size-matched {cs['best_matched_zstd_dc']} ({zm['archive_bytes']}B): "
            f"eff_dc={d['all']['mean_eff_dc_B']} vs {zm['all']['mean_eff_dc_B']}B, "
            f"wire_g64={d['all']['mean_wire_g64_B']} (gap={d['all']['mean_gap_g64_B']}) vs "
            f"{zm['all']['mean_wire_g64_B']} (gap={zm['all']['mean_gap_g64_B']}), "
            f"cold p50/p95={d['all']['cold_p50_us']}/{d['all']['cold_p95_us']} vs "
            f"{zm['all']['cold_p50_us']}/{zm['all']['cold_p95_us']} us"
        )
        print(
            f"  vs overall-best {cs['best_overall_zstd_dc']} ({zo['archive_bytes']}B): "
            f"eff_dc={d['all']['mean_eff_dc_B']} vs {zo['all']['mean_eff_dc_B']}B, "
            f"cold p50/p95={d['all']['cold_p50_us']}/{d['all']['cold_p95_us']} vs "
            f"{zo['all']['cold_p50_us']}/{zo['all']['cold_p95_us']} us"
        )

    print("\n--- Pre-Session Selector Decision Cost (Pooled) ---")
    for obj_key in ("wire_bytes_g64", "effective_bytes_dc", "e2e_dc_us", "e2e_wan_us"):
        p_comp = selector_report["pooled"][obj_key]["compressed_menu"]
        p_2arm = selector_report["pooled"][obj_key]["two_arm_menu"]
        print(
            f"  [{obj_key}] COMPRESSED MENU: sel={p_comp['total_selector']} | "
            f"dense={p_comp['total_always_dense']} ({p_comp['savings_vs_dense_pct']:+.2f}%) | "
            f"oracle_zstd({p_comp['oracle_best_zstd_arm']})={p_comp['total_oracle_zstd']} ({p_comp['savings_vs_oracle_zstd_pct']:+.2f}%) | "
            f"lookup2d={p_comp['total_lookup_2d']} ({p_comp['savings_vs_lookup_2d_pct']:+.2f}%) | "
            f"oracle={p_comp['total_session_oracle']} | beats_all_3={p_comp['beats_all_three']}"
        )
        print(
            f"  [{obj_key}] 2-ARM MENU:      sel={p_2arm['total_selector']} | "
            f"dense={p_2arm['total_always_dense']} ({p_2arm['savings_vs_dense_pct']:+.2f}%) | "
            f"dev_zstd({p_2arm['dev_best_zstd_arm']})={p_2arm['total_dev_zstd']} ({p_2arm['savings_vs_dev_zstd_pct']:+.2f}%) | "
            f"lookup2d={p_2arm['total_lookup_2d']} ({p_2arm['savings_vs_lookup_2d_pct']:+.2f}%) | "
            f"beats_all_3={p_2arm['beats_all_three']}"
        )


def verify_freeze_before_holdout() -> None:
    freeze_fp = ROOT / "SHA256SUMS-FREEZE"
    if not freeze_fp.exists():
        raise RuntimeError("SHA256SUMS-FREEZE missing — freeze SR04 before running holdout!")
    for raw in freeze_fp.read_text().splitlines():
        if not raw.strip():
            continue
        expected, rel = raw.split(None, 1)
        got = sha256_hex((ROOT / rel).read_bytes())
        if got != expected:
            raise RuntimeError(f"SHA256SUMS-FREEZE mismatch on {rel}: {got} != {expected}")


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] not in ("dev", "holdout"):
        print("usage: python3 run_v4.py <dev|holdout>", file=sys.stderr)
        sys.exit(2)
    suite = sys.argv[1]
    c_bin = compile_c_decoder(CACHE_DIR / "bin")
    print(f"Compiled C11 decoder: {c_bin}", flush=True)

    if suite == "dev":
        results = [evaluate_repo(spec, c_bin, CACHE_DIR) for spec in DEV_REPOS]
        dev_models = fit_dev_models(results)
        sel_report = evaluate_selectors_on_suite(results, dev_models)
        save_suite_receipts("dev", results, sel_report, dev_models)
        print_console_digest("dev", results, sel_report)
    else:
        verify_freeze_before_holdout()
        dev_models_fp = RECEIPTS_DIR / "dev" / "dev_lookup_models.json"
        if not dev_models_fp.exists():
            raise RuntimeError("dev_lookup_models.json missing — run `python3 run_v4.py dev` before freezing!")
        dev_models = json.loads(dev_models_fp.read_text())
        results = [evaluate_repo(spec, c_bin, CACHE_DIR) for spec in HOLDOUT_REPOS]
        sel_report = evaluate_selectors_on_suite(results, dev_models)
        save_suite_receipts("holdout", results, sel_report, dev_models)
        print_console_digest("holdout", results, sel_report)


if __name__ == "__main__":
    main()
