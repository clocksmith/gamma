#!/usr/bin/env python3
"""Synthetic unit tests for retention.py (zero ATIS data, templates, or DB).

Uses only made-up widget SQLite databases and synthetic JSON records.
Must pass under both `python3 -B` and `python3 -B -O`.
"""
from __future__ import annotations

import ast
import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

import retention as ret


def _make_synthetic_db(path: Path) -> None:
    con = sqlite3.connect(str(path))
    try:
        con.executescript(
            """
            CREATE TABLE widget (
                wid INTEGER PRIMARY KEY,
                kind TEXT,
                color TEXT,
                weight INTEGER
            );
            INSERT INTO widget VALUES (1, 'GEAR', 'RED', 10);
            INSERT INTO widget VALUES (2, 'GEAR', 'BLUE', 20);
            INSERT INTO widget VALUES (3, 'BOLT', 'RED', 5);
            INSERT INTO widget VALUES (4, 'BOLT', 'GREEN', 15);
            INSERT INTO widget VALUES (5, 'NUT', 'BLUE', 8);
            """
        )
        con.commit()
    finally:
        con.close()


def _write_json(path: Path, data: list[dict]) -> str:
    raw = json.dumps(data, indent=2).encode("utf-8")
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def _synthetic_train_groups() -> list[dict]:
    """Build 30 synthetic train questions across 4 groups (3 verifier questions at 0, 10, 20)."""
    g1_sents = []
    for i in range(10):
        k = "GEAR" if i % 2 == 0 else "BOLT"
        g1_sents.append({
            "question-split": "train",
            "text": "list widgets of kind kind0",
            "variables": {"kind0": k},
        })
    # Group 2: intentionally bad SQL (always wrong on 'show color ...' verifier) mixed with good examples
    g2_sents = []
    for i in range(10):
        c = "RED" if i % 2 == 0 else "BLUE"
        g2_sents.append({
            "question-split": "train",
            "text": "show color color0 widgets",
            "variables": {"color0": c},
        })
    g3_sents = []
    for i in range(10):
        k = "GEAR" if i % 2 == 0 else "NUT"
        g3_sents.append({
            "question-split": "train",
            "text": "heavy widgets of kind kind0",
            "variables": {"kind0": k},
        })
    return [
        {
            "group": 1,
            "sql": ["SELECT wid FROM widget WHERE kind = \"kind0\""],
            "variables": [{"name": "kind0", "type": "kind", "example": "GEAR", "location": "both"}],
            "sentences": g1_sents,
        },
        {
            "group": 2,
            "sql": ["SELECT wid FROM widget WHERE color = \"color0\""],
            "variables": [{"name": "color0", "type": "color", "example": "RED", "location": "both"}],
            "sentences": g2_sents,
        },
        {
            "group": 3,
            "sql": ["SELECT wid FROM widget WHERE kind = \"kind0\" AND weight >= 8"],
            "variables": [{"name": "kind0", "type": "kind", "example": "GEAR", "location": "both"}],
            "sentences": g3_sents,
        },
    ]


