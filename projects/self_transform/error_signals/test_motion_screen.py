#!/usr/bin/env python3
"""Synthetic unit tests for motion_screen.py (zero access to real samples.f32 or Gamma files).

Run under both normal Python and optimized mode (`-O`):
    python -B -m unittest -v test_motion_screen.py
    python -B -O -m unittest -v test_motion_screen.py
"""
from __future__ import annotations

import ast
import copy
import json
import sys
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motion_screen as ms  # noqa: E402


def make_synthetic_dataset(
    *,
    seed: int = 7,
    n_jobs: int = 20,
    n_turns: int = 24,
    dim: int = 12,
    n_errors: int = 117,
    plant_motion: bool = False,
    high_raw_margin_ceiling: bool = False,
) -> tuple[list[dict], np.ndarray, np.ndarray]:
    """Generate a deterministic synthetic v16-shaped dataset (480 requests / 960 decisions)."""
    rng = np.random.default_rng(seed)
    n_req = n_jobs * n_turns
    n_dec = 2 * n_req

    # Spread errors evenly across jobs so every job has ~5-6 errors
    wrong = np.zeros(n_dec, dtype=np.bool_)
    per_job_base = n_errors // n_jobs
    rem = n_errors % n_jobs
    job_dec_indices: list[list[int]] = [[] for _ in range(n_jobs)]
    for t in range(n_turns):
        for j in range(n_jobs):
            req_idx = t * n_jobs + j
            job_dec_indices[j].extend([2 * req_idx, 2 * req_idx + 1])
    for j in range(n_jobs):
        cnt = per_job_base + (1 if j < rem else 0)
        chosen_err = rng.choice(job_dec_indices[j], size=cnt, replace=False)
        wrong[chosen_err] = True

    requests: list[dict] = []
    states_3pass = np.empty((n_dec, 3, dim), dtype=np.float32)

    for t in range(n_turns):
        for j in range(n_jobs):
            req_idx = t * n_jobs + j
            job = f"j{j + 1:02d}"
            rid = f"{job}-t{t:02d}"
            text = f"Job {job} turn {t} review item alpha beta gamma {rid}?"
            fields = []
            truth_chars = []
            for k in (0, 1):
                dec_idx = 2 * req_idx + k
                is_err = bool(wrong[dec_idx])
                if high_raw_margin_ceiling:
                    # Raw margin nearly perfect: catches > total_errors - 6
                    mag = float(rng.uniform(0.05, 0.45) if is_err else rng.uniform(1.2, 4.0))
                else:
                    # Moderate raw margin (~75-88 catches at K=240, plenty of headroom)
                    mag = float(rng.uniform(0.10, 1.80) if is_err else rng.uniform(0.55, 3.60))
                sign = 1.0 if rng.random() > 0.5 else -1.0
                no_s = float(rng.normal(0.0, 0.5))
                yes_s = no_s + sign * mag
                chosen = "1" if yes_s > no_s else "0"
                tchar = ("0" if chosen == "1" else "1") if is_err else chosen
                truth_chars.append(tchar)
                fields.append({"chosen": chosen, "scores": [round(no_s, 6), round(yes_s, 6)]})

                # Construct 3 unit-scale states at visits (18, 30, 42)
                base = rng.standard_normal(dim)
                base /= np.linalg.norm(base)
                d1 = rng.standard_normal(dim)
                d1 -= np.dot(d1, base) * base
                d1 /= np.linalg.norm(d1)
                d2 = rng.standard_normal(dim)
                d2 -= np.dot(d2, base) * base
                d2 /= np.linalg.norm(d2)

                if plant_motion:
                    # Strong motion contrast: errors expand pass 2->3 relative to pass 1->2,
                    # while keeping random directions so a linear probe cannot easily mimic m.
                    if is_err:
                        step12, step23 = 0.08, 0.90
                    else:
                        step12, step23 = 0.85, 0.08
                else:
                    step12 = float(rng.uniform(0.15, 0.65))
                    step23 = float(rng.uniform(0.15, 0.65))

                v18 = base
                v30 = base + step12 * d1
                v42 = v30 + step23 * d2
                # Multiply by random positive scales to verify scale-invariance
                scales = rng.uniform(0.5, 5.0, size=(3, 1))
                states_3pass[dec_idx] = (np.stack([v18, v30, v42], axis=0) * scales).astype(np.float32)

            fb_label = "".join(truth_chars) if t < ms.FEEDBACK_TURN_CUTOFF else None
            requests.append({
                "turn": t,
                "job": job,
                "rid": rid,
                "text": text,
                "fields": fields,
                "feedback_label": fb_label,
            })

    return requests, wrong, states_3pass


