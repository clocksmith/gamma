#!/usr/bin/env python3
"""Unit tests for O5 two-interval separation, verify_independent tamper rejection,
score.py exactness discipline, and select_instances.py synthetic fixture disjointness.

Touches ZERO real external packages and ZERO fresh panels.
"""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import baseline_common as bc  # noqa: E402
import gating_rule as gr  # noqa: E402
import hybrid  # noqa: E402
import score as scorer  # noqa: E402
import select_instances as sel  # noqa: E402
import verify_independent as vi  # noqa: E402


class TestO5AndVerifierGuards(unittest.TestCase):
    def test_two_interval_solver_no_never_lifts_certified_score(self) -> None:
        # Corpus with r=67, |Sigma|=73 (A08-like): probes Q = [64, 67, 68, 69, 70]
        # Arm reports certified [69, 72] (NOT exact! 71..72 never exact) and solver-reported [72, 72]
        meas = {
            "arms": ["r3_baseline_only", "r3_baseline_plus_always_tree", "r3_baseline_plus_gated_tree"],
            "measurements": {
                "synthetic_1": {
                    "r3_baseline_only": {
                        "rank": 67,
                        "alphabet": 73,
                        "wall_seconds": 10.0,
                        "diagnostic_seconds": 0.0,
                        "tree_seconds": 0.0,
                        "peak_rss_bytes": 1024,
                        "verified_certified_interval": [69, 72],
                        "verified_solver_reported_interval": [72, 72],
                        "independent_verification": {"verify_seconds": 0.0},
                    },
                    "r3_baseline_plus_always_tree": {
                        "rank": 67,
                        "alphabet": 73,
                        "wall_seconds": 25.0,
                        "diagnostic_seconds": 0.0,
                        "tree_seconds": 15.0,
                        "peak_rss_bytes": 1024,
                        "verified_certified_interval": [71, 72],
                        "verified_solver_reported_interval": [72, 72],
                        "certificate_schema": "bits-hybrid-certificate/v1",
                        "certificate_bytes": 12000,
                        "certificate_nodes": 12,
                        "independent_verification": {"verify_seconds": 0.5},
                    },
                    "r3_baseline_plus_gated_tree": {
                        "rank": 67,
                        "alphabet": 73,
                        "wall_seconds": 12.0,
                        "diagnostic_seconds": 0.1,
                        "tree_seconds": 2.0,
                        "peak_rss_bytes": 1024,
                        "verified_certified_interval": [71, 72],
                        "verified_solver_reported_interval": [72, 72],
                        "certificate_schema": "bits-hybrid-certificate/v1",
                        "certificate_bytes": 12000,
                        "certificate_nodes": 12,
                        "independent_verification": {"verify_seconds": 0.5},
                    },
                }
            },
        }
        sc = scorer.score_measurements(meas)
        base = sc["per_arm"]["r3_baseline_only"]
        gat = sc["per_arm"]["r3_baseline_plus_gated_tree"]
        # Probes Q = [64, 67, 68, 69, 70] -> 5 questions
        # Certified [69, 72] settles 64, 67, 68 (3/5); solver [72, 72] settles 5/5 and exact=1
        self.assertEqual(base["certified_settled_budget_questions"], 3)
        self.assertEqual(base["certified_exact_minima"], 0)
        self.assertEqual(base["solver_reported_settled_budget_questions"], 5)
        self.assertEqual(base["solver_reported_exact_minima"], 1)
        # Certified [71, 72] settles 64, 67, 68, 69, 70 (5/5) BUT exact MUST remain 0 (71 != 72)!
        self.assertEqual(gat["certified_settled_budget_questions"], 5)
        self.assertEqual(gat["certified_exact_minima"], 0)

    def test_hybrid_verifier_rejects_o2_and_o4_tampering(self) -> None:
        progs = ["axby", "byax", "aybx", "bxay"]
        res = hybrid.solve_hybrid_certificate(progs, max_level=2)
        cert = res["certificate"]
        self.assertIsNotNone(cert)
        ok = vi.verify_certificate(progs, cert)
        self.assertEqual(ok["certified_lower_bound"], res["certified_lower_bound"])

        # 1. Composite modulus must be rejected
        bad_prime = copy.deepcopy(cert)
        bad_prime["prime"] = 1_000_000_008
        with self.assertRaises(ValueError):
            vi.verify_certificate(progs, bad_prime)

        # 2. O2 inflated refutes T without matching root spare must be rejected
        bad_t = copy.deepcopy(cert)
        bad_t["refutes"] += 1
        with self.assertRaises(ValueError):
            vi.verify_certificate(progs, bad_t)

        # 3. Potential cert tampering must be rejected
        pre = bc.preprocess_corpus(progs)
        pk = bc.run_packing_bound(pre)
        pcert = pk["certificate"]
        self.assertIsNotNone(pcert)
        vi.verify_certificate(progs, pcert)
        bad_p = copy.deepcopy(pcert)
        bad_p["refutes"] += 10
        with self.assertRaises(ValueError):
            vi.verify_certificate(progs, bad_p)

    def test_select_instances_synthetic_fixture_disjoint_and_zero_host_paths(self) -> None:
        with tempfile.TemporaryDirectory(prefix="bits-sel-test-") as td:
            root = Path(td) / "fake_pkg"
            src_dir = root / "src"
            src_dir.mkdir(parents=True)
            # Create 15 distinct UTF-8 files of 400-800 bytes across 2 subdirs
            for sub in ("mod_a", "mod_b"):
                d = src_dir / sub
                d.mkdir()
                for i in range(10):
                    # Shared prefix + unique suffix ensures valid UTF-8 and rich block structure
                    body = f"// shared header alpha beta gamma delta {sub}\n" * 8
                    body += f"export function fn_{sub}_{i}(x) {{ return x + {i * 17}; }}\n" * 6
                    (d / f"file_{i:02d}.js").write_text(body, encoding="utf-8")

            spec = {
                "fake_pkg": {
                    "pin": "synthetic@0.0.1",
                    "version": "0.0.1",
                    "subtree": "src",
                    "ext": ".js",
                    "licence": "MIT",
                    "kind": "npm",
                }
            }
            out = sel.select_both_strata(
                {"fake_pkg": root},
                sources_spec=spec,
                verify_versions=False,
                hard_target=2,
                hard_max_per_source=2,
                ord_families_per_source=1,
                bad_hashes=set(),
                bad_texts=set(),
            )
            # Verify strict file disjointness across ALL selected corpora in hard & ordinary strata
            seen_files: set[str] = set()
            for stratum_key in ("hard", "ordinary"):
                for cid, cobj in out[stratum_key]["corpora"].items():
                    for f in cobj["files"]:
                        self.assertNotIn(f["path"], seen_files, f"Duplicate file across strata: {f['path']} in {cid}")
                        seen_files.add(f["path"])
            # Verify zero host/temp paths leaked into JSON
            dumped = json.dumps(out)
            self.assertNotIn(str(root), dumped)
            self.assertNotIn("/Users/", dumped)
            self.assertGreaterEqual(out["ordinary"]["selected_count"], 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
