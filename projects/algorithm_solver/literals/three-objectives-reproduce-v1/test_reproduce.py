#!/usr/bin/env python3
"""Fast unit tests for `three-objectives-reproduce-v1` standalone replay package."""
from __future__ import annotations

import re
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import reproduce as R  # noqa: E402


class TestThreeObjectivesReproduce(unittest.TestCase):
    def test_checksum_manifest_passes(self) -> None:
        res = subprocess.run(["shasum", "-a", "256", "-c", "SHA256SUMS"], cwd=HERE, capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def test_core_claims_and_scaling_algebra(self) -> None:
        msg1 = R.verify_core_claims()
        self.assertIn("BPE smallest archive", msg1)
        msg2 = R.verify_scaling_algebra()
        self.assertIn("re-derived identically", msg2)

    def test_zero_emojis_in_package(self) -> None:
        pat = re.compile(r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF]")
        for name in ("MANIFEST.md", "reproduce.py", "test_reproduce.py"):
            found = pat.findall((HERE / name).read_text(encoding="utf-8"))
            self.assertEqual(found, [], f"Found emoji in {name}: {found}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