def build_synthetic_v16_files(root: Path, *, seed: int = 123) -> Path:
    """Create a full-size (500, 2, 6, 2304) synthetic v16 folder + samples.f32 for loader integrity tests."""
    rng = np.random.default_rng(seed)
    (root / "inkling_warp_v16/resident").mkdir(parents=True)
    (root / "inkling_warp_v16/receipts/open/author").mkdir(parents=True)
    (root / "local_selection").mkdir(parents=True)

    chron_code = (
        "def order():\n"
        "    out = []\n"
        "    for turn in range(24):\n"
        "        for j in range(1, 21):\n"
        "            job = f'j{j:02d}'\n"
        "            out.append((turn, job, f'{job}-t{turn:02d}'))\n"
        "    return out\n"
    )
    (root / "inkling_warp_v16/chronology.py").write_text(chron_code, encoding="utf-8")

    # Fast full-shape float32 array with non-zero unit-safe values
    data = np.ones((500, 2, 6, 2304), dtype="<f4")
    # Add light deterministic variation across visits/rows so norms & diffs are non-trivial
    data[:, :, :, :8] = rng.standard_normal((500, 2, 6, 8)).astype("<f4")
    data[480:] = data[320:340]
    samples_path = root / "samples.f32"
    samples_bytes = data.tobytes()
    samples_path.write_bytes(samples_bytes)

    items = []
    grades = []
    events = []
    idx = 0
    for turn in range(24):
        for j in range(1, 21):
            job = f"j{j:02d}"
            rid = f"{job}-t{turn:02d}"
            items.append({"id": rid, "job": job, "text": f"Synthetic request {rid} text."})
            fields = [
                {"chosen": "1", "scores": [-0.5, 0.8]},
                {"chosen": "0", "scores": [0.9, -0.4]},
            ]
            truth_str = "01" if (idx % 8 == 0) else "10"
            row_tag = sha256(data[idx].tobytes()).hexdigest()
            events.append({
                "event": "predicted",
                "i": idx,
                "repeat": False,
                "job": job,
                "offset": idx * ms.EXPECTED_ROW_NBYTES,
                "tag": row_tag,
                "fields": fields,
            })
            events.append({
                "event": "feedback",
                "i": idx,
                "repeat": False,
                "label": truth_str if turn < 16 else None,
            })
            if turn >= 16:
                grades.append({"id": rid, "truth": truth_str})
            idx += 1

    for r in range(20):
        src = 320 + r
        row_i = 480 + r
        src_pred = events[2 * src]
        row_tag = sha256(data[row_i].tobytes()).hexdigest()
        events.append({
            "event": "predicted",
            "i": src,
            "repeat": True,
            "job": src_pred["job"],
            "offset": row_i * ms.EXPECTED_ROW_NBYTES,
            "tag": row_tag,
            "fields": src_pred["fields"],
        })
        events.append({"event": "feedback", "i": src, "repeat": True, "label": None})

    events_bytes = ("\n".join(json.dumps(e) for e in events) + "\n").encode("utf-8")
    checks_text = (
        f"{sha256(events_bytes).hexdigest()}  events.jsonl\n"
        f"{sha256(samples_bytes).hexdigest()}  samples.f32\n"
    )
    with ZipFile(root / "inkling_warp_v16/resident/direct-history.zip", "w") as zf:
        zf.writestr("events.jsonl", events_bytes)
        zf.writestr("checks.sha256", checks_text)
    (root / "inkling_warp_v16/receipts/open/author/items.json").write_text(json.dumps(items), encoding="utf-8")
    (root / "local_selection/grades.jsonl").write_text(
        "\n".join(json.dumps(g) for g in grades) + "\n", encoding="utf-8"
    )
    return samples_path


