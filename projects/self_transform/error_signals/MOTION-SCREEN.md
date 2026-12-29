# Preregistered Development Screen: Recurrent-Pass Residual Motion (G1)

**North-star link:** [G1: Self-awareness](../GOALS.md#g1-self-awareness) -- detecting Inkling's own errors under a fixed review budget using internal states rather than extra model calls.
**Headroom check:** On the v16 open consultation recording (`960` two-option decisions across `20` jobs, `117` total errors), `raw_margin` catches `97 / 117` errors at `K = 240` (`25%` review share), leaving `20` missed errors (`<= 20` total headroom). If the strongest rival beats `111 / 117` (`total_errors - 6`) at `K = 240`, this screen stops before fitting or scoring the candidate (`STOP_CEILING_BEFORE_TEST`), because a `+6` catch lead is mathematically impossible.

## 1. Scope and Anti-Overclaiming Rule

This is a **preregistered development screen ONLY** on the already-seen open v16 consultation recording (`inkling_warp_v16` + private `samples.f32`, zero model runs, zero network access).

- **PASS (`PASS_EARNS_FRESH_DESIGN`)** does **not** prove G1. It earns **only** the right to design a fresh, preregistered confirmatory test on unscreened data.
- **FAIL (`FAIL_RETIRED`)** or **Pre-test ceiling stop (`STOP_CEILING_BEFORE_TEST`)** retires this single-scalar recurrent-pass motion test with **zero tuning, zero alternate scalar formulas, and zero second look**.
- Plan and code ([motion_screen.py](motion_screen.py), [test_motion_screen.py](test_motion_screen.py)) are frozen and published before running once on real `samples.f32`.

## 2. Frozen Candidate Signal (Single Scalar, Single Field Only)

Each non-repeat request `i in {0, ..., 479}` has two binary decisions `k in {0, 1}` and six saved hidden states in visit order `[6, 18, 30, 42, 48, final]` (`samples.f32` shape `(500, 2, 6, 2304)`, little-endian `float32`, `55,296,000` bytes; the 20 trailing repeat rows `480..499` are verified for integrity and excluded from evaluation).

The three looped recurrent passes end at visits `18, 30, 42` (indices `1, 2, 3`). For each decision `(i, k)`, let:

```text
u_v = h_v / ||h_v||_2    for v in {18, 30, 42}
m_{i,k} = log((||u_42 - u_30||_2 + 1e-6) / (||u_30 - u_18||_2 + 1e-6))
```

- **Fail-closed norm check:** Any NaN, Inf, or zero `L2` norm raises `ValueError` via `require()`.
- **Single-field only:** `ordinary_plus_motion` adds **only** the single scalar `m_{i,k}` for decision `(i, k)`. Partner-field motion `m_{i,1-k}`, cross-field differences, nonlinear transforms, and extra pass ratios are strictly excluded.

## 3. Decision-Time Boundary and Zero-Leakage Contract

- **Decision time:** Strictly **after** both field predictions (`k = 0, 1`) for request `i` are produced and **before** feedback for request `i` arrives.
- **Strict prior-feedback cutoff (`s < min(t, 16)`):** Same-job prior feedback features use **only** earlier turns `s < min(t, 16)` with non-null `feedback.label` in `direct-history.zip/events.jsonl`.
  - Evaluation-only grades in `local_selection/grades.jsonl` (turns `16..23`) are **never** used as input features for any request (they are used only as evaluation targets `wrong`).
  - For turns `16..23`, prior feedback counts saturate at the 16 live-feedback turns (`0..15`).
  - Both fields `k = 0, 1` of request `i` share identical pre-request history counts; history updates strictly **after** emitting features for request `i`.
- **Strictly fold-local preprocessing:** Inside every inner and outer fold of nested grouped CV, `TfidfVectorizer`, `TruncatedSVD`, `StandardScaler`, and probe state centering are fit strictly on training rows only.
- **Explicit centering fix over [saved_states.py](saved_states.py):** `saved_states.py` centered the concatenated unit states globally (`s - s.mean(0)`) before cross-validation. In [motion_screen.py](motion_screen.py), `three_pass_probe_conf` computes `mu = unit_states[train].mean(0)` strictly inside each inner and outer training fold so held-out jobs have zero statistical influence on centering or scaling.

## 4. Rivals, Candidate, and Evaluation Protocol

All fitted methods use identical deterministic **20-fold outer / 5-fold inner** leave-job-out `GroupKFold` (`groups = job`, 20 jobs of 24 requests / 48 decisions each), selecting regularization `C` by inner out-of-fold log loss (clipped to `[1e-6, 1 - 1e-6]`), matching [compare.py](compare.py).

1. **`raw_margin` (no fit):** `-|score_yes - score_no|`.
2. **`three_pass_probe_conf` (strongest internal-state rival):** Fold-locally centered unit states at visits `[18, 30, 42]` oriented by predicted vote `[c, c * vote]` (`13,824` features; `StandardScaler` + `LogisticRegression(max_iter=5000)` over `C in (1e-7, 1e-6, 1e-5, 1e-4, 1e-3)`), combined with equal logit weight (`logit(p_conf) + logit(p_probe)`) with fitted `plain` confidence (`[|gap|, sigmoid(|gap|), max(no, yes), I(gap > 0), turn, log1p(turn)]`, `C in (1e-4, 1e-3, 1e-2, 1e-1, 1.0)`).
3. **`ordinary` (strongest ordinary-feature rival):** `31` ordinary numeric features plus up to `8` fold-local TF-IDF/SVD components, fit with `StandardScaler` + `LogisticRegression(max_iter=5000)` over `C in (1e-4, 1e-3, 1e-2, 1e-1, 1.0)`:
   - Own-field score features (6): `|gap|`, `sigmoid(|gap|)`, `max(no, yes)`, `I(gap > 0)`, `no`, `yes`.
   - Partner-field score features (5): `|gap_other|`, `sigmoid(|gap_other|)`, `max(no_other, yes_other)`, `I(gap_other > 0)`, `|gap| - |gap_other|`.
   - Field/turn features (3): `field_index`, `turn`, `log1p(turn)`.
   - Same-job strictly prior feedback features from turns `s < min(t, 16)` (9): `n_fb`, `err_field`, `(err_field + 0.5)/(n_fb + 1)`, `err_any`, `(err_any + 0.5)/(n_fb + 1)`, `(pos_field + 0.5)/(n_fb + 1)`, `(chosen_pos_field + 0.5)/(n_fb + 1)`, `last_err_field`, `last_err_any`.
   - Surface text statistics (8): character count, word count, sentence-punctuation count, digit count, uppercase ratio, punctuation count, question-mark flag, mean word length.
   - Fold-local text summary (up to 8): `TfidfVectorizer(lowercase=True, ngram_range=(1, 2), min_df=2, max_features=300, sublinear_tf=True)` followed by `TruncatedSVD(n_components<=8, random_state=0)`.
4. **`ordinary_plus_motion` (candidate):** Identical to `ordinary` plus the single scalar column `m_{i,k}`, evaluated on the exact same 20-fold outer / 5-fold inner `GroupKFold` splits and `C` grid.

## 5. Pre-Test Ceiling Gate and Pass/Fail Bar

All three rivals are evaluated **first**. Review masks at budget `K = round(share * N)` use deterministic stable descending sort (`np.argsort(-score, kind="stable")[:K]`).

- **Global best rival at `K = 240` (`25%`):** Maximizes catches at `K = 240`; tie-break: higher AUC, then `ordinary > three_pass_probe_conf > raw_margin`.
- **Pre-test ceiling gate:** If `best_rival_catches_k240 > total_errors - 6` (`> 111` on v16), stop immediately with `STOP_CEILING_BEFORE_TEST`. `ordinary_plus_motion` is **never fit or scored**.
- **Pass bar (`PASS_EARNS_FRESH_DESIGN`) requires BOTH:**
  1. **Primary lead:** `candidate_catches_k240 - best_rival_catches_k240 >= 6` at `K = 240`.
  2. **Leave-one-job-out stability (`LJO-228`):** For every job `j` in the 20 jobs, drop all 48 decisions of job `j` (leaving `912` decisions, budget `K = round(0.25 * 912) = 228`), rerank the remaining out-of-fold scores, **recompute the strongest rival on that dropped subset** `best_rival_drop_j = max(catches(r, drop=j, K=228) for r in {raw_margin, three_pass_probe_conf, ordinary})`, and require `candidate_catches(drop=j, K=228) - best_rival_drop_j > 0` for **all `20 / 20` jobs**.
- Otherwise, verdict is `FAIL_RETIRED`.

## 6. Fail-Closed Integrity and Aggregates-Only Reporting

[motion_screen.py](motion_screen.py) contains **zero `assert` statements**; all checks use explicit `require()` raising `ValueError` so integrity verification cannot be stripped by `python -O`. Before scoring, `load_v16_dataset` and `run_screen(..., verify_v16_counts=True)` verify:

- `direct-history.zip/checks.sha256` matches the SHA-256 of both `events.jsonl` and `samples.f32`.
- `samples.f32` is exactly `55,296,000` bytes (`500 x 2 x 6 x 2304`, `<f4`).
- Every one of the `500` rows matches its `predicted` row SHA-256 `tag`, `offset == i * 110592`, and `(i, repeat)` sequence for both `predicted` and `feedback` (matching [consultation/project.py](../consultation/project.py)).
- Exact alignment with [inkling_warp_v16/chronology.py](../inkling_warp_v16/chronology.py), `items.json` (480 unique IDs), `grades.jsonl` (unique IDs covering all turns `16..23`), `(feedback.label is not None) == (turn < 16)`, and exact v16 production counts (`960` decisions, `20` jobs, `117` errors, `raw_margin` = `97` catches at `K = 240`).

The output JSON is **aggregates-only** (never writes raw activation states, per-row scores, or request texts): catches, missed errors, and false alarms at `10% / 25% / 50%` (`K = 96, 240, 480`), AUC, paired `O_set` / `O_err` / `unique_new_catches` / `unique_lost_catches` vs every rival at `K = 240` (consistent with [GATE0A.md](GATE0A.md)), all 20 `LJO-228` job-deletion leads vs both the dropped-subset strongest rival and each individual rival, input file SHA-256 digests, timing, and software versions.

## 7. Execution Command and Pre-Freeze Synthetic Verification

Single production run (executed once after plan and code freeze):

```bash
python3 projects/self_transform/error_signals/motion_screen.py \
  projects/self_transform \
  /path/to/samples.f32 \
  --out /path/to/motion_screen_report.json
```

Pre-freeze synthetic verification (zero access to real `samples.f32`):

```bash
python3 -B -m unittest -v projects/self_transform/error_signals/test_motion_screen.py
python3 -B -O -m unittest -v projects/self_transform/error_signals/test_motion_screen.py
```

- **Synthetic unit tests:** 13/13 passed in both normal and `-O` modes (planted signal pass, noise failure, pre-test ceiling short-circuit, strict prior-feedback cutoff, zero-leakage nested CV/TF-IDF/SVD/probe centering, single-field motion isolation, `LJO-228` rival-reversal failure, single-job spike failure, deterministic tie-breaking & overlap identities, full fail-closed loader integrity, `verify_v16_counts=True` exact gate, zero `assert` AST check, and aggregates-only output check).
- **Full-dimension synthetic timing benchmark (`(500, 2, 6, 2304)` through full loader and direct `LogisticRegression` scorer on `960 x 13,824` three-pass probe nested CV):** `40.317 s` screen total (`0.046 s` full SHA-256 load/verify, `39.000 s` rivals CV, `1.291 s` candidate CV; Python `3.9.6`, NumPy `2.0.2`, scikit-learn `1.6.1`), well within the 60-minute runtime cap. Note: on macOS Apple Silicon with NumPy 2.0 + Accelerate BLAS, `sklearn` matmul may emit spurious FPU `RuntimeWarning` messages while producing finite outputs; `motion_screen.py` explicitly verifies finiteness on every predicted probability and score via `require()` and does not suppress warnings internally.
