#!/usr/bin/env python3
"""Synthetic unit tests for make_prompts.py, mark.py, and sql_read.py (zero ATIS data or model load).

Must pass under both `python3 -B` and `python3 -B -O`.
"""
from __future__ import annotations

import ast
import hashlib
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path

import make_prompts as mp
import mark as mk
import test_retention as tr


def _build_many_changed_dev(n_dev: int) -> tuple[list[dict], list[dict]]:
    """Build synthetic train + dev where `n_dev` clean dev questions change prompts after dropping poison."""
    base = tr._synthetic_train_groups()
    train_groups = [
        {
            "group": 1,
            "sql": ["SELECT wid FROM widget WHERE kind = \"kind0\""],
            "variables": [{"name": "kind0", "type": "kind", "example": "GEAR", "location": "both"}],
            "sentences": [
                {"question-split": "train", "text": "list widgets of kind kind0", "variables": {"kind0": "GEAR"}},
                {"question-split": "train", "text": "list widgets of kind kind0", "variables": {"kind0": "BOLT"}},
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
                for i in range(27)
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
                {
                    "question-split": "dev",
                    "text": f"CANARY_{i} list widgets of kind kind0",
                    "variables": {"kind0": "GEAR" if i % 2 == 0 else "BOLT"},
                }
                for i in range(n_dev)
            ],
        }
    ]
    return train_groups, dev_groups


def _write_fake_run(out_dir: Path, run_dir: Path, answer_fn, *, fixed_opening: int = 40, extra_receipt: dict | None = None) -> dict[str, str]:
    """Create a synthetic receipt.json + answers.jsonl matching sql_read.py's exact contract."""
    run_dir.mkdir(parents=False, exist_ok=False)
    key = json.loads((out_dir / "key.json").read_text(encoding="utf-8"))
    q_lines = [json.loads(x) for x in (out_dir / "questions.jsonl").read_text(encoding="utf-8").splitlines()]
    ans_lines: list[str] = []
    for row in q_lines:
        rid = row["id"]
        meta = key["records"][rid]
        ans_text, ended = answer_fn(meta)
        ans_lines.append(
            json.dumps({
                "id": rid,
                "answer": ans_text,
                "ended": ended,
                "answer_tokens": max(1, len(ans_text.split())),
                "prompt_tokens": 100,
                "shared_tokens": fixed_opening,
                "think": {"started": False, "closed": False, "tokens": 0, "room": 0},
                "steps": 10,
                "wall_ns": 1000,
            }) + "\n"
        )
    ans_p = run_dir / "answers.jsonl"
    ans_p.write_text("".join(ans_lines), encoding="utf-8")
    ans_sha = hashlib.sha256(ans_p.read_bytes()).hexdigest()
    q_sha = hashlib.sha256((out_dir / "questions.jsonl").read_bytes()).hexdigest()
    key_sha = hashlib.sha256((out_dir / "key.json").read_bytes()).hexdigest()
    rec = dict(
        mk.EXPECTED_SETTINGS,
        data=q_sha,
        answers=ans_sha,
        fixed_opening=fixed_opening,
        warm_read_once=fixed_opening,
        read_once=fixed_opening,
        read_alone=(100 - fixed_opening) * len(q_lines),
        count=len(q_lines),
        steps=10 * len(q_lines),
        model="fake-model-pin",
        tokenizer="fake-tok-pin",
        threads=6,
        cpu_seconds=1.25,
        peak_bytes=1024,
    )
    if extra_receipt:
        rec.update(extra_receipt)
    rec_p = run_dir / "receipt.json"
    rec_p.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
    rec_sha = hashlib.sha256(rec_p.read_bytes()).hexdigest()
    return {
        "questions_sha256": q_sha,
        "key_sha256": key_sha,
        "receipt_sha256": rec_sha,
        "answers_sha256": ans_sha,
    }


