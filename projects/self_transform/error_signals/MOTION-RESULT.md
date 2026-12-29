# Result: Recurrent-Pass Residual Motion Development Screen (G1) -- FAIL_RETIRED

**Verdict:** `FAIL_RETIRED` (development screen on `inkling_warp_v16` open consultation recording). Adding the single frozen recurrent-pass residual motion scalar `m_{i,k} = log((||u_42 - u_30||_2 + 1e-6) / (||u_30 - u_18||_2 + 1e-6))` to the calibrated ordinary risk model caught **93 / 117** errors at `K = 240` (`25%` review share), trailing the strongest rival (`raw_margin`, **97 / 117**) by **`-4`** (required `>= +6`), tying `ordinary` (**93 / 117**, `net_lead = 0`, AUC `0.877513 -> 0.876895`), and failing leave-one-job-out stability (`0 / 20` dropped jobs positive vs the dropped-subset strongest rival at `K = 228`; range `-6` to `-3`).

Per [MOTION-SCREEN.md](MOTION-SCREEN.md), this single-scalar recurrent-pass motion test on `v16` is **retired with zero tuning, zero alternate scalar formulas, and zero second look**.

## 1. Provenance and Execution Record

- **Preregistered freeze commit (published before run):** `dff2bbaa37f7c70d4d317c11b72f08d75bea95e3`
- **Frozen script & plan SHA-256:**
  - `MOTION-SCREEN.md`: `0d4fa50d4fca6e8bf3a135edc633c24596ddbe62853f31bda96713f8a2e9aac5`
  - `motion_screen.py`: `cb511f052c28592a720f62f0aae1d1aaa6c0fd2d5eb05b80a57746cd8e74c928`
  - `test_motion_screen.py`: `637bc7726c5a2aaba7b962553795f79d50307bb5015324e03098034509193d3b`
- **Verified input SHA-256 digests (executed under `python -B -O`, zero `assert` statements):**
  - `samples.f32` (`55,296,000` bytes, all `500` row tags/offsets/repeats verified): `88bfeac55b0b5fed47b3d1a3d23a55e20950673381f661e474be84f3172434f4`
  - `direct-history.zip`: `ff97a933042b644e7d218adbb77af49e7861700cbcede8aaa1a56daeb1d9b8ca`
  - `events.jsonl`: `9b2748d892a920ae5313fcf735a46fa0401c2296f5e2a42aa33b14c993c32853`
  - `items.json`: `cd01f021171a5082734dcea880ea1095535081b29c9b9b4f3508ab538c14167b`
  - `grades.jsonl`: `2d301d7d5859b2651c23e6871535008b6bfa5ea94b7f47cbea6933437c6cf2ea`
- **Aggregates-only JSON report:** [evidence/motion_screen_report.json](evidence/motion_screen_report.json) (`13,092` bytes, SHA-256 `1f5ba71eeb75a52aaf2b3167747a4ae099f235da4cf4bb142a5a904db2232098`).
- **Dataset counts verified fail-closed:** `960` non-repeat field decisions (`480` requests), `20` jobs, `117` errors, `raw_margin` = `97 / 117` catches at `K = 240`.
- **Runtime & environment:** External wall clock `71 s` (`2026-12-29T03:49:10Z` to `2026-12-29T03:50:21Z`; internal scorer `70.257 s`: rivals CV `68.161 s`, candidate CV `2.070 s`), Python `3.9.6`, NumPy `2.0.2`, scikit-learn `1.6.1` (zero GPU, zero model runs).

## 2. Main Comparison Table (960 Decisions, 117 Errors, 20 Jobs)

Pre-test ceiling gate: strongest rival at `K = 240` was `raw_margin` at `97 <= 111`, so `ordinary_plus_motion` was evaluated once.

| Method | AUC | K=96 (10%) catches / missed / FA | K=240 (25%) catches / missed / FA | K=480 (50%) catches / missed / FA | Lead vs best rival at K=240 |
| --- | ---: | --- | --- | --- | ---: |
| `raw_margin` (no fit, best rival) | `0.888078` | `45 / 72 / 51` | **`97 / 20 / 143`** | `114 / 3 / 366` | `0` |
| `three_pass_probe_conf` (fold-local) | `0.879997` | `46 / 71 / 50` | `94 / 23 / 146` | `113 / 4 / 367` | `-3` |
| `ordinary` (calibrated, no states) | `0.877513` | `47 / 70 / 49` | `93 / 24 / 147` | `114 / 3 / 366` | `-4` |
| `ordinary_plus_motion` (candidate) | `0.876895` | `48 / 69 / 48` | **`93 / 24 / 147`** | `115 / 2 / 365` | **`-4`** |

Note on `three_pass_probe_conf`: after fixing `saved_states.py`'s global state centering (`s - s.mean(0)`) to strictly fold-local centering inside 20-fold nested leave-job-out CV, `three_pass_probe_conf` caught `94 / 117` errors at `K = 240` (vs `97 / 117` for `raw_margin`).

## 3. Paired Review-Set Overlap at K = 240

| Comparison (`ordinary_plus_motion` vs rival) | `O_set` / 240 | `O_err` | `unique_new_catches` | `unique_lost_catches` | `net_lead` |
| --- | ---: | ---: | ---: | ---: | ---: |
| vs `raw_margin` (best rival) | `202` | `88` | `5` | `9` | `-4` |
| vs `three_pass_probe_conf` | `201` | `84` | `9` | `10` | `-1` |
| vs `ordinary` (direct ablation) | `237` | `92` | `1` | `1` | `0` |

Adding `m_{i,k}` to `ordinary` changed only `3 / 240` review slots (`O_set = 237`), swapping `1` caught error for `1` lost error (`net_lead = 0`).

## 4. Leave-One-Job-Out Stability (`LJO-228`, 912 Decisions, K = 228)

- **vs dropped-subset strongest rival:** `0 / 20` jobs positive (`raw_margin` won all `20 / 20` dropped subsets; lead range **`-6` to `-3`**, minimum **`-6`**).
- **vs `ordinary` alone (direct ablation, diagnostic only):** `9` jobs positive (`+1` to `+2`), `10` tied (`0`), `1` negative (`-1` on `j19`).
- Full per-job breakdown is recorded in [evidence/motion_screen_report.json](evidence/motion_screen_report.json).

## 5. Regime Takeaway

At 240 field reviews the three-pass probe caught 94 and motion plus ordinary caught 93, below raw margin's 97. Adding motion to ordinary changed three review slots with no net gain. Retire this scalar on v16. G1 stays open.