class TestRetention(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.db_path = self.root / "synth.sqlite"
        _make_synthetic_db(self.db_path)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_no_assert_statements_in_retention_source(self) -> None:
        src = Path(ret.__file__).read_text(encoding="utf-8")
        tree = ast.parse(src)
        asserts = [n for n in ast.walk(tree) if isinstance(n, ast.Assert)]
        self.assertEqual(asserts, [], "retention.py must not contain assert statements")

    def test_all_four_rankers_and_skip_without_refit(self) -> None:
        rival_mod, _ = ret.load_rival_module()
        all_rows = list(rival_mod.rows(_synthetic_train_groups(), "train"))
        bank = [r for i, r in enumerate(all_rows) if i % 10 != 0]
        _, rankers = ret.build_all_rankers(rival_mod, bank)
        q = "list widgets of kind gear"
        for name in ret.RIVAL_ORDER:
            top3 = rankers[name](q, frozenset())
            self.assertEqual(len(top3), 3)
            self.assertEqual(len(set(top3)), 3)
            # Dropping the first example must shift the next undropped example in without refit
            dropped = frozenset({top3[0]})
            pruned = rankers[name](q, dropped)
            self.assertEqual(len(pruned), 3)
            self.assertNotIn(top3[0], pruned)
            if name in ("nearest3", "bm25"):
                self.assertEqual(pruned[:2], top3[1:])

    def test_diverse3_picks_three_distinct_groups(self) -> None:
        rival_mod, _ = ret.load_rival_module()
        all_rows = list(rival_mod.rows(_synthetic_train_groups(), "train"))
        bank = [r for i, r in enumerate(all_rows) if i % 10 != 0]
        _, rankers = ret.build_all_rankers(rival_mod, bank)
        top3 = rankers["diverse3"]("list widgets of kind gear", frozenset())
        gids = [bank[i][4] for i in top3]
        self.assertEqual(len(set(gids)), 3)

    def test_end_to_end_drop_rule_and_privacy(self) -> None:
        # Place 2 good examples + 1 poison example at the very front of bank so top-1 is good
        # (nearest3 scores 100%) while top-3 always includes the poison example -> >= 2 wrong obs -> dropped!
        base = _synthetic_train_groups()
        # Group 1 sentences: indices 0..19 -> verifier takes 0, 10; bank gets 1..9, 11..19
        # Put 2 good group-1 examples, then poison group-99 example at index 3 (bank idx 2), then rest
        train_groups = [
            {
                "group": 1,
                "sql": ["SELECT wid FROM widget WHERE kind = \"kind0\""],
                "variables": [{"name": "kind0", "type": "kind", "example": "GEAR", "location": "both"}],
                "sentences": [
                    {"question-split": "train", "text": "list widgets of kind kind0", "variables": {"kind0": "GEAR"}},
                    {"question-split": "train", "text": "list widgets of kind kind0", "variables": {"kind0": "BOLT"}},
                    {"question-split": "train", "text": "list widgets of kind kind0", "variables": {"kind0": "GEAR"}},
                ],
            },
            {
                "group": 99,
                "sql": ["SELECT wid FROM widget WHERE color = 'GREEN' AND kind = \"kind0\""],
                "variables": [{"name": "kind0", "type": "kind", "example": "GEAR", "location": "both"}],
                "sentences": [
                    {"question-split": "train", "text": "list widgets of kind kind0", "variables": {"kind0": "GEAR"}},
                ],
            },
            {
                "group": 1,
                "sql": ["SELECT wid FROM widget WHERE kind = \"kind0\""],
                "variables": [{"name": "kind0", "type": "kind", "example": "GEAR", "location": "both"}],
                "sentences": [
                    {"question-split": "train", "text": "list widgets of kind kind0", "variables": {"kind0": "GEAR" if i % 2 == 0 else "BOLT"}}
                    for i in range(26)
                ],
            },
            base[1],
            base[2],
        ]

        dev_groups = [
            {
                "group": 1,
                "sql": ["SELECT wid FROM widget WHERE kind = \"kind0\""],
                "variables": [{"name": "kind0", "type": "kind", "example": "GEAR", "location": "both"}],
                "sentences": [
                    {"question-split": "dev", "text": "CANARY_SECRET list widgets of kind kind0", "variables": {"kind0": "GEAR"}},
                    {"question-split": "dev", "text": "list widgets of kind kind0", "variables": {"kind0": "BOLT"}},
                ],
            }
        ]
        tr_p = self.root / "train.json"
        dv_p = self.root / "dev.json"
        _write_json(tr_p, train_groups)
        dv_sha = _write_json(dv_p, dev_groups)

        rep = ret.run_retention_check(
            tr_p,
            self.db_path,
            dev_json_path=dv_p,
            verify_sha256=False,
            expected_dev_sha256=dv_sha,
        )
        tr_res = rep["train_retention"]
        dv_res = rep["dev_first_look"]
        self.assertEqual(tr_res["chosen_rival"], "nearest3")
        # Poison example is observed >= 2 times with wrong > right -> must be dropped and change both dev prompts!
        self.assertEqual(tr_res["examples_dropped"], 1)
        self.assertEqual(dv_res["dev_clean"], 2)
        self.assertEqual(dv_res["dev_prompts_with_example_seen_ge2"], 2)
        self.assertEqual(dv_res["D_changed_prompts"], 2)
        self.assertEqual(rep["verdict"], "STOP_UNDER_14_CHANGED_PROMPTS")
        # Privacy check: zero canary text or SQL leaked
        dumped = json.dumps(rep)
        self.assertNotIn("CANARY_SECRET", dumped)
        self.assertNotIn("SELECT", dumped)

        # Train-only mode runs Steps 1-3 cleanly with dev_first_look == None
        rep_tr = ret.run_retention_check(tr_p, self.db_path, dev_json_path=None, verify_sha256=False)
        self.assertEqual(rep_tr["verdict"], "TRAIN_ONLY_CHECK")
        self.assertIsNone(rep_tr["dev_first_look"])
        self.assertEqual(rep_tr["train_retention"], tr_res)

    def test_fail_closed_sha256_and_split_guards(self) -> None:
        tr_p = self.root / "train.json"
        dv_p = self.root / "dev.json"
        _write_json(tr_p, _synthetic_train_groups())
        _write_json(dv_p, _synthetic_train_groups())

        # Strict ATIS SHA-256 verification rejects synthetic files
        with self.assertRaises(ValueError):
            ret.run_retention_check(tr_p, self.db_path, dev_json_path=dv_p, verify_sha256=True)

        # Same file passed as train and dev fails closed
        with self.assertRaises(ValueError):
            ret.run_retention_check(tr_p, self.db_path, dev_json_path=tr_p, verify_sha256=False)

        # Wrong dev SHA-256 fails closed
        dev_groups = [{
            "group": 1,
            "sql": ["SELECT wid FROM widget WHERE kind = \"kind0\""],
            "variables": [{"name": "kind0", "type": "kind", "example": "GEAR", "location": "both"}],
            "sentences": [{"question-split": "dev", "text": "list widgets of kind kind0", "variables": {"kind0": "GEAR"}}],
        }]
        _write_json(dv_p, dev_groups)
        with self.assertRaises(ValueError):
            ret.run_retention_check(tr_p, self.db_path, dev_json_path=dv_p, verify_sha256=False, expected_dev_sha256="0" * 64)

        # Swapped train/dev fails closed
        with self.assertRaises(ValueError):
            ret.run_retention_check(dv_p, self.db_path, dev_json_path=tr_p, verify_sha256=False)


if __name__ == "__main__":
    unittest.main()
