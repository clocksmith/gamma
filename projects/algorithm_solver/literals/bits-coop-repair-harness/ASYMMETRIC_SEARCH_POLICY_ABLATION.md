# Asymmetric Dev Search-Policy & Failure-Mode Ablation (`asymmetric_context_dev`)

Date: 2026-11-30 (UTC)
Status: **Completed on CPU before independent sealed holdout authoring (`$0` GPU spend; `jupiter` parked; zero sealed holdout families authored). Frozen incumbent `fixed_public_diag_fp20_1_2_3site` (`67/128 = 52.3%`, `SHA256SUMS-OPTION-B-ASYMMETRIC-COMPARATOR-FREEZE` `7/7` untouched) wins and remains the locked comparator.**
Artifacts: [`run_asymmetric_search_policy_ablation.py`](run_asymmetric_search_policy_ablation.py), [`audit_asymmetric_failure_modes.py`](audit_asymmetric_failure_modes.py), [`asymmetric_search_policy_ablation_receipt.json`](asymmetric_search_policy_ablation_receipt.json), [`test_asymmetric_search_policy_ablation.py`](test_asymmetric_search_policy_ablation.py), [`SHA256SUMS-OPTION-B-ASYMMETRIC-ABLATION-AUDIT`](SHA256SUMS-OPTION-B-ASYMMETRIC-ABLATION-AUDIT).

---

## 1. Question Tested

Before handing independent sealed holdout authoring to a separate session, we tested whether modifying Receiver B's fixed search policy on `asymmetric_context_dev` (`128` cases, unmodified `budget_runner.py`, identical `sym_5x16_wire24b` `24` wire bits / `20` payload bits, reset-charged `60.0 s` wall cap, `1` submitted repair per case, zero evaluation answers) could beat the frozen `9d36cf431` incumbent (`67/128 = 52.3%`):

1. **Continuing past early Tier-2 (or Tier-1+2) matches** to reserve a fixed share of the wall budget for Tier 3, paired with either distinct-output-vector deduplication (`F(r) in Z^12`, canonical lowest-tier rep), strict lowest-tier precedence (Horn A), or raw flat pooling (Horn B).
2. **Tier-3 traversal order sensitivity:** comparing `stride_25` (frozen incumbent) against `prefix` and `permuted` (seeded shuffle of the `64,449` `(g, c)` pairs) at identical `783,360` Tier-3 slice depth (`4.77%` of `16,434,492`).
3. **Separate read-only offline failure-mode & clumping audit (`0` imports into `option_b_asymmetric_baselines.py`):** mutually exclusive classification (`PASS + A1 + A2 + B + C = 128`) plus exact empirical distinct 12-input output vector counts (`M_vec`) and behavioral clump sizes (`c_eq`).

---

## 2. 7-Arm Scorecard & Mutually Exclusive Failure-Mode Audit (`128` Tasks)

Every arm ran with `stateless_canary_passed = True`, `mean_measured_wire_bits = 24.0`, and `budget_exhausted_cases = 0`:

| Policy (`asymmetric_context_dev`, `60 s` cap) | Wall (`s`) | Solved (`/128`) | `1s` (`/32`) | `2s` (`/32`) | `3s` (`/64`) | `A1` Stop T1/2 | `A2` Out T3 | `B` Diag Alias | `C` FP20 Hash | `T3` Targets in Slice |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`incumbent_early_stop_stride25`** *(Frozen `9d36cf431`)* | **`35.96`** | **`67/128` (52.3%)** | **`31/32`** | **`30/32`** | `6/64` | `17` | `38` | `1` | `5` | `3/64` |
| `early_stop_permuted_dedup_vec` | `36.51` | `67/128` (52.3%) | `31/32` | `28/32` | `8/64` | `17` | `37` | `1` | `6` | `8/64` |
| `early_stop_stride25_dedup_vec` | `36.69` | `66/128` (51.6%) | `31/32` | `28/32` | `7/64` | `17` | `38` | `1` | `6` | `3/64` |
| `early_stop_prefix_dedup_vec` | `34.91` | `65/128` (50.8%) | `31/32` | `28/32` | `6/64` | `17` | `40` | `1` | `5` | `4/64` |
| `cont_past_t2_dedup_vec_pool` (`96` T3 @ `367k`) | `35.74` | `64/128` (50.0%) | `31/32` | `28/32` | `5/64` | `0` | `59` | `1` | `4` | `2/64` |
| `cont_past_t2_lowest_tier_prec` (`96` T3 @ `367k`) | `36.09` | `64/128` (50.0%) | `31/32` | `28/32` | `5/64` | `0` | `59` | `1` | `4` | `2/64` |
| `cont_all128_flat_pool` (`128` T3 @ `212k`) | `37.28` | `53/128` (41.4%) | `23/32` | `27/32` | `3/64` | `0` | `61` | `4` | `10` | `1/64` |