class TestMotionScreen(unittest.TestCase):
    def test_no_assert_statements_in_motion_screen(self) -> None:
        src = (Path(__file__).resolve().parent / "motion_screen.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        asserts = [node.lineno for node in ast.walk(tree) if isinstance(node, ast.Assert)]
        self.assertEqual(asserts, [], f"motion_screen.py must not use assert statements (found lines {asserts})")

    def test_planted_motion_signal_passes_primary_and_ljo(self) -> None:
        requests, wrong, states = make_synthetic_dataset(seed=11, plant_motion=True)
        res = ms.run_screen(requests, wrong, states, verify_v16_counts=False)
        self.assertEqual(res["status"], "PASS_EARNS_FRESH_DESIGN")
        self.assertTrue(res["candidate_evaluated"])
        self.assertGreaterEqual(res["primary_lead_k25"], 6)
        self.assertTrue(res["primary_pass"])
        self.assertTrue(res["ljo_all_jobs_positive"])
        self.assertGreater(res["ljo_min_lead_vs_best_drop_rival"], 0)
        self.assertEqual(len(res["ljo_drop_check"]), 20)

    def test_shuffled_noise_motion_fails_cleanly(self) -> None:
        requests, wrong, states = make_synthetic_dataset(seed=22, plant_motion=False)
        res = ms.run_screen(requests, wrong, states, verify_v16_counts=False)
        self.assertEqual(res["status"], "FAIL_RETIRED")
        self.assertTrue(res["candidate_evaluated"])
        self.assertLess(res["primary_lead_k25"], 6)
        self.assertFalse(res["primary_pass"])

    def test_pretest_ceiling_gate_short_circuits_before_candidate(self) -> None:
        requests, wrong, states = make_synthetic_dataset(
            seed=33, plant_motion=True, high_raw_margin_ceiling=True
        )
        candidate_called = [0]

        def fail_if_called() -> None:
            candidate_called[0] += 1
            raise AssertionError("candidate must not be evaluated when pre-test ceiling gate stops")

        res = ms.run_screen(
            requests, wrong, states, verify_v16_counts=False, on_candidate_start=fail_if_called
        )
        self.assertEqual(res["status"], "STOP_CEILING_BEFORE_TEST")
        self.assertFalse(res["candidate_evaluated"])
        self.assertEqual(candidate_called[0], 0)
        self.assertGreater(res["best_rival"]["catches_k25"], res["ceiling_stop_threshold"])
        self.assertIsNone(res["overlap_k25"])
        self.assertIsNone(res["ljo_drop_check"])
        self.assertNotIn("ordinary_plus_motion", res["methods"])

    def test_zero_leakage_prior_feedback_cutoff_and_no_late_grades(self) -> None:
        requests, _, _ = make_synthetic_dataset(seed=44)
        ord_base, plain_base, _ = ms.build_ordinary_numeric_features(requests)

        # (a) Mutate feedback labels ONLY for turns >= 8 (< 16); turns <= 8 must be bit-for-bit identical!
        req_mut = copy.deepcopy(requests)
        for r in req_mut:
            if 8 <= r["turn"] < 16:
                lbl = r["feedback_label"]
                r["feedback_label"] = "".join("1" if c == "0" else "0" for c in lbl)
        ord_mut, plain_mut, _ = ms.build_ordinary_numeric_features(req_mut)

        for idx, r in enumerate(requests):
            rows = slice(2 * idx, 2 * idx + 2)
            if r["turn"] <= 8:
                np.testing.assert_array_equal(ord_base[rows], ord_mut[rows])
            np.testing.assert_array_equal(plain_base[rows], plain_mut[rows])
        # Verify turns > 8 actually changed (proving prior feedback features are active)
        late_rows = [2 * i for i, r in enumerate(requests) if r["turn"] > 8]
        self.assertFalse(np.array_equal(ord_base[late_rows], ord_mut[late_rows]))

        # (b) Both fields of the same request share identical pre-request feedback count & err_any
        # Columns: own(6) + partner(5) + turn(3) + prior[n_fb=14, err_field=15, err_rate=16, err_any=17, ...]
        for idx in range(len(requests)):
            r0, r1 = ord_base[2 * idx], ord_base[2 * idx + 1]
            self.assertEqual(r0[14], r1[14])  # n_fb
            self.assertEqual(r0[17], r1[17])  # err_any
            self.assertEqual(r0[22], r1[22])  # last_err_any
            # For turn >= 16, n_fb must saturate at 16 (never uses turns 16..23 grades)
            if requests[idx]["turn"] >= 16:
                self.assertEqual(r0[14], 16.0)

        # (c) Providing a feedback_label at turn 16 (or omitting at turn 15) must fail closed
        req_bad_late = copy.deepcopy(requests)
        for r in req_bad_late:
            if r["turn"] == 16:
                r["feedback_label"] = "10"
                break
        with self.assertRaises(ValueError):
            ms.build_ordinary_numeric_features(req_bad_late)

        req_bad_early = copy.deepcopy(requests)
        for r in req_bad_early:
            if r["turn"] == 15:
                r["feedback_label"] = None
                break
        with self.assertRaises(ValueError):
            ms.build_ordinary_numeric_features(req_bad_early)

    def test_zero_leakage_nested_cv_tfidf_svd_and_probe_centering(self) -> None:
        requests, wrong, states = make_synthetic_dataset(seed=55, n_jobs=6, n_turns=24, dim=10, n_errors=36)
        ord_num, plain_conf, texts = ms.build_ordinary_numeric_features(requests)
        jobs = np.array([r["job"] for r in requests for _ in (0, 1)])
        motion = ms.compute_motion_scalar(states)
        vote = np.where(plain_conf[:, 3] > 0.0, 1.0, -1.0)[:, None]

        # Base OOF scores
        s_ord_0 = ms.nested_cv_ordinary(ord_num, texts, wrong, jobs, motion=None, outer_folds=6, inner_folds=5)
        s_cand_0 = ms.nested_cv_ordinary(ord_num, texts, wrong, jobs, motion=motion, outer_folds=6, inner_folds=5)
        s_probe_0 = ms.nested_cv_three_pass_probe_conf(
            states, plain_conf, vote, wrong, jobs, outer_folds=6, inner_folds=5
        )

        # (a) Flip ALL labels in held-out job j01: j01's own OOF scores MUST be bit-for-bit identical
        j01_mask = jobs == "j01"
        wrong_mut = wrong.copy()
        wrong_mut[j01_mask] = ~wrong_mut[j01_mask]
        s_ord_lbl = ms.nested_cv_ordinary(ord_num, texts, wrong_mut, jobs, motion=None, outer_folds=6, inner_folds=5)
        s_cand_lbl = ms.nested_cv_ordinary(ord_num, texts, wrong_mut, jobs, motion=motion, outer_folds=6, inner_folds=5)
        s_probe_lbl = ms.nested_cv_three_pass_probe_conf(
            states, plain_conf, vote, wrong_mut, jobs, outer_folds=6, inner_folds=5
        )
        np.testing.assert_array_equal(s_ord_0[j01_mask], s_ord_lbl[j01_mask])
        np.testing.assert_array_equal(s_cand_0[j01_mask], s_cand_lbl[j01_mask])
        np.testing.assert_array_equal(s_probe_0[j01_mask], s_probe_lbl[j01_mask])

        # (b) Mutate row 0 of held-out job j01 (text, numeric, states, motion):
        # Under strictly fold-local TF-IDF, TruncatedSVD, StandardScaler, and probe mean-centering,
        # ALL OTHER rows (rows 1..47) of held-out job j01 MUST remain bit-for-bit identical!
        j01_idx = np.flatnonzero(j01_mask)
        first_row, rest_rows = j01_idx[0], j01_idx[1:]
        ord_mut = ord_num.copy()
        ord_mut[first_row] = ord_mut[first_row] + 100.0
        texts_mut = list(texts)
        texts_mut[first_row] = "completely unique outlier tokens xyzzy quux corge grault " * 20
        states_mut = states.copy()
        states_mut[first_row] = -states_mut[first_row] * 17.0
        motion_mut = ms.compute_motion_scalar(states_mut)

        s_ord_row = ms.nested_cv_ordinary(ord_mut, texts_mut, wrong, jobs, motion=None, outer_folds=6, inner_folds=5)
        s_cand_row = ms.nested_cv_ordinary(
            ord_mut, texts_mut, wrong, jobs, motion=motion_mut, outer_folds=6, inner_folds=5
        )
        s_probe_row = ms.nested_cv_three_pass_probe_conf(
            states_mut, plain_conf, vote, wrong, jobs, outer_folds=6, inner_folds=5
        )
        np.testing.assert_array_equal(s_ord_0[rest_rows], s_ord_row[rest_rows])
        np.testing.assert_array_equal(s_cand_0[rest_rows], s_cand_row[rest_rows])
        np.testing.assert_array_equal(s_probe_0[rest_rows], s_probe_row[rest_rows])

    def test_single_field_motion_scalar_isolation_and_math(self) -> None:
        # Exact analytical values & scale invariance
        e0 = np.array([1.0, 0.0, 0.0, 0.0])
        e1 = np.array([0.0, 1.0, 0.0, 0.0])
        s = np.stack([
            np.stack([e0, e1, e0], axis=0),               # d12 == d23 == sqrt(2) -> m == 0.0
            np.stack([3.0 * e0, 7.0 * e1, 2.0 * e0], 0),  # scale invariant -> m == 0.0
        ], axis=0)
        m = ms.compute_motion_scalar(s)
        np.testing.assert_allclose(m, [0.0, 0.0], atol=1e-12)

        # Mutating partner field (row 1) does not change field 0's motion scalar
        s2 = s.copy()
        s2[1, 2] = np.array([0.0, 0.0, 5.0, 0.0])
        m2 = ms.compute_motion_scalar(s2)
        self.assertEqual(m[0], m2[0])

    def test_ljo228_recomputes_strongest_rival_per_dropped_job(self) -> None:
        """Exact 1B rival-reversal case:
        Overall K=240: raw=97, ordinary=96, probe=90, motion=103 (+6 vs global best raw).
        Drop j01 K=228: raw=87, ordinary=96, probe=85, motion=94 -> MUST FAIL because 94 <= max(87, 96, 85)!
        """
        n_jobs, per_job = 20, 48
        n = n_jobs * per_job
        jobs = np.array([f"j{j + 1:02d}" for j in range(n_jobs) for _ in range(per_job)])
        wrong = np.zeros(n, dtype=np.bool_)
        # Put 10 errors in j01, and 107 errors across j02..j20 (total 117)
        wrong[:10] = True
        rem_err_slots = []
        for j in range(1, n_jobs):
            base = j * per_job
            cnt = 6 if j <= 12 else 5  # 12*6 + 7*5 = 72 + 35 = 107
            rem_err_slots.extend(range(base, base + cnt))
        wrong[rem_err_slots] = True
        self.assertEqual(int(wrong.sum()), 117)

        def make_scores(j01_err_hits: int, other_err_hits: int, j01_fp: int, other_fp: int) -> np.ndarray:
            sc = np.zeros(n, dtype=np.float64)
            # Mark selected errors high (+10.0) and selected non-errors moderately high (+5.0)
            j01_errs = np.flatnonzero(wrong & (jobs == "j01"))
            oth_errs = np.flatnonzero(wrong & (jobs != "j01"))
            j01_ok = np.flatnonzero(~wrong & (jobs == "j01"))
            oth_ok = np.flatnonzero(~wrong & (jobs != "j01"))
            sc[j01_errs[:j01_err_hits]] = 10.0
            sc[oth_errs[:other_err_hits]] = 10.0
            sc[j01_ok[:j01_fp]] = 5.0
            sc[oth_ok[:other_fp]] = 5.0
            return sc

        # Ensure exact top-240 overall AND exact top-228 when j01 is dropped:
        # For each method, put exactly 12 high-scoring items inside j01 and 228 inside j02..j20
        # so total high items = 240 overall and 228 on drop-j01!
        raw_sc = make_scores(j01_err_hits=10, other_err_hits=87, j01_fp=2, other_fp=228 - 87)
        ord_sc = make_scores(j01_err_hits=0, other_err_hits=96, j01_fp=12, other_fp=228 - 96)
        prb_sc = make_scores(j01_err_hits=5, other_err_hits=85, j01_fp=7, other_fp=228 - 85)
        mot_sc = make_scores(j01_err_hits=9, other_err_hits=94, j01_fp=3, other_fp=228 - 94)

        res = ms.evaluate_verdict(
            {"raw_margin": raw_sc, "ordinary": ord_sc, "three_pass_probe_conf": prb_sc},
            mot_sc,
            wrong,
            jobs,
        )
        self.assertEqual(res["best_rival"]["name"], "raw_margin")
        self.assertEqual(res["best_rival"]["catches_k25"], 97)
        self.assertEqual(res["candidate_k25"], 103)
        self.assertEqual(res["primary_lead_k25"], 6)
        self.assertTrue(res["primary_pass"])
        # On drop j01: raw=87, ordinary=96, probe=85, cand=94 -> lead vs best_drop_rival = -2 <= 0!
        j01_info = res["ljo_drop_check"]["j01"]
        self.assertEqual(j01_info["k_drop"], 228)
        self.assertEqual(j01_info["candidate_catches"], 94)
        self.assertEqual(j01_info["rival_catches"]["raw_margin"], 87)
        self.assertEqual(j01_info["rival_catches"]["ordinary"], 96)
        self.assertEqual(j01_info["best_rival_drop_catches"], 96)
        self.assertEqual(j01_info["lead_vs_best_drop_rival"], -2)
        self.assertFalse(res["ljo_all_jobs_positive"])
        self.assertEqual(res["status"], "FAIL_RETIRED")

    def test_single_job_fragile_spike_fails_ljo228(self) -> None:
        n_jobs, per_job = 20, 48
        n = n_jobs * per_job
        jobs = np.array([f"j{j + 1:02d}" for j in range(n_jobs) for _ in range(per_job)])
        wrong = np.zeros(n, dtype=np.bool_)
        wrong[:10] = True
        for j in range(1, n_jobs):
            base = j * per_job
            cnt = 6 if j <= 12 else 5
            wrong[base : base + cnt] = True

        def make_scores(j01_e: int, oth_e: int) -> np.ndarray:
            sc = np.zeros(n, dtype=np.float64)
            j01_errs = np.flatnonzero(wrong & (jobs == "j01"))
            oth_errs = np.flatnonzero(wrong & (jobs != "j01"))
            j01_ok = np.flatnonzero(~wrong & (jobs == "j01"))
            oth_ok = np.flatnonzero(~wrong & (jobs != "j01"))
            sc[j01_errs[:j01_e]] = 10.0
            sc[oth_errs[:oth_e]] = 10.0
            sc[j01_ok[: 12 - j01_e]] = 5.0
            sc[oth_ok[: 228 - oth_e]] = 5.0
            return sc

        # Rivals all get (1 in j01, 90 in others = 91); candidate gets (10 in j01, 89 in others = 99, +8 overall!)
        rival_sc = make_scores(1, 90)
        cand_sc = make_scores(10, 89)
        res = ms.evaluate_verdict(
            {"raw_margin": rival_sc, "ordinary": rival_sc, "three_pass_probe_conf": rival_sc},
            cand_sc,
            wrong,
            jobs,
        )
        self.assertTrue(res["primary_pass"])
        self.assertEqual(res["primary_lead_k25"], 8)
        self.assertEqual(res["ljo_drop_check"]["j01"]["lead_vs_best_drop_rival"], -1)
        self.assertFalse(res["ljo_all_jobs_positive"])
        self.assertEqual(res["status"], "FAIL_RETIRED")

    def test_deterministic_tie_breaking_and_overlap_identities(self) -> None:
        # Stable tie-breaking by order
        ties = np.array([1.0, 1.0, 1.0, 0.5, 0.5])
        mask = ms.top_k_mask(ties, 2)
        np.testing.assert_array_equal(mask, [True, True, False, False, False])

        # Rival tie-break: same catches and same AUC -> ordinary > three_pass_probe_conf > raw_margin
        y = np.array([True, True, False, False, True, False, False, False])
        sc = np.array([0.9, 0.8, 0.1, 0.2, 0.7, 0.3, 0.4, 0.5])
        best_name, _, _ = ms.select_best_rival(
            {"raw_margin": sc, "three_pass_probe_conf": sc, "ordinary": sc}, y, k25=2
        )
        self.assertEqual(best_name, "ordinary")

        # Overlap identities
        sc_a = np.array([0.95, 0.10, 0.90, 0.20, 0.85, 0.30, 0.40, 0.50])
        sc_b = np.array([0.10, 0.95, 0.90, 0.20, 0.85, 0.30, 0.40, 0.50])
        ov = ms.overlap_stats(sc_a, sc_b, y, k=3)
        self.assertEqual(ov["O_set"], 2)
        self.assertEqual(ov["O_err"], 1)
        self.assertEqual(ov["unique_new_catches"], 1)
        self.assertEqual(ov["unique_lost_catches"], 1)
        self.assertEqual(ov["net_lead"], 0)

    def test_fail_closed_integrity_checks(self) -> None:
        # Zero-norm and NaN/Inf fail closed in compute_motion_scalar
        good = np.ones((4, 3, 6), dtype=np.float32)
        bad_zero = good.copy()
        bad_zero[1, 2, :] = 0.0
        with self.assertRaises(ValueError):
            ms.compute_motion_scalar(bad_zero)

        bad_nan = good.copy()
        bad_nan[0, 1, 2] = np.nan
        with self.assertRaises(ValueError):
            ms.compute_motion_scalar(bad_nan)

        bad_inf = good.copy()
        bad_inf[2, 0, 0] = np.inf
        with self.assertRaises(ValueError):
            ms.compute_motion_scalar(bad_inf)

        # Full v16 loader checks on synthetic (500, 2, 6, 2304) fixture
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            samples_path = build_synthetic_v16_files(root)

            # Clean load succeeds
            reqs, wrong, st3, digests = ms.load_v16_dataset(root, samples_path)
            self.assertEqual(len(reqs), 480)
            self.assertEqual(wrong.shape, (960,))
            self.assertEqual(st3.shape, (960, 3, 2304))
            self.assertEqual(len(digests), 5)

            # verify_v16_counts=True fails closed when synthetic counts != (960, 20, 117, 97)
            with self.assertRaises(ValueError):
                ms.run_screen(reqs, wrong, st3[:, :, :4], verify_v16_counts=True)

            # 1. Corrupted samples.f32 byte -> SHA-256 mismatch
            raw = bytearray(samples_path.read_bytes())
            raw[0] ^= 0xFF
            bad_samples = root / "bad_samples.f32"
            bad_samples.write_bytes(bytes(raw))
            with self.assertRaises(ValueError):
                ms.load_v16_dataset(root, bad_samples)

            # 2. Truncated samples.f32 -> byte length mismatch
            trunc_samples = root / "trunc_samples.f32"
            trunc_samples.write_bytes(bytes(raw[:-4]))
            with self.assertRaises(ValueError):
                ms.load_v16_dataset(root, trunc_samples)

            # 3. Corrupted events.jsonl SHA-256 in checks.sha256
            zip_path = root / "inkling_warp_v16/resident/direct-history.zip"
            orig_zip_bytes = zip_path.read_bytes()
            try:
                with ZipFile(zip_path) as zf:
                    ev_bytes = zf.read("events.jsonl")
                    chk_txt = zf.read("checks.sha256").decode("utf-8")
                with ZipFile(zip_path, "w") as zf:
                    zf.writestr("events.jsonl", ev_bytes)
                    zf.writestr("checks.sha256", chk_txt.replace("events.jsonl", "wrong.jsonl"))
                with self.assertRaises(ValueError):
                    ms.load_v16_dataset(root, samples_path)

                # 4. Corrupted per-row tag (with valid checks.sha256!)
                evs = [json.loads(line) for line in ev_bytes.decode("utf-8").splitlines()]
                evs_bad_tag = copy.deepcopy(evs)
                evs_bad_tag[0]["tag"] = "0" * 64
                eb = ("\n".join(json.dumps(e) for e in evs_bad_tag) + "\n").encode("utf-8")
                with ZipFile(zip_path, "w") as zf:
                    zf.writestr("events.jsonl", eb)
                    zf.writestr(
                        "checks.sha256",
                        f"{sha256(eb).hexdigest()}  events.jsonl\n{digests['samples_f32_sha256']}  samples.f32\n",
                    )
                with self.assertRaises(ValueError):
                    ms.load_v16_dataset(root, samples_path)

                # 5. Corrupted per-row offset
                evs_bad_off = copy.deepcopy(evs)
                evs_bad_off[2]["offset"] = 999
                eb = ("\n".join(json.dumps(e) for e in evs_bad_off) + "\n").encode("utf-8")
                with ZipFile(zip_path, "w") as zf:
                    zf.writestr("events.jsonl", eb)
                    zf.writestr(
                        "checks.sha256",
                        f"{sha256(eb).hexdigest()}  events.jsonl\n{digests['samples_f32_sha256']}  samples.f32\n",
                    )
                with self.assertRaises(ValueError):
                    ms.load_v16_dataset(root, samples_path)

                # 6. Corrupted (i, repeat) on repeat row 480
                evs_bad_seq = copy.deepcopy(evs)
                evs_bad_seq[2 * 480]["repeat"] = False
                eb = ("\n".join(json.dumps(e) for e in evs_bad_seq) + "\n").encode("utf-8")
                with ZipFile(zip_path, "w") as zf:
                    zf.writestr("events.jsonl", eb)
                    zf.writestr(
                        "checks.sha256",
                        f"{sha256(eb).hexdigest()}  events.jsonl\n{digests['samples_f32_sha256']}  samples.f32\n",
                    )
                with self.assertRaises(ValueError):
                    ms.load_v16_dataset(root, samples_path)
            finally:
                zip_path.write_bytes(orig_zip_bytes)

            # 7. Missing truth grade for turn >= 16 fails closed
            grades_path = root / "local_selection/grades.jsonl"
            orig_grades = grades_path.read_text(encoding="utf-8")
            try:
                grades_path.write_text("\n".join(orig_grades.splitlines()[1:]) + "\n", encoding="utf-8")
                with self.assertRaises(ValueError):
                    ms.load_v16_dataset(root, samples_path)
            finally:
                grades_path.write_text(orig_grades, encoding="utf-8")

    def test_report_is_aggregates_only(self) -> None:
        requests, wrong, states = make_synthetic_dataset(seed=66, n_jobs=6, n_turns=24, dim=8, n_errors=36)
        res = ms.run_screen(requests, wrong, states, outer_folds=6, inner_folds=5, verify_v16_counts=False)
        payload = json.dumps(res, sort_keys=True)
        # No raw texts or state vectors in report
        self.assertNotIn("alpha beta gamma", payload)
        self.assertLess(len(payload), 25_000)

    def test_verify_v16_counts_exact_gate(self) -> None:
        requests, wrong, states = make_synthetic_dataset(seed=77, n_jobs=20, n_turns=24, dim=6, n_errors=117)
        # Adjust scores deterministically so raw_margin catches EXACTLY 97 of the 117 errors at K=240
        err_idx = np.flatnonzero(wrong)
        ok_idx = np.flatnonzero(~wrong)
        top_errs = set(err_idx[:97].tolist())
        top_ok = set(ok_idx[: 240 - 97].tolist())
        for req_i, req in enumerate(requests):
            for k in (0, 1):
                dec_i = 2 * req_i + k
                chosen = req["fields"][k]["chosen"]
                mag = 0.2 if (dec_i in top_errs or dec_i in top_ok) else 2.5
                scores = [0.0, mag] if chosen == "1" else [mag, 0.0]
                req["fields"][k]["scores"] = scores
        # Exact (960, 20, 117, 97) passes the gate
        res = ms.run_screen(requests, wrong, states, verify_v16_counts=True)
        self.assertEqual(res["n_decisions"], 960)
        self.assertEqual(res["n_jobs"], 20)
        self.assertEqual(res["total_errors"], 117)
        self.assertEqual(res["methods"]["raw_margin"]["by_share"]["25%"]["catches"], 97)

        # Off-by-one error count fails closed
        wrong_bad = wrong.copy()
        wrong_bad[ok_idx[-1]] = True
        with self.assertRaises(ValueError):
            ms.run_screen(requests, wrong_bad, states, verify_v16_counts=True)


if __name__ == "__main__":
    unittest.main()
