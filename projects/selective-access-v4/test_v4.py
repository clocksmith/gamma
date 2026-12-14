"""Unit and integration tests for SR04: pure layout isolation, symmetric gap-charged
transport accounting (including zstd), compiled C11 == Python == raw parity, adversarial
corruption rejection, git commit trace extraction, and pre-session selector accounting.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from audit import (
    StandaloneDecoder,
    verify_archive_full,
    verify_c_decoder_parity,
    verify_layout_isolation,
    verify_session_ledger,
)
from predict import (
    PROFILE_DC,
    ArchiveProfileV4,
    DevLookupSelector,
    ZeroParamSelector,
    evaluate_selector_costs,
)
from reader import Reader, transport_summary_from_intervals
from run_v4 import compile_c_decoder, run_c_bench, run_c_calibrate
from trace import extract_git_review_trace, write_sessions_tsv
from writer import encode, encode_isolated_pair


def _make_sample_files() -> dict[str, bytes]:
    base_header = (
        b"from __future__ import annotations\n"
        b"import dataclasses\n"
        b"from typing import Iterable, Optional\n\n"
    )
    files: dict[str, bytes] = {}
    for i in range(6):
        body = bytearray(base_header)
        for j in range(18):
            body.extend(
                f"def compute_metric_{i}_{j}(values: list[int], threshold: int = {j + 1}) -> int:\n"
                f"    total = sum(v for v in values if v >= threshold)\n"
                f"    return total + {i * 10 + j}\n\n".encode("utf-8")
            )
        if i == 0:
            # Include a rare UTF-8 byte sequence unique to file 0 to test local leaves
            body.extend("# rare symbol: \xc3\xa9\xc3\xbc\n".encode("latin1"))
        files[f"pkg/mod_{i}.py"] = bytes(body)
    return files


class TestSR04Core(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp_build = tempfile.TemporaryDirectory(prefix="sr04_test_bin_")
        cls.c_bin = compile_c_decoder(Path(cls.tmp_build.name))
        cls.files = _make_sample_files()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp_build.cleanup()

    def test_all_codecs_roundtrip_and_c_parity(self) -> None:
        c6, c8 = encode_isolated_pair(self.files, block_size=256, core_cap=160, local_cap=0)
        c6_cl, c8_cl = encode_isolated_pair(self.files, block_size=256, core_cap=144, local_cap=16)
        blobs = {
            "direct": (encode(self.files, 0, "direct"), True),
            "raw": (encode(self.files, 256, "raw"), True),
            "zstd-256": (encode(self.files, 256, "zstd"), True),
            "zstd-512": (encode(self.files, 512, "zstd"), True),
            "trained-256": (encode(self.files, 256, "trained-256"), True),
            "sr04-local-only": (encode(self.files, 256, "sr04-local-only"), True),
            "sr04-core-dense": (c6, True),
            "sr04-flat-iso-dense": (c8, True),
            "sr04-core-ranges": (c6, False),
            "sr04-flat-iso-ranges": (c8, False),
            "sr04-core-local-dense": (c6_cl, True),
            "sr04-flat-iso-local-dense": (c8_cl, True),
        }

        sessions = [
            {
                "session_id": "s0_k1_short",
                "visits": [("pkg/mod_0.py", 12, 95)],
            },
            {
                "session_id": "s1_k1_two_hunks",
                "visits": [("pkg/mod_1.py", 0, 140), ("pkg/mod_1.py", 900, 1250)],
            },
            {
                "session_id": "s2_k4_multi",
                "visits": [
                    ("pkg/mod_0.py", 300, 720),
                    ("pkg/mod_2.py", 50, 410),
                    ("pkg/mod_3.py", 600, 1100),
                    ("pkg/mod_5.py", 100, 620),
                ],
            },
        ]

        with tempfile.TemporaryDirectory(prefix="sr04_t_") as td:
            tdir = Path(td)
            tsv = tdir / "sessions.tsv"
            write_sessions_tsv(tsv, sessions)

            for name, (blob, dense) in blobs.items():
                # 1. Full archive coverage & reconstruction via independent audit
                verify_archive_full(blob, self.files)

                # 2. Reader + independent audit session checks across gaps 0, 64, 256
                for sess in sessions:
                    rdr = Reader(blob, dense=dense)
                    for fn, s, e in sess["visits"]:
                        self.assertEqual(rdr.read(fn, s, e), self.files[fn][s:e], msg=name)
                    exp = {g: rdr.io.transport_metrics(gap=g, req_overhead=0) for g in (0, 64, 256)}
                    verify_session_ledger(blob, self.files, sess["visits"], dense=dense, expected_by_gap=exp)

                # 3. Compiled C11 bit-exact SHA-256 parity + bench + calibrate
                ap = tdir / f"{name}.sr04"
                ap.write_bytes(blob)
                verify_c_decoder_parity(self.c_bin, ap, dense, tsv, self.files, sessions)
                per_s, summ = run_c_bench(self.c_bin, ap, dense, tsv, repeats=3, warm=False)
                self.assertEqual(len(per_s), len(sessions))
                self.assertGreaterEqual(summ["p50_us"], 0.0)
                cal = run_c_calibrate(self.c_bin, ap, dense, repeats=3)
                self.assertGreater(cal["total_raw"], 0)

    def test_pure_layout_isolation_and_tamper_detection(self) -> None:
        c6, c8 = encode_isolated_pair(self.files, block_size=256, core_cap=160, local_cap=0)
        rep = verify_layout_isolation(c6, c8)
        self.assertTrue(rep["chunks_sha256_match"])
        self.assertGreater(rep["n_chunks_identical"], 20)
        self.assertGreater(rep["flat_iso_shared_bank_bytes"], rep["composed_shared_bank_bytes"])
        self.assertEqual(rep["shared_bank_delta_bytes"], rep["archive_delta_bytes"])

        # Flip 1 bit in the last chunk payload of c8 -> isolation check MUST fail
        tampered = bytearray(c8)
        tampered[-1] ^= 0x01
        with self.assertRaises(AssertionError):
            verify_layout_isolation(c6, bytes(tampered))

    def test_symmetric_gap_charging_on_zstd_and_sr04(self) -> None:
        # Unit check on intervals [10, 20) and [45, 60): gap = 25 B
        t0 = transport_summary_from_intervals([(10, 20), (45, 60)], gap=0, req_overhead=0)
        t64 = transport_summary_from_intervals([(10, 20), (45, 60)], gap=64, req_overhead=64)
        self.assertEqual(t0["logical_bytes"], 25)
        self.assertEqual(t0["gap_bytes"], 0)
        self.assertEqual(t0["wire_bytes"], 25)
        self.assertEqual(t0["requests"], 2)

        self.assertEqual(t64["logical_bytes"], 25)
        self.assertEqual(t64["gap_bytes"], 25)
        self.assertEqual(t64["wire_bytes"], 50)
        self.assertEqual(t64["requests"], 1)
        self.assertEqual(t64["effective_bytes"], 114)

        # End-to-end check on zstd-256 AND sr04-core-ranges: whenever requests drop under gap=64,
        # gap_bytes MUST be strictly positive and wire_bytes == logical_bytes + gap_bytes!
        visits = [("pkg/mod_0.py", 0, 128), ("pkg/mod_0.py", 512, 640)]
        for kind, dense in [("zstd", True), ("sr04-core", True), ("sr04-core", False)]:
            blob = encode(self.files, 256, kind)
            rdr = Reader(blob, dense=dense)
            for fn, s, e in visits:
                self.assertEqual(rdr.read(fn, s, e), self.files[fn][s:e])
            m0 = rdr.io.transport_metrics(gap=0)
            m256 = rdr.io.transport_metrics(gap=256)
            self.assertEqual(m0["gap_bytes"], 0)
            self.assertEqual(m256["wire_bytes"], m256["logical_bytes"] + m256["gap_bytes"])
            if m256["requests"] < m0["requests"]:
                self.assertGreater(m256["gap_bytes"], 0)

    def test_serial_rounds(self) -> None:
        v = [("pkg/mod_1.py", 10, 400)]
        for kind, sz, dense, exp_min, exp_max in [
            ("direct", 0, True, 2, 2),
            ("zstd", 256, True, 3, 3),
            ("trained-256", 256, True, 3, 3),
            ("sr04-core", 256, True, 3, 3),
            ("sr04-flat-iso", 256, True, 3, 3),
            ("sr04-local-only", 256, True, 3, 3),
            ("sr04-core", 256, False, 4, 20),
        ]:
            blob = encode(self.files, sz, kind)
            rdr = Reader(blob, dense=dense)
            for fn, s, e in v:
                rdr.read(fn, s, e)
            rounds = rdr.serial_rounds()
            self.assertGreaterEqual(rounds, exp_min, msg=f"{kind} dense={dense}")
            self.assertLessEqual(rounds, exp_max, msg=f"{kind} dense={dense}")

    def test_adversarial_corruption_rejected_python_and_c(self) -> None:
        c6, c8 = encode_isolated_pair(self.files, block_size=256, core_cap=160, local_cap=0)
        # Bad magic
        bad_magic = b"SR99" + c6[4:]
        with self.assertRaises(ValueError):
            Reader(bad_magic, dense=True)
        with self.assertRaises(AssertionError):
            StandaloneDecoder(bad_magic, dense=True)

        # Truncated archive hitting last chunk rejected by C binary and Python reader
        with tempfile.TemporaryDirectory(prefix="sr04_adv_") as td:
            tdir = Path(td)
            bad_blob = c8[:-15]
            bad_p = tdir / "bad.sr04"
            bad_p.write_bytes(bad_blob)
            end5 = len(self.files["pkg/mod_5.py"])
            tsv = tdir / "s.tsv"
            tsv.write_text(f"s0\tpkg/mod_5.py\t0\t{end5}\n")
            proc = subprocess.run(
                [str(self.c_bin), "verify", str(bad_p), "1", str(tsv)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            self.assertNotEqual(proc.returncode, 0)
            with self.assertRaises(ValueError):
                Reader(bad_blob, dense=True).read("pkg/mod_5.py", 0, end5)

    def test_predictor_and_selector_accounting(self) -> None:
        blobs = {
            "zstd-256": encode(self.files, 256, "zstd"),
            "zstd-512": encode(self.files, 512, "zstd"),
            "sr04-core-dense": encode(self.files, 256, "sr04-core"),
        }
        profiles = {k: ArchiveProfileV4(b, dense=True) for k, b in blobs.items()}
        sel = ZeroParamSelector(profiles)
        cands = ["zstd-256", "zstd-512", "sr04-core-dense"]
        sessions = [
            {"session_id": "s0", "visits": [("pkg/mod_0.py", 0, 100)]},
            {
                "session_id": "s1",
                "visits": [(f"pkg/mod_{i}.py", 0, 1200) for i in range(6)],
            },
        ]
        actual = {a: [] for a in cands}
        sel_ch: list[str] = []
        for s in sessions:
            ch, preds = sel.choose(s["visits"], cands, objective="effective_bytes", profile=PROFILE_DC)
            sel_ch.append(ch)
            for a in cands:
                rdr = Reader(blobs[a], dense=True)
                for fn, st, en in s["visits"]:
                    rdr.read(fn, st, en)
                act = float(rdr.io.transport_metrics(gap=64, req_overhead=64)["effective_bytes"])
                actual[a].append(act)
                # Prediction must be within reasonable proximity of actual
                self.assertLess(abs(preds[a]["effective_bytes"] - act) / act, 0.25)

        lkp = DevLookupSelector(use_2d=True).fit(sessions, actual, cands)
        lkp_ch = [lkp.choose(s["visits"]) for s in sessions]
        ev = evaluate_selector_costs(
            sessions,
            actual,
            sel_ch,
            lkp_ch,
            lkp_ch,
            candidates=cands,
            dense_arm="sr04-core-dense",
            dev_best_zstd_arm="zstd-512",
            zstd_candidates=["zstd-256", "zstd-512"],
        )
        self.assertGreaterEqual(ev["regret_selector"], 0.0)
        self.assertEqual(ev["n_sessions"], 2)

    def test_git_commit_trace_extractor(self) -> None:
        with tempfile.TemporaryDirectory(prefix="sr04_git_") as td:
            repo = Path(td)
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)

            src = repo / "src"
            src.mkdir()
            for i in range(4):
                lines = [f"def fn_{i}_{j}(x): return x + {j}\n" for j in range(30)]
                (src / f"f{i}.py").write_text("".join(lines))
            subprocess.run(["git", "add", "."], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)

            # Commit 1: k=1 short fix in f0
            txt = (src / "f0.py").read_text().replace("return x + 5", "return x * 2 + 5")
            (src / "f0.py").write_text(txt)
            subprocess.run(["git", "commit", "-q", "-am", "fix f0"], cwd=repo, check=True)

            # Commit 2: k=2 multi-file edit in f0 (later edit to same file!) and f1
            txt0 = (src / "f0.py").read_text().replace("return x + 20", "return x + 200")
            txt1 = (src / "f1.py").read_text().replace("return x + 10", "return x + 100")
            (src / "f0.py").write_text(txt0)
            (src / "f1.py").write_text(txt1)
            subprocess.run(["git", "commit", "-q", "-am", "edit f0 f1"], cwd=repo, check=True)

            # Commit 3: k=3 edit
            for i in (1, 2, 3):
                t = (src / f"f{i}.py").read_text().replace("return x + 3", "return x + 33")
                (src / f"f{i}.py").write_text(t)
            subprocess.run(["git", "commit", "-q", "-am", "edit f1 f2 f3"], cwd=repo, check=True)

            files, sessions, meta = extract_git_review_trace(
                repo,
                "HEAD",
                extensions=(".py",),
                path_prefixes=("src/",),
                min_file_bytes=200,
                max_file_bytes=16384,
            )
            self.assertEqual(len(files), 4)
            self.assertEqual(len(sessions), 3)
            self.assertEqual(meta["n_k1_sessions"], 1)
            for s in sessions:
                for fn, st, en in s["visits"]:
                    self.assertIn(fn, files)
                    self.assertTrue(0 <= st < en <= len(files[fn]))


if __name__ == "__main__":
    unittest.main()
