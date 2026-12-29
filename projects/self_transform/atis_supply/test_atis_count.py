#!/usr/bin/env python3
"""Synthetic unit tests for atis_count.py (no real ATIS data, templates, or DB).

Uses only made-up widget/order SQLite databases and synthetic JSON records.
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

import atis_count as ac


def _make_synthetic_db(path: Path) -> None:
    """Create a small completely synthetic bookstore/widget SQLite database."""
    con = sqlite3.connect(str(path))
    try:
        con.executescript(
            """
            CREATE TABLE item (
                item_id INTEGER PRIMARY KEY,
                name TEXT,
                category TEXT,
                price INTEGER,
                in_stock INTEGER,
                warehouse_id INTEGER
            );
            CREATE TABLE warehouse (
                warehouse_id INTEGER PRIMARY KEY,
                region TEXT,
                express INTEGER
            );
            CREATE TABLE review (
                review_id INTEGER PRIMARY KEY,
                item_id INTEGER,
                stars INTEGER
            );
            INSERT INTO warehouse VALUES (1, 'NORTH', 1);
            INSERT INTO warehouse VALUES (2, 'SOUTH', 0);
            INSERT INTO warehouse VALUES (3, 'WEST', 1);

            INSERT INTO item VALUES (10, 'ALPHA', 'BOOK', 20, 1, 1);
            INSERT INTO item VALUES (11, 'BETA', 'BOOK', 50, 0, 1);
            INSERT INTO item VALUES (12, 'GAMMA', 'TOOL', 30, 1, 2);
            INSERT INTO item VALUES (13, 'DELTA', 'TOOL', 15, 1, 3);
            INSERT INTO item VALUES (14, 'EPSILON', 'BOOK', 10, 1, 3);

            INSERT INTO review VALUES (100, 10, 5);
            INSERT INTO review VALUES (101, 11, 3);
            INSERT INTO review VALUES (102, 12, 4);
            INSERT INTO review VALUES (103, 13, 5);
            INSERT INTO review VALUES (104, 14, 2);
            """
        )
        con.commit()
    finally:
        con.close()


def _write_json(path: Path, data: list[dict]) -> str:
    raw = json.dumps(data, indent=2).encode("utf-8")
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


class TestConventionCanonicalization(unittest.TestCase):
    def test_no_assert_statements_in_source(self) -> None:
        src = Path(ac.__file__).read_text(encoding="utf-8")
        tree = ast.parse(src)
        asserts = [n for n in ast.walk(tree) if isinstance(n, ast.Assert)]
        self.assertEqual(asserts, [], "atis_count.py must not contain assert statements")

    def test_alias_and_join_order_invariance(self) -> None:
        vtypes = {"region0": "region", "cat0": "category"}
        q1 = (
            "SELECT DISTINCT ITEMalias0.item_id "
            "FROM item AS ITEMalias0, warehouse AS WAREHOUSEalias0 "
            "WHERE ITEMalias0.warehouse_id = WAREHOUSEalias0.warehouse_id "
            "AND WAREHOUSEalias0.region = 'region0' "
            "AND ITEMalias0.category = 'cat0' "
            "AND ITEMalias0.in_stock = 1"
        )
        q2 = (
            "SELECT DISTINCT i.item_id "
            "FROM warehouse w INNER JOIN item i ON w.warehouse_id = i.warehouse_id "
            "WHERE 1 = i.in_stock "
            "AND 'cat0' = i.category "
            "AND w.region = 'region0'"
        )
        c1 = ac.extract_conventions(q1, vtypes)
        c2 = ac.extract_conventions(q2, vtypes)
        self.assertEqual(c1, c2)
        self.assertIn("MOD:DISTINCT", c1)
        self.assertIn("PROJ:item.item_id", c1)
        self.assertIn("JOIN:item.warehouse_id=warehouse.warehouse_id", c1)
        self.assertIn("SLOT:warehouse.region=<SLOT:region>", c1)
        self.assertIn("SLOT:item.category=<SLOT:category>", c1)
        self.assertIn("CONST:item.in_stock=1", c1)

    def test_slot_index_collapse_and_flipped_inequality(self) -> None:
        v1 = {"price0": "price"}
        v2 = {"price1": "price"}
        q1 = "SELECT i.item_id FROM item i WHERE i.price < price0"
        q2 = "SELECT ITEMalias3.item_id FROM item AS ITEMalias3 WHERE price1 > ITEMalias3.price"
        self.assertEqual(ac.extract_conventions(q1, v1), ac.extract_conventions(q2, v2))
        self.assertIn("SLOT:item.price<<SLOT:price>", ac.extract_conventions(q1, v1))

    def test_self_join_detected_separately(self) -> None:
        q_self = (
            "SELECT a.item_id FROM item a, item b "
            "WHERE a.warehouse_id = b.warehouse_id AND b.price = 10"
        )
        c = ac.extract_conventions(q_self, {})
        self.assertIn("SELF_JOIN:item.warehouse_id=item.warehouse_id", c)
        self.assertIn("CONST:item.price=10", c)

    def test_nested_subqueries_and_setops(self) -> None:
        q_sub = (
            "SELECT i.item_id FROM item i "
            "WHERE i.price = (SELECT MIN(i2.price) FROM item i2 WHERE i2.in_stock = 1) "
            "AND i.item_id IN (SELECT r.item_id FROM review r WHERE r.stars >= 4)"
        )
        c = ac.extract_conventions(q_sub, {})
        self.assertIn("SUBQ:SCALAR(item.price=MIN(item.price))", c)
        self.assertIn("SUBQ:IN(item.item_id->review.item_id)", c)
        self.assertIn("CONST:item.in_stock=1", c)
        self.assertIn("CONST:review.stars>=4", c)

        q_union = (
            "SELECT i.item_id FROM item i WHERE i.category = 'BOOK' "
            "UNION "
            "SELECT i.item_id FROM item i WHERE i.in_stock = 1"
        )
        cu = ac.extract_conventions(q_union, {})
        self.assertIn("SETOP:UNION", cu)
        self.assertIn("CONST:item.category='book'", cu)
        self.assertIn("CONST:item.in_stock=1", cu)

    def test_count_distinct_distinguished_from_count(self) -> None:
        q1 = "SELECT COUNT(DISTINCT i.warehouse_id) FROM item i"
        q2 = "SELECT COUNT(i.warehouse_id) FROM item i"
        self.assertNotEqual(ac.extract_conventions(q1, {}), ac.extract_conventions(q2, {}))
        self.assertIn("PROJ_AGG:COUNT_DISTINCT(item.warehouse_id)", ac.extract_conventions(q1, {}))
        self.assertIn("PROJ_AGG:COUNT(item.warehouse_id)", ac.extract_conventions(q2, {}))


class TestExecutionAndSlotExtraction(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "synth.sqlite"
        _make_synthetic_db(self.db_path)
        self.con = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True)

    def tearDown(self) -> None:
        self.con.close()
        self._tmp.cleanup()

    def test_set_vs_ordered_limit(self) -> None:
        ok1, r1 = ac.execute_sql_readonly(self.con, "SELECT item_id FROM item WHERE category = 'BOOK' ORDER BY price ASC")
        ok2, r2 = ac.execute_sql_readonly(self.con, "SELECT item_id FROM item WHERE category = 'BOOK' ORDER BY price DESC")
        self.assertTrue(ok1 and ok2)
        self.assertTrue(ac.results_match_set(r1, r2, ordered=False))
        self.assertFalse(ac.results_match_set(r1, r2, ordered=True))

    def test_empty_reference_sensitivity_with_and_without(self) -> None:
        # Official first query returns 0 rows; rival returns 0 rows with wrong conventions
        ref_sql = "SELECT i.item_id FROM item i WHERE i.category = 'BOOK' AND i.price < 5"
        wrong_sql = "SELECT i.item_id FROM item i WHERE i.in_stock = 999"
        ok_r, rows_r = ac.execute_sql_readonly(self.con, ref_sql)
        self.assertTrue(ok_r and rows_r == [])
        eval_items = [{
            "first_ref": (ac.extract_conventions(ref_sql, {}), rows_r, False),
            "variant_refs": [],
        }]
        preds = [(wrong_sql, ac.extract_conventions(wrong_sql, {}), False)]
        sc = ac.score_predictions(preds, eval_items, set(), self.con)
        # Main sensitivity figure excludes empty-ref matches; raw includes; convention-guarded excludes wrong SQL
        self.assertEqual(sc["correct_without_empty_refs"], 0)
        self.assertEqual(sc["misses_without_empty_refs"], 0)
        self.assertEqual(sc["correct_with_empty_refs"], 1)
        self.assertEqual(sc["misses_with_empty_refs"], 0)
        self.assertEqual(sc["correct_with_empty_convention_guarded"], 0)

        # Errored rival SQL must NEVER be treated as an empty answer
        preds_err = [("SELECT FROM BAD SYNTAX", frozenset(), False)]
        sc_err = ac.score_predictions(preds_err, eval_items, set(), self.con)
        self.assertEqual(sc_err["executable_predictions"], 0)
        self.assertEqual(sc_err["correct_with_empty_refs"], 0)
        self.assertEqual(sc_err["misses_with_empty_refs"], 1)

    def test_first_query_official_and_variant_only_side(self) -> None:
        # First query returns BOOK items (10,11,14); variant returns TOOL items (12,13)
        q_first = "SELECT i.item_id FROM item i WHERE i.category = 'BOOK'"
        q_var = "SELECT i.item_id FROM item i WHERE i.category = 'TOOL'"
        _, r0 = ac.execute_sql_readonly(self.con, q_first)
        _, r1 = ac.execute_sql_readonly(self.con, q_var)
        eval_items = [{
            "first_ref": (ac.extract_conventions(q_first, {}), r0, False),
            "variant_refs": [(ac.extract_conventions(q_var, {}), r1, False)],
        }]
        # Rival predicts variant query only -> main score MUST be 0, variant_only_match_side MUST be 1
        preds = [(q_var, ac.extract_conventions(q_var, {}), False)]
        sc = ac.score_predictions(preds, eval_items, set(), self.con)
        self.assertEqual(sc["correct_without_empty_refs"], 0)
        self.assertEqual(sc["correct_with_empty_refs"], 0)
        self.assertEqual(sc["variant_only_match_side"], 1)

    def test_realize_text_and_precision_filtered_left_to_right_lexicon(self) -> None:
        # Templatized text realizes into plain natural language before slot extraction
        real = ac.substitute_text_variables("ship items in r0 to r1", {"r0": "NORTH", "r1": "WEST COAST"})
        self.assertEqual(real, "ship items in NORTH to WEST COAST")

        # "IN" appears as preposition in 4/5 train texts (precision 0.20 < 0.5) -> rejected!
        train_items = [
            {"realized_text": "items in NORTH warehouse", "variables": {"r0": "NORTH"}, "var_types": {"r0": "region"}},
            {"realized_text": "items in WEST COAST warehouse", "variables": {"r0": "WEST COAST"}, "var_types": {"r0": "region"}},
            {"realized_text": "items in SOUTH warehouse", "variables": {"r0": "SOUTH"}, "var_types": {"r0": "region"}},
            {"realized_text": "items in NORTH to WEST COAST", "variables": {"r0": "NORTH", "r1": "WEST COAST"}, "var_types": {"r0": "region", "r1": "region"}},
            {"realized_text": "warehouse state IN", "variables": {"s0": "IN"}, "var_types": {"s0": "state"}},
        ]
        lex = ac.build_train_slot_lexicon(train_items)
        lex_keys = {k for k, _, _ in lex}
        self.assertNotIn("in", lex_keys)
        self.assertIn("north", lex_keys)
        self.assertIn("west coast", lex_keys)

        # Left-to-right text order preserved even when second match is longer than first
        masked, found = ac.extract_slots_train_lexicon(real, lex)
        self.assertEqual(found["region"], ["NORTH", "WEST COAST"])
        self.assertEqual(masked, "ship items in <SLOT:region> to <SLOT:region>")


class TestEndToEndGatesAndIntegrity(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.db_path = self.root / "synth.sqlite"
        _make_synthetic_db(self.db_path)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _base_train_groups(self) -> list[dict]:
        """Four independent train groups using templatized text like ATIS."""
        return [
            {
                "group": 1,
                "sql": ["SELECT DISTINCT i.item_id FROM item i WHERE i.category = 'cat0'"],
                "variables": [{"name": "cat0", "type": "category", "example": "BOOK", "location": "both"}],
                "sentences": [
                    {"question-split": "train", "text": "show category cat0 items", "variables": {"cat0": "BOOK"}},
                    {"question-split": "train", "text": "list category cat0 items", "variables": {"cat0": "TOOL"}},
                    {"question-split": "train", "text": "find all cat0 items", "variables": {"cat0": "BOOK"}},
                ],
            },
            {
                "group": 2,
                "sql": ["SELECT DISTINCT i.item_id FROM item i WHERE i.category = 'cat0' AND i.in_stock = 1"],
                "variables": [{"name": "cat0", "type": "category", "example": "BOOK", "location": "both"}],
                "sentences": [
                    {"question-split": "train", "text": "show available in stock cat0 items", "variables": {"cat0": "BOOK"}},
                    {"question-split": "train", "text": "list available in stock cat0 items", "variables": {"cat0": "TOOL"}},
                    {"question-split": "train", "text": "find available in stock cat0 items", "variables": {"cat0": "BOOK"}},
                ],
            },
            {
                "group": 3,
                "sql": [
                    "SELECT DISTINCT i.item_id FROM item i, warehouse w "
                    "WHERE i.warehouse_id = w.warehouse_id AND w.region = 'reg0'"
                ],
                "variables": [{"name": "reg0", "type": "region", "example": "NORTH", "location": "both"}],
                "sentences": [
                    {"question-split": "train", "text": "items from region reg0", "variables": {"reg0": "NORTH"}},
                    {"question-split": "train", "text": "items from region reg0", "variables": {"reg0": "SOUTH"}},
                    {"question-split": "train", "text": "items from region reg0", "variables": {"reg0": "WEST"}},
                ],
            },
            {
                "group": 4,
                "sql": [
                    "SELECT DISTINCT i.item_id FROM item i, warehouse w "
                    "WHERE i.warehouse_id = w.warehouse_id AND w.region = 'reg0' AND i.in_stock = 1"
                ],
                "variables": [{"name": "reg0", "type": "region", "example": "NORTH", "location": "both"}],
                "sentences": [
                    {"question-split": "train", "text": "available in stock items from region reg0", "variables": {"reg0": "NORTH"}},
                    {"question-split": "train", "text": "available in stock items from region reg0", "variables": {"reg0": "WEST"}},
                    {"question-split": "train", "text": "available in stock items from region reg0", "variables": {"reg0": "SOUTH"}},
                ],
            },
        ]

    def test_gate1_stops_but_gates2_and_3_still_run_and_no_text_leaks(self) -> None:
        train_p = self.root / "train.json"
        dev_p = self.root / "dev.json"
        _write_json(train_p, self._base_train_groups())
        dev_groups = [
            {
                "group": 1,
                "sql": ["SELECT DISTINCT ITEMalias9.item_id FROM item AS ITEMalias9 WHERE ITEMalias9.category = 'cat0'"],
                "variables": [{"name": "cat0", "type": "category", "example": "BOOK", "location": "both"}],
                "sentences": [
                    {"question-split": "dev", "text": "CANARY_SECRET_QUESTION show category cat0 items", "variables": {"cat0": "BOOK"}},
                ],
            }
        ]
        dev_sha = _write_json(dev_p, dev_groups)
        rep = ac.run_atis_supply_count(train_p, dev_p, self.db_path, verify_sha256=False, expected_dev_sha256=dev_sha)
        self.assertEqual(rep["verdict"], "STOP_GATE1_NOVELTY")
        self.assertEqual(rep["gate1"]["gate1_new_combinations_count"], 0)
        # Gate 2 and Gate 3 ALWAYS run in the same script!
        self.assertIsNotNone(rep["gate2"])
        self.assertEqual(rep["gate2"]["nn_template"]["correct_without_empty_refs"], 1)
        self.assertIsNotNone(rep["gate3"])
        # Privacy check: canary text and SQL never leak into output JSON
        dumped = json.dumps(rep)
        self.assertNotIn("CANARY_SECRET_QUESTION", dumped)
        self.assertNotIn("ITEMalias9", dumped)
        self.assertNotIn("SELECT", dumped)

    def test_gate1_passes_and_conv_classifier_assembles_unseen_combination(self) -> None:
        train_p = self.root / "train.json"
        dev_p = self.root / "dev.json"
        _write_json(train_p, self._base_train_groups())
        dev_groups = [
            {
                "group": 50,
                "sql": [
                    "SELECT DISTINCT i.item_id FROM item i, warehouse w "
                    "WHERE i.warehouse_id = w.warehouse_id AND i.category = 'cat0' "
                    "AND w.region = 'reg0' AND i.in_stock = 1"
                ],
                "variables": [
                    {"name": "cat0", "type": "category", "example": "BOOK", "location": "both"},
                    {"name": "reg0", "type": "region", "example": "NORTH", "location": "both"},
                ],
                "sentences": [
                    {
                        "question-split": "dev",
                        "text": "show available in stock category cat0 items from region reg0",
                        "variables": {"cat0": "BOOK", "reg0": "NORTH"},
                    },
                    {
                        "question-split": "dev",
                        "text": "list available in stock category cat0 items from region reg0",
                        "variables": {"cat0": "TOOL", "reg0": "WEST"},
                    },
                ],
            }
        ]
        _write_json(dev_p, dev_groups)
        rep = ac.run_atis_supply_count(train_p, dev_p, self.db_path, verify_sha256=False)
        self.assertTrue(rep["gate1"]["gate1_passed"])
        self.assertEqual(rep["gate1"]["gate1_new_combinations_count"], 2)
        self.assertGreaterEqual(rep["gate2"]["conv_classifier"]["direct_assembled_valid"], 1)
        self.assertIn(rep["gate2"]["chosen_single_rival_on_train"], ("nn_template", "conv_classifier"))
        self.assertTrue(rep["gate3"]["fits_8192_bytes4"])
        self.assertEqual(rep["gate3"]["g4_window_verdict"], "STOP_G4_FITS_IN_WINDOW")

    def test_gate1_rejects_rare_single_group_atom(self) -> None:
        train_p = self.root / "train.json"
        dev_p = self.root / "dev.json"
        train_groups = self._base_train_groups() + [
            {
                "group": 5,
                "sql": ["SELECT DISTINCT i.item_id FROM item i WHERE i.price <= 25"],
                "variables": [],
                "sentences": [
                    {"question-split": "train", "text": "cheap items under 25", "variables": {}},
                ],
            }
        ]
        _write_json(train_p, train_groups)
        dev_groups = [
            {
                "group": 60,
                "sql": ["SELECT DISTINCT i.item_id FROM item i WHERE i.category = 'cat0' AND i.price <= 25"],
                "variables": [{"name": "cat0", "type": "category", "example": "BOOK", "location": "both"}],
                "sentences": [
                    {"question-split": "dev", "text": "cheap cat0 items under 25", "variables": {"cat0": "BOOK"}},
                ],
            }
        ]
        _write_json(dev_p, dev_groups)
        rep = ac.run_atis_supply_count(train_p, dev_p, self.db_path, verify_sha256=False)
        self.assertEqual(rep["gate1"]["dev_unseen_full_convention_set"], 1)
        self.assertEqual(rep["gate1"]["dev_unseen_with_rare_or_new_atom"], 1)
        self.assertEqual(rep["gate1"]["gate1_new_combinations_count"], 0)
        self.assertEqual(rep["verdict"], "STOP_GATE1_NOVELTY")

    def test_fail_closed_sha256_and_split_guards(self) -> None:
        train_p = self.root / "train.json"
        dev_p = self.root / "dev.json"
        _write_json(train_p, self._base_train_groups())
        _write_json(dev_p, self._base_train_groups())

        with self.assertRaises(ValueError):
            ac.run_atis_supply_count(train_p, train_p, self.db_path, verify_sha256=False)

        with self.assertRaises(ValueError):
            ac.run_atis_supply_count(train_p, dev_p, self.db_path, verify_sha256=True)

        dev_groups = [
            {
                "group": 1,
                "sql": ["SELECT DISTINCT i.item_id FROM item i WHERE i.category = 'cat0'"],
                "variables": [{"name": "cat0", "type": "category", "example": "BOOK", "location": "both"}],
                "sentences": [{"question-split": "dev", "text": "cat0 items", "variables": {"cat0": "BOOK"}}],
            }
        ]
        _write_json(dev_p, dev_groups)
        with self.assertRaises(ValueError):
            ac.run_atis_supply_count(train_p, dev_p, self.db_path, verify_sha256=False, expected_dev_sha256="0" * 64)

        with self.assertRaises(ValueError):
            ac.run_atis_supply_count(dev_p, train_p, self.db_path, verify_sha256=False)


if __name__ == "__main__":
    unittest.main()