class TestPilotScripts(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.db_path = self.root / "synth.sqlite"
        tr._make_synthetic_db(self.db_path)
        self.mix_seed = self.root / "private_mix_seed.txt"
        self.mix_seed.write_text("secret-host-mix-seed-1\n", encoding="utf-8")
        self.mix_seed_sha = hashlib.sha256(self.mix_seed.read_bytes()).hexdigest()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_no_assert_statements_in_pilot_scripts(self) -> None:
        base = Path(mp.__file__).resolve().parent
        for fname in ("make_prompts.py", "mark.py", "sql_read.py"):
            tree = ast.parse((base / fname).read_text(encoding="utf-8"))
            asserts = [n for n in ast.walk(tree) if isinstance(n, ast.Assert)]
            self.assertEqual(asserts, [], f"{fname} must not contain assert statements")

    def test_practice_two_requests_preflight_and_private_mix_seed(self) -> None:
        train_g, dev_g = _build_many_changed_dev(20)
        tr_p = self.root / "train.json"
        dv_p = self.root / "dev.json"
        tr._write_json(tr_p, train_g)
        dv_sha = tr._write_json(dv_p, dev_g)

        # Practice emits 2 requests (not 4)
        prac_dir = self.root / "prac"
        rep_p = mp.make_practice(tr_p, self.db_path, prac_dir, verify_sha256=False)
        self.assertEqual(rep_p["practice_count"], 2)
        self.assertEqual(rep_p["train_sql0_count"], 50)
        p_rows = [json.loads(x) for x in (prac_dir / "practice.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(p_rows), 2)
        openings = {r["text"].split("Solved examples", 1)[0] for r in p_rows}
        self.assertEqual(len(openings), 1)

        # Preflight emits paired prompts (2 * D_full)
        pre_dir = self.root / "pre"
        rep_pre = mp.make_preflight(tr_p, dv_p, self.db_path, pre_dir, verify_sha256=False, expected_dev_sha256=dv_sha)
        self.assertEqual(rep_pre["preflight_prompts"], 40)
        self.assertTrue((pre_dir / "preflight66.jsonl").is_file())

        # Private mix seed changes prompt order while keeping identical selected draw pairs!
        mix_seed_2 = self.root / "private_mix_seed_2.txt"
        mix_seed_2.write_text("different-secret-mix-seed-2\n", encoding="utf-8")

        out12_a = self.root / "out12_a"
        out12_b = self.root / "out12_b"
        out_rest = self.root / "out_rest"
        out_all = self.root / "out_all"
        r12_a = mp.make_dev_prompts(tr_p, dv_p, self.db_path, out12_a, mode="pilot12", mix_seed_file=self.mix_seed, verify_sha256=False, expected_dev_sha256=dv_sha)
        r12_b = mp.make_dev_prompts(tr_p, dv_p, self.db_path, out12_b, mode="pilot12", mix_seed_file=mix_seed_2, verify_sha256=False, expected_dev_sha256=dv_sha)
        r_rest = mp.make_dev_prompts(tr_p, dv_p, self.db_path, out_rest, mode="rest21", mix_seed_file=self.mix_seed, verify_sha256=False, expected_dev_sha256=dv_sha)
        r_all = mp.make_dev_prompts(tr_p, dv_p, self.db_path, out_all, mode="all33", mix_seed_file=self.mix_seed, verify_sha256=False, expected_dev_sha256=dv_sha)

        self.assertEqual(r12_a["mix_seed_sha256"], self.mix_seed_sha)
        self.assertNotEqual(r12_a["mix_seed_sha256"], r12_b["mix_seed_sha256"])
        # Different private mix seed -> different prompt ordering, SAME drawn clean_index set
        self.assertNotEqual((out12_a / "questions.jsonl").read_bytes(), (out12_b / "questions.jsonl").read_bytes())
        k12_a = json.loads((out12_a / "key.json").read_text(encoding="utf-8"))
        k12_b = json.loads((out12_b / "key.json").read_text(encoding="utf-8"))
        kr = json.loads((out_rest / "key.json").read_text(encoding="utf-8"))
        ka = json.loads((out_all / "key.json").read_text(encoding="utf-8"))
        s12_a = {v["clean_index"] for v in k12_a["records"].values()}
        s12_b = {v["clean_index"] for v in k12_b["records"].values()}
        sr = {v["clean_index"] for v in kr["records"].values()}
        sa = {v["clean_index"] for v in ka["records"].values()}
        self.assertEqual(s12_a, s12_b)
        self.assertTrue(s12_a.isdisjoint(sr))
        self.assertEqual(s12_a | sr, sa)
        # Never leaks secret seed contents or canary strings
        dumped = json.dumps(r12_a)
        self.assertNotIn("secret-host-mix-seed-1", dumped)
        self.assertNotIn("CANARY_", dumped)

    def test_mark_locks_digests_fixed_opening_and_stage_settings(self) -> None:
        train_g, dev_g = _build_many_changed_dev(33)
        tr_p = self.root / "train.json"
        dv_p = self.root / "dev.json"
        tr._write_json(tr_p, train_g)
        tr._write_json(dv_p, dev_g)

        out12 = self.root / "out12"
        out21 = self.root / "out21"
        mp.make_dev_prompts(tr_p, dv_p, self.db_path, out12, mode="pilot12", mix_seed_file=self.mix_seed, verify_sha256=False)
        mp.make_dev_prompts(tr_p, dv_p, self.db_path, out21, mode="rest21", mix_seed_file=self.mix_seed, verify_sha256=False)

        def ans12(meta):
            pid = meta["pair_id"]
            if meta["arm"] == "retained":
                if pid < 4:
                    return f"```sql\n{meta['ref_sql0']};\n```", True
                return "SELECT wid FROM widget WHERE weight > 999", True
            if pid == 0:
                return meta["ref_sql0"], False  # truncated
            if pid == 1:
                return "SELECT FROM BROKEN", True  # sql_error
            if pid == 2:
                return "SELECT wid FROM widget WHERE weight > 999", True
            if pid == 3:
                return meta["ref_sql0"], True
            return "SELECT wid FROM widget WHERE weight > 999", True

        run12 = self.root / "run12"
        d12 = _write_fake_run(out12, run12, ans12, fixed_opening=42)
        m12 = mk.mark_runs(
            out12,
            run12,
            self.db_path,
            expected_fixed_opening=42,
            expected_questions_sha256=d12["questions_sha256"],
            expected_key_sha256=d12["key_sha256"],
            expected_receipt_sha256=d12["receipt_sha256"],
            expected_answers_sha256=d12["answers_sha256"],
            verify_sha256=False,
        )
        self.assertEqual(m12["verdict"], "EARNS_REST21_ONLY")
        self.assertEqual(m12["scores"]["net"], 3)
        self.assertEqual(m12["run"]["fixed_opening"], 42)
        self.assertEqual(m12["run"]["digests"], d12)

        # Wrong fixed_opening or wrong key/receipt/answers digest must fail closed
        with self.assertRaises(ValueError):
            mk.mark_runs(out12, run12, self.db_path, expected_fixed_opening=43, verify_sha256=False)
        with self.assertRaises(ValueError):
            mk.mark_runs(out12, run12, self.db_path, expected_fixed_opening=42, expected_key_sha256="0" * 64, verify_sha256=False)
        with self.assertRaises(ValueError):
            mk.mark_runs(out12, run12, self.db_path, expected_fixed_opening=42, expected_receipt_sha256="0" * 64, verify_sha256=False)

        # Stage 2 with mismatched fixed_opening fails closed
        def ans21(meta):
            if meta["arm"] == "retained" and meta["pair_id"] < 11:
                return meta["ref_sql0"], True
            return "SELECT wid FROM widget WHERE weight > 999", True

        run21_bad = self.root / "run21_bad"
        _write_fake_run(out21, run21_bad, ans21, fixed_opening=41)
        with self.assertRaises(ValueError):
            mk.mark_runs(out21, run21_bad, self.db_path, previous_out_dir=out12, previous_run_dir=run12, verify_sha256=False)

        # Stage 2 with matching fixed_opening & settings -> combined net = 14 -> PASS_ALL33_NET_GE_14
        run21_ok = self.root / "run21_ok"
        d21 = _write_fake_run(out21, run21_ok, ans21, fixed_opening=42)
        m_comb = mk.mark_runs(
            out21,
            run21_ok,
            self.db_path,
            expected_fixed_opening=42,
            expected_questions_sha256=d21["questions_sha256"],
            expected_key_sha256=d21["key_sha256"],
            expected_receipt_sha256=d21["receipt_sha256"],
            expected_answers_sha256=d21["answers_sha256"],
            previous_out_dir=out12,
            previous_run_dir=run12,
            previous_questions_sha256=d12["questions_sha256"],
            previous_key_sha256=d12["key_sha256"],
            previous_receipt_sha256=d12["receipt_sha256"],
            previous_answers_sha256=d12["answers_sha256"],
            verify_sha256=False,
        )
        self.assertEqual(m_comb["verdict"], "PASS_ALL33_NET_GE_14")
        self.assertEqual(m_comb["combined_scores"]["n_pairs"], 33)
        self.assertEqual(m_comb["combined_scores"]["net"], 14)

    def test_mark_handles_non_read_and_malformed_answers_without_crashing(self) -> None:
        train_g, dev_g = _build_many_changed_dev(12)
        tr_p = self.root / "train.json"
        dv_p = self.root / "dev.json"
        tr._write_json(tr_p, train_g)
        tr._write_json(dv_p, dev_g)

        out12 = self.root / "out_odd"
        mp.make_dev_prompts(tr_p, dv_p, self.db_path, out12, mode="pilot12", mix_seed_file=self.mix_seed, verify_sha256=False)

        odd_baseline = {
            0: "PRAGMA table_info(widget)",
            1: "CREATE TABLE evil(x INT)",
            2: "ATTACH DATABASE ':memory:' AS x",
            3: "SELECT wid FROM widget; SELECT wid FROM widget",
            4: "SELECT wid FROM widget\x00",
            5: "Here is the query: SELECT wid FROM widget",
            6: "   ",
        }

        def ans_odd(meta):
            if meta["arm"] == "retained":
                return meta["ref_sql0"], True
            pid = meta["pair_id"]
            if pid in odd_baseline:
                return odd_baseline[pid], True
            return meta["ref_sql0"], True

        run_odd = self.root / "run_odd"
        d_odd = _write_fake_run(out12, run_odd, ans_odd, fixed_opening=40)
        res = mk.mark_runs(out12, run_odd, self.db_path, expected_fixed_opening=40, expected_answers_sha256=d_odd["answers_sha256"], verify_sha256=False)
        b_diag = res["run"]["arm_diagnostics"]["baseline"]
        self.assertEqual(b_diag["not_a_read"], 3)
        self.assertEqual(b_diag["sql_error"], 3)
        self.assertEqual(b_diag["empty_answer"], 1)
        self.assertEqual(b_diag["right"], 5)
        self.assertEqual(res["scores"]["retained_only_right"], 7)

        # Corrupted reference still fails closed
        key_p = out12 / "key.json"
        key_obj = json.loads(key_p.read_text(encoding="utf-8"))
        first_rid = next(iter(key_obj["records"]))
        key_obj["records"][first_rid]["ref_sql0"] = "PRAGMA table_info(widget)"
        key_p.write_text(json.dumps(key_obj), encoding="utf-8")
        with self.assertRaises(RuntimeError):
            mk.mark_runs(out12, run_odd, self.db_path, expected_fixed_opening=40, expected_answers_sha256=d_odd["answers_sha256"], verify_sha256=False)

    def test_sql_read_preflight_and_separate_warm_shelf_logic(self) -> None:
        # Test sql_read.preflight_report and fixed_shelf using lightweight stub modules (no torch/model load)
        stubs = {}
        saved = {}

        class FakeTok:
            def encode(self, text, add_special_tokens=False):
                return types.SimpleNamespace(ids=[ord(c) for c in text])

            def decode(self, ids, skip_special_tokens=False):
                return "".join(chr(i) for i in ids)

        def fake_common(prompts):
            most = min(map(len, prompts)) - 1
            return next((n for n in range(most) if len({p[n] for p in prompts}) > 1), most)

        class FakeShelf:
            created = []

            def __init__(self, ready, group):
                self.group = group
                self.cut = {0: fake_common([p for _, p in ready])}
                self.read_tokens = 0
                FakeShelf.created.append(self)

        fake_shared = types.ModuleType("shared")
        fake_shared.common = fake_common
        fake_shared.Shelf = FakeShelf
        fake_shared.ends = lambda ready, grp: [ready[0]]
        fake_shared.warm = lambda model, shelf, batch: (setattr(shelf, "read_tokens", shelf.cut[0]), 0.0)[1]
        fake_shared.serve = lambda *a, **kw: None

        fake_quick = types.ModuleType("quick")
        fake_quick.text = lambda row, level, shown=(): row["messages"][-1]["content"]
        fake_quick.STOP = "<STOP>"

        fake_common_mod = types.ModuleType("common")
        def _chk(cond, msg):
            if not cond:
                raise ValueError(msg)
        fake_common_mod.check = _chk
        fake_common_mod.clock = lambda: 0
        fake_common_mod.sha = lambda p: "0" * 64
        fake_common_mod.write = lambda p, d: None

        fake_torch = types.ModuleType("torch")
        fake_torch.inference_mode = lambda: (lambda fn: fn)

        for name, mod in [
            ("torch", fake_torch),
            ("tokenizers", types.SimpleNamespace(Tokenizer=object)),
            ("cpu", types.ModuleType("cpu")),
            ("generate", types.ModuleType("generate")),
            ("passes", types.ModuleType("passes")),
            ("quick", fake_quick),
            ("shared", fake_shared),
            ("think", types.SimpleNamespace(THINK="", END="", MODEL="", TEXT="")),
            ("common", fake_common_mod),
            ("cost", types.SimpleNamespace(marks=lambda s, x: s)),
            ("inkling", types.SimpleNamespace(TOKENIZER="0" * 64)),
        ]:
            saved[name] = sys.modules.get(name)
            sys.modules[name] = mod
            stubs[name] = mod

        try:
            import importlib.util
            spec = importlib.util.spec_from_file_location("sql_read_testmod", str(Path(mp.__file__).resolve().parent / "sql_read.py"))
            sr = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(sr)

            tok = FakeTok()
            # 1. Preflight passes when 33 pairs all differ and all <= 3833
            good_rows = []
            for k in range(33):
                good_rows.append({"id": f"pair-{k:02d}-a", "text": f"OPENING::A_{k}"})
                good_rows.append({"id": f"pair-{k:02d}-b", "text": f"OPENING::B_{k}"})
            rep_ok = sr.preflight_report(tok, good_rows)
            self.assertTrue(rep_ok["preflight_passed"])
            self.assertEqual(rep_ok["pairs_differing_in_tokens"], 33)
            self.assertEqual(rep_ok["prompts_exceeding_limit"], 0)
            self.assertEqual(rep_ok["common_opening_tokens"], len("OPENING::"))

            # 2. Preflight fails if one pair is identical in tokens
            bad_same = list(good_rows)
            bad_same[1] = dict(bad_same[0], id="pair-00-b")
            rep_same = sr.preflight_report(tok, bad_same)
            self.assertFalse(rep_same["preflight_passed"])
            self.assertEqual(rep_same["pairs_differing_in_tokens"], 32)

            # 3. Preflight fails if one prompt exceeds 3,833 tokens
            bad_long = list(good_rows)
            bad_long[0] = {"id": "pair-00-a", "text": "OPENING::" + "X" * 3830}
            rep_long = sr.preflight_report(tok, bad_long)
            self.assertFalse(rep_long["preflight_passed"])
            self.assertEqual(rep_long["prompts_exceeding_limit"], 1)

            # 4. fixed_shelf locks cut to explicit opening even if selected subset shares a longer prefix!
            subset = [("r0", [ord(c) for c in "OPENING::EXTRA_A"]), ("r1", [ord(c) for c in "OPENING::EXTRA_B"])]
            sh = sr.fixed_shelf(subset, len("OPENING::"))
            self.assertEqual(sh.cut[0], len("OPENING::"))
            # Mismatched opening fails closed
            with self.assertRaises(ValueError):
                sr.fixed_shelf([("r0", [1, 2, 3, 4]), ("r1", [1, 9, 3, 4])], 2)
        finally:
            for name, prev in saved.items():
                if prev is None:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = prev


if __name__ == "__main__":
    unittest.main()