### Key Empirical Findings

1. **Why continuing past Tier 2 loses (`64/128` vs `67/128`):**
   - Under matched total Tier-3 work (`35,251,200` Tier-3 candidates -> `~36 s`), early-stopping on `M_1 = M_2 = empty` filters to a **100% pure 3-site subset** (`45` 3-site tasks, `783,360` Tier-3 cands/case = `4.77%`), whereas continuing unconditionally across all `96` non-Tier-1 cases spends `32/96` (`33.3%`) of Tier-3 compute on true 2-site tasks (which already matched in Tier 2 and can only lose to Tier-3 hash collisions), diluting per-case Tier-3 coverage to `367,200` (`2.23%`, dropping `T3_in_slice` from `3/64` -> `2/64` and `3_site` from `6/64` -> `5/64`).
   - Horn A (`cont_past_t2_lowest_tier_prec`) rescues `0/17` false Tier-2 stops; even `cont_past_t2_dedup_vec_pool` scores identically (`64/128`) because rescuing `17 * 2.23% = 0.38` expected targets cannot offset halving coverage on the `45` unstopped 3-site tasks.
   - Horn B (`cont_all128_flat_pool`) collapses to **`53/128` (`41.4%`)**: `1_site` drops `31/32 -> 23/32` (`B_alias: 1 -> 4`, `C_hash: 0 -> 5`) and `2_site` drops `30/32 -> 27/32` as Tier-2/3 supersets and hash clumps flood the flat pool.
2. **Why raw midpoint (`30/32` on 2-site) beats unweighted distinct-vector dedup (`28/32` on 2-site):**
   - When a true 2-site repair sits inside a behavioral equivalence clump (e.g., `15` consecutive indistinguishable `b_hi` thresholds sharing `F(r*)`) alongside `1` isolated random 20-bit hash collision, raw midpoint preserves the clump's `15:1` cardinality advantage, whereas unweighted `dedup_vec` reduces it to a `1:1` coin flip (`C_hash` on 2-site increases `2 -> 4`).
3. **Traversal-order neutrality confirmed:**
   - Expected target hits in `4.77%` of `64` 3-site cases = `3.05`. `stride_25` hit `3/64` (exact expectation), `prefix` hit `4/64`, and `permuted` (seed `20261130`) got a `8/64` binomial draw (`~1.1%` tail) while still only tying `67/128` due to `-2` on 2-site from unweighted dedup. We do not cherry-pick a random permutation seed on dev.
4. **Exact empirical distinct-output-vector clumping (`M_vec`, `c_eq` across all 8 groups):**
   - **Tier 2 (`341,379` repairs):** mean distinct `F(r) in Z^12` = **`225,381.2`** (mean clump **`c_eq = 1.54`**, max clump `1,610`), exact distinct-vector false 20-bit collision probability = **`19.3%`** (`12.4/64` expected vs `17/64` observed).
   - **Tier 3 (`783,360` permuted sample):** mean distinct `F(r)` = **`556,870.8`** (clump lower bound **`c_eq >= 1.41`**, max clump `1,027`), exact `P(0 false fp20 in 783k)` = **`58.8%`** (`43 * 0.588 = 25.3` expected zero-match cases vs `24` observed).
   - **Full Tier 3 (`16,434,492` repairs):** distinct-vector upper bound **`<= 11,666,582`** (`<= 11.13` false distinct vectors per 20-bit bin, replacing the naive `15.67` syntax-only estimate).

---

## 3. Winning Comparator Decision

The already-frozen incumbent **`fixed_public_diag_fp20_1_2_3site`** (`67/128 = 52.3%`, `35.96 s` clean CPU / `50.63 s` initial receipt, pinned in [`SHA256SUMS-OPTION-B-ASYMMETRIC-COMPARATOR-FREEZE`](SHA256SUMS-OPTION-B-ASYMMETRIC-COMPARATOR-FREEZE)) wins on score and runtime without seed-picking and remains locked unchanged for subsequent independent sealed holdout authoring.
