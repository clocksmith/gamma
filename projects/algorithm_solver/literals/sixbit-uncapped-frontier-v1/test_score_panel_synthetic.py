"""Post-freeze tests. All tokens and measurements are created in memory."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import score_panel as scorer


def fixture():
    groups = {f"synthetic-{i:02d}": [1, 2, 3] for i in range(24)}
    pin = "7" * 64
    arms = {arm: {"yes": pin} for arm in scorer.ARMS}
    for arm in scorer.CERTIFIED:
        arms[arm]["no"] = pin
    manifest = dict(schema="sixbit-uncapped-score-v1", execution_manifest_sha256=pin,
                    referee_key_sha256=pin, groups=groups, arms=arms)
    receipt = dict(schema="sixbit-uncapped-receipt-v1", matched_execution_accepted=True, runs=[])
    for arm in scorer.ARMS:
        for group, budgets in groups.items():
            for budget in budgets:
                row = dict(arm=arm, group=group, budget=budget, status="timeout", accepted=False,
                           elapsed_ms=180_000, verify_ms=0, cpu_ms=2000, peak_rss_bytes=10_000,
                           certificate_bytes=0)
                if arm == scorer.PRIMARY or budget == 3:
                    row.update(status="no" if budget == 1 else "yes", accepted=True,
                               source_binding_accepted=True, checker_sha256=pin,
                               certificate_sha256=pin, instance_sha256=pin, replay_record_sha256=pin,
                               elapsed_ms=10_000 if budget == 1 else 60_000, verify_ms=1000,
                               certificate_bytes=512)
                receipt["runs"].append(row)
    return manifest, receipt


class SyntheticScore(unittest.TestCase):
    def test_bars_type_breakdown_and_inclusive_deadlines(self):
        m, r = fixture()
        report = scorer.score(m, r)
        self.assertTrue(report["claim_passes"])
        self.assertEqual(report["coverage"][scorer.PRIMARY][10], {"yes": 0, "no": 24, "total": 24})
        self.assertEqual(report["coverage"][scorer.PRIMARY][60]["total"], 72)
        self.assertEqual(report["primary_comparisons"]["roundingsat"]["paired_95pct_60s"], [48, 48])
        self.assertEqual(report["pairwise_exclusive_wins"][scorer.PRIMARY]["peel"][60],
                         {"yes": 24, "no": 24})
        self.assertEqual(len(report["best_qualified_comparator"][60]["arms"]), 7)

    def test_partial_evidence(self):
        m, r = fixture()
        m["arms"]["evalmaxsat"].pop("no")
        r["runs"][0].update(elapsed_ms=180001)
        r["runs"][1].update(elapsed_ms=180000)
        r["runs"][2].update(elapsed_ms=60001)
        r["runs"] = [row for row in r["runs"] if row["arm"] != "sixbit_earlier"]
        for status, row in zip(("verification_failure", "memory", "partial_log"),
                               (row for row in r["runs"] if row["arm"] == "peel" and not row["accepted"])):
            row["status"] = status
        r["matched_execution_accepted"] = False
        report = scorer.score(m, r)
        self.assertFalse(report["claim_passes"])
        self.assertEqual(report["terminal_counts"]["sixbit_earlier"]["missing"], 72)
        self.assertEqual(report["coverage"][scorer.PRIMARY][60]["total"], 69)
        self.assertEqual(report["coverage"][scorer.PRIMARY][180]["total"], 71)
        for word in ("verification failure", "missing runs", "missing required qualification", "execution"):
            self.assertTrue(any(word in reason for reason in report["problems"]))
        for status in ("verification_failure", "memory", "partial_log"):
            self.assertEqual(report["terminal_counts"]["peel"][status], 1)

    def test_verdict_gates(self):
        m, r = fixture()
        for change in (dict(checker_sha256="0"*64), dict(source_binding_accepted=False),
                       dict(accepted=False), dict(certificate_sha256=""),
                       dict(peak_rss_bytes=4*1024**3+1), dict(elapsed_ms=-1)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                scorer.score(m, dict(r, runs=[dict(r["runs"][0], **change)]))
        with self.assertRaisesRegex(ValueError, "duplicate run"):
            scorer.score(m, dict(r, runs=r["runs"] + [r["runs"][0]]))
        r["runs"][2]["status"] = "no"
        self.assertTrue(any("contradictory" in e for e in scorer.score(m, r)["problems"]))

    def test_cluster_interval(self):
        # A single decisive repository is absent from many bootstrap samples.
        self.assertEqual(scorer.bootstrap([3]+[0]*23), [0, 9])
        self.assertEqual(scorer.bootstrap([-3]+[0]*23), [-9, 0])

    def test_signed_cli(self):
        m, r = fixture()
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            secret, public, manifest, receipt, signature = [
                directory / n for n in ("secret", "public", "manifest", "receipt", "signature")]
            def openssl(*args):
                subprocess.run(["openssl", *args], capture_output=True, check=True)
            openssl("genrsa", "-out", secret, "2048")
            openssl("rsa", "-in", secret, "-pubout", "-out", public)
            m["referee_key_sha256"] = sha256(public.read_bytes()).hexdigest()
            manifest.write_text(json.dumps(m), encoding="utf-8")
            pin = sha256(manifest.read_bytes()).hexdigest()
            r["manifest_sha256"] = pin
            receipt.write_text(json.dumps(r), encoding="utf-8")
            openssl("dgst", "-sha256", "-sign", secret, "-out", signature, receipt)
            args = [sys.executable, Path(scorer.__file__), manifest, public, receipt, signature,
                    "--manifest-sha256", pin]
            def invoke():
                return subprocess.run(args, capture_output=True, check=False)
            result = invoke()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(json.loads(result.stdout)["claim_passes"])
            receipt.write_bytes(receipt.read_bytes() + b" ")
            self.assertIn(b"signature rejected", invoke().stderr)
            openssl("dgst", "-sha256", "-sign", secret, "-out", signature, receipt)
            manifest.write_bytes(manifest.read_bytes() + b" ")
            self.assertIn(b"manifest pin mismatch", invoke().stderr)
            args[-1] = sha256(manifest.read_bytes()).hexdigest()
            self.assertIn(b"another panel", invoke().stderr)
            public.write_bytes(public.read_bytes() + b" ")
            self.assertIn(b"referee pin mismatch", invoke().stderr)


if __name__ == "__main__":
    unittest.main()
