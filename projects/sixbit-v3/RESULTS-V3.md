# Six-Bit v3 Benchmark Results and Formally Verified Soundness Audit

**Verdict (scoped Rung 3):** For exact shared-dictionary capacity decisions under both `W2_cap160` and `W2_uncapped` at the shared `300 s / 40 GiB / 1-core` end-to-end verified contract (`setup + solve + verify <= 300 s`), `sixbit-v3-lean` resolves strictly more verified decisions and strictly more verified impossibility (`"no"`) decisions than every tested certified baseline—including the strongest baseline `roundingsat-cg` (`--opt-mode=coreguided` + VeriPB 3.0.2), default `roundingsat` (`opt` + VeriPB 3.0.2), pure-decision `roundingsat-dec` (`sum x <= K` + VeriPB 3.0.2), `wmaxcdcl-pl` (AAAI 2026 + VeriPB 2.3.0), `cgss` (`wce` + VeriPB 2.3.0), and a 300 s HiGHS-IPM LP-dual lower bound—while verifying both `"yes"` and `"no"` directly from raw UTF-8 source bytes in pure Lean 4 core (`0` contradictions, `0` baseline OOM kills).

**Scope boundary:** This claim applies strictly to verified shared-dictionary capacity decisions under `W2_cap160` and `W2_uncapped` on unseen JavaScript/TypeScript source corpora at this resource budget. It makes no claim of broad domain generalization; the compression and vocabulary-invention holdouts remain strictly sealed and unclaimed.

---

## 1. Git-Frozen Prospective Confirmation — `V3_2_PROSPECTIVE`

**Freeze provenance:** Commit `6143764b6f201466e04492c101425a6c88489295` (`benchmark/PROTOCOL-V3.2.md`, `benchmark/build_holdout_v3_2.py`, `solver/sixbit_v3_solver.py`, all Lean 4 sources, `lean_checker/AXIOMS-VERIFIED.txt`, and `benchmark/SHA256SUMS-V3.2-FREEZE`) was committed and pushed to `origin/main` **before** any package in `POOL_V3_2` was downloaded from npm. Solver and Lean checker sources have been untouched since commit `94d367b89` (`14:32:13 EST`); three builder-only commits through `6143764b6` (`14:39:54 EST`) fixed a tuple-unpacking bug and expanded the disjoint npm pool after two aborted pool drafts exited with only 3/4 qualifying packages and wrote zero questions. All 21 hashes in `benchmark/SHA256SUMS-V3.2-FREEZE` were verified on Jupiter prior to materialization.

**Suite:** 4 fresh disjoint npm packages (`simple-statistics@8.0.0`, `eslint@10.17.0`, `async@3.2.6`, `moment@2.31.0`) -> 8 disjoint corpus groups (`P01..P08`) -> **48 unseen rank-inconclusive questions** (`24` `W2_cap160`, `24` `W2_uncapped`). Every extracted npm file was saved verbatim on disk (`raw_files/P01..P08/file_<i>.src`) with pinned SHA-256; all 48 `sixbit-v3-lean` checks executed in `raw_input_mode == "direct_on_disk"` without reading source strings from JSON.

**Receipt:** `receipts/v3_2_prospective_4arms.jsonl` (`192` rows, `0` contradictions, `0` OOM kills).

### Question-, Group-, and Package-Level Verified Decisions (`<= 300 s` e2e)

| Arm | Verified decisions (`<=300s` e2e) | Yes / No | `W2_cap160` (y / n) | `W2_uncapped` (y / n) | Full groups (`6/6`) | Full pkgs (`12/12`) | Groups w/ `"no"` | Peak solver / check RSS | OOMs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`sixbit-v3-lean`** *(pre-registered, Lean 4 `direct_on_disk`)* | **48 / 48** | **39 / 9** | 18 / **6** | **21 / 3** | **8 / 8** | **4 / 4** | **4 / 4** | 5.71 / 0.02 GiB | 0 |
| **`roundingsat-cg`** *(post-hoc strongest-baseline stress test, `opt-cg` + VeriPB 3.0.2)* | **44 / 48** | 38 / 6 | 18 / 6 | 20 / **0** | 6 / 8 | 3 / 4 | 4 / 4 | 15.08 / 1.75 GiB | 0 |
| `roundingsat` *(pre-registered, `opt` + VeriPB 3.0.2)* | **24 / 48** | 24 / 0 | 12 / 0 | 12 / 0 | 3 / 8 | 1 / 4 | 0 / 4 | 21.71 / 0.03 GiB | 0 |
| `roundingsat-dec` *(pre-registered, pure decision `sum x <= K` + VeriPB 3.0.2)* | **21 / 48** | 21 / 0 | 10 / 0 | 11 / 0 | 3 / 8 | 1 / 4 | 0 / 4 | 18.31 / 0.03 GiB | 0 |

*(Timing note: `statistics.median` over each arm's solved set is not a paired speedup; reported only for transparency: `sixbit-v3-lean` `0.683 s` median / `9.936 s` max total, `0.071 s` median / `0.888 s` max Lean check; `roundingsat-cg` `9.838 s` median / `287.458 s` max; `roundingsat` `6.261 s` / `225.259 s`; `roundingsat-dec` `5.118 s` / `127.248 s`.)*

### Per-Package Breakdown (`V3_2_PROSPECTIVE`, 12 questions per package)

| Package (groups) | True y / n | `sixbit-v3-lean` | `roundingsat-cg` *(post-hoc)* | `roundingsat` | `roundingsat-dec` |
| --- | ---: | ---: | ---: | ---: | ---: |
| `simple-statistics@8.0.0` (`P01`, `P02`) | 12 / 0 | **12/12** (12y, 0n) | 12/12 (12y, 0n) | 12/12 (12y, 0n) | 12/12 (12y, 0n) |
| `eslint@10.17.0` (`P03`, `P04`) | 11 / 1 | **12/12** (11y, 1n) | 12/12 (11y, 1n) | 6/12 (6y, 0n) | 3/12 (3y, 0n) |
| `async@3.2.6` (`P05`, `P06`) | 11 / 1 | **12/12** (11y, 1n) | 12/12 (11y, 1n) | 6/12 (6y, 0n) | 6/12 (6y, 0n) |
| `moment@2.31.0` (`P07`, `P08`) | 5 / 7 | **12/12** (5y, 7n) | 8/12 (4y, 4n) | 0/12 (0y, 0n) | 0/12 (0y, 0n) |

**Concentration & margin disclosure:** Six of the nine `"no"` questions on `V3_2_PROSPECTIVE` sit in group `P08` (`moment@2.31.0`, 4 Unicode locale files, `13.3 KB`, `alphabet = 180`, `rank = 173`, `max_block_len = 1872`), with one `"no"` each in `P03` (`eslint`), `P05` (`async`), and `P07` (`moment`).
- **Pre-registered gates (`PROTOCOL-V3.2.md`):** Both `G1` (`0` contradictions across all arms and independent Lean 4 `--yes-raw` checks) and `G2` (`sixbit-v3-lean` strictly ahead of both `roundingsat` and `roundingsat-dec` on verified `"no"` decisions `9/9 vs 0/9 vs 0/9` and total verified decisions `48/48 vs 24/48 vs 21/48`, `0` OOMs) passed. Pure decision mode (`roundingsat-dec`, `21/48`) performed slightly worse than `roundingsat` (`opt`, `24/48`), closing the optimization-vs.-decision concern.
- **Post-hoc strongest-baseline stress test (`roundingsat-cg`):** `roundingsat-cg` matched `sixbit-v3-lean` on all 24 `W2_cap160` questions (`18` yes, `6` no), but failed on **4/24 `W2_uncapped` questions**: `P07.W2_uncapped.76` (`301.37 s` e2e, `10.04 GiB`, vs `6.12 s` for `sixbit-v3-lean`) and **all 3/3 uncapped `"no"` questions** `P08.W2_uncapped.{173,174,175}` (timed out at `300.85–301.39 s` / `15.08 GiB` vs `7.61–9.93 s` e2e and `0.32–0.55 s` Lean 4 verification for `sixbit-v3-lean`).
- **Honest solver-memory disclosure:** `sixbit-v3-lean`'s Python solver peaked at **`5.71 GiB`** RSS on `P08` (`moment@2.31.0 W2_uncapped`, `K = 173–175`, vs `0.116 GiB` on `V3_HOLDOUT`) due to unconstrained substring tables on the `1,872`-byte forced block—still `2.6x` below `roundingsat-cg` (`15.08 GiB`) and `3.8x` below `roundingsat` (`21.71 GiB`). Lean 4 checker peak RSS remained **`0.02 GiB`** (vs `1.75 GiB` in VeriPB on `V3_2_PROSPECTIVE` and `5.50 GiB` on `V3_HOLDOUT`).
- **Independent Lean 4 `--yes-raw` verification (direct on-disk npm files, SHA-256 checked):** `39/39` `sixbit-v3-lean` + `38/38` `roundingsat-cg` + `24/24` `roundingsat` + `21/21` `roundingsat-dec` = **122/122 passed (`max 2 ms`, `0` failures)**.

---

## 2. Primary Exploratory Holdout — `V3_HOLDOUT`

**Provenance disclosure:** `benchmark/PROTOCOL-V3.md` (`10:01:19 EST`) and `benchmark/SHA256SUMS-PROTOCOL-V3` (`10:01:27 EST`) were hashed before downloading `V3_HOLDOUT`, and Jupiter's `sixbit_v3_solver.py` (SHA-256 `0dc6164b0781ce492531a31ca097fa028e5818d271efe98151ba2a6a4bf4eeb8`, `10:04 EST`) remained untouched across both the initial run and the raw-UTF-8 e2e re-run. However, `projects/sixbit-v3/` was untracked in git at that time, and `check_sixbit_v3_lean.py` was upgraded afterward to charge `--raw` / `--yes-raw` inside the timed 300 s jobs (materializing temporary `.src` files from `question.json` for `V3_HOLDOUT`, whereas `V3_2_PROSPECTIVE` reads verbatim on-disk npm files). We therefore report `V3_HOLDOUT` separately from the strictly git-frozen `V3_2_PROSPECTIVE` confirmation above.

**Suite:** 4 unseen npm packages (`dayjs@1.11.23`, `ajv@8.20.0`, `remeda@2.62.4`, `zod@4.6.7`) -> 12 groups (`V01..V12`) -> **72 unseen rank-inconclusive questions** (`36` `W2_cap160`, `36` `W2_uncapped`).

**Receipts:** `receipts/sixbit_v3_lean_raw_e2e.jsonl` (`72` rows), `receipts/v3_holdout_main_4arms.jsonl` (`288` rows), `receipts/v3_holdout_extra_cg_wmax.jsonl` (`144` rows), `receipts/canzar_lp_dual_ipm300_v3.json` (`0` contradictions across all arms, `0` OOM kills).

### Verified Decisions Within Budget (`<= 300 s` e2e, `40 GiB`, `1` core)

| Arm | Verified decisions (`<=300s` e2e) | Yes / No | `W2_cap160` (y / n) | `W2_uncapped` (y / n) | Full groups (`6/6`) | Full pkgs (`18/18`) | Unverified / timed-out claims (kept separate) | Peak solver / check RSS | OOMs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| **`sixbit-v3-lean`** *(raw UTF-8 Lean 4 e2e)* | **72 / 72** | **40 / 32** | 15 / **21** | 25 / **11** | **12 / 12** | **4 / 4** | 0 | 0.12 / 0.03 GiB | 0 |
| **`roundingsat-cg`** *(`opt-cg` + VeriPB 3.0.2 — strongest baseline)* | **67 / 72** | 40 / 27 | 15 / 17 | 25 / 10 | 9 / 12 | 1 / 4 | 0 | 12.35 / 5.50 GiB | 0 |
| `roundingsat` *(`opt` + VeriPB 3.0.2)* | **45 / 72** | 27 / 18 | 9 / 11 | 18 / 7 | 6 / 12 | 0 / 4 | 0 | 25.47 / 7.45 GiB | 0 |
| `roundingsat-dec` *(`dec`, pure decision `sum x <= K` + VeriPB 3.0.2)* | **27 / 72** | 14 / 13 | 7 / 7 | 7 / 6 | 3 / 12 | 0 / 4 | 0 | 19.58 / 5.18 GiB | 0 |
| `roundingsat-nolog` *(proof-free control)* | **26 / 72** | 26 / 0 | 9 / 0 | 17 / 0 | 3 / 12 | 0 / 4 | `18` unlogged `"no"` claims (`44/72` total claims) | 27.57 / 0.03 GiB | 0 |
| `wmaxcdcl-pl` *(AAAI 2026 + VeriPB 2.3.0)* | **22 / 72** | 22 / 0 | 10 / 0 | 12 / 0 | 3 / 12 | 0 / 4 | `2` VeriPB-timeout `"no"` (`3.46 GB`, `7.61 GB`); `0` timeout incumbents `o <= K` | 4.39 / 0.42 GiB | 0 |
| `cgss` *(`wce` + VeriPB 2.3.0)* | **18 / 72** | 18 / 0 | 8 / 0 | 10 / 0 | 3 / 12 | 0 / 4 | `0` timeout incumbents `o <= K` | 6.31 / 0.03 GiB | 0 |

**Lower-bound-only dual method (not a 72/72 decision solver):**
- **`lp-flow-cover-ipm300`** (`receipts/canzar_lp_dual_ipm300_v3.json`, forced-block flow + implied cover clauses solved with HiGHS-IPM up to 300 s): **`5 / 32` certified `"no"` cases** (`2` `W2_cap160`, `3` `W2_uncapped`; `12/24` corpus-rule LPs up to `6.73M` variables timed out at `300 s`). Note generous baseline terms: LP solutions were cached once per `(corpus, rule)` and reduced costs were checked in `float64` rather than exact rationals or Lean 4; even under those generous terms it certified only `5/32`.

**Exact margin over `roundingsat-cg` (`67/72 -> 72/72`):**
- All 5 misses by `roundingsat-cg` were `300 s` timeouts on `"no"` questions spanning **3 of the 4 independent npm packages** (`ajv`, `remeda`, `zod`) and **both rules**: `V04.W2_cap160.69` (`1.17 s`), `V04.W2_cap160.70` (`3.75 s`), `V08.W2_cap160.69` (`0.37 s`), `V08.W2_cap160.70` (`1.44 s`), and `V12.W2_uncapped.74` (`0.40 s`), where parenthetical times are `sixbit-v3-lean` total e2e wall times including Lean 4 raw-UTF-8 checking. `roundingsat-cg` used only `1.26–8.09 GiB` RSS on those 5 cases (algorithmic timeouts, not memory pressure).
- **Proof-free control (`roundingsat-nolog`):** Even with VeriPB proof logging disabled completely, default RoundingSat produced only `26` `"yes"` + `18` unlogged `"no"` claims (`44/72` total, vs `45/72` with logging), proving the gap against `sixbit-v3-lean` (`72/72`) is algorithmic rather than proof-logging overhead.
- **Independent Lean 4 `--yes-raw` verification (`V3_HOLDOUT`):** `40/40` `sixbit-v3-lean`, `40/40` `roundingsat-cg`, `27/27` `roundingsat`, `14/14` `roundingsat-dec`, `26/26` `roundingsat-nolog`, `22/22` `wmaxcdcl-pl`, `18/18` `cgss` = **187/187 `"yes"` witnesses verified in Lean 4 `--yes-raw` (`<= 3 ms` each, `0` failures)** (`receipts/v3_holdout_roundingsat_dec.jsonl` added upon `72/72` completion with `0` contradictions and `0` OOMs).

---

## 3. Formal Verification, TCB Boundary, `A08` Resolution, and Structural Theorems

### Minimal-TCB Lean 4.36.0 Checker (`lean_checker/`)
- **17 formally proved theorems, zero `sorryAx`** (logged in `lean_checker/AXIOMS-VERIFIED.txt`, every axiom set a subset of `[propext, Classical.choice, Quot.sound]`, zero `native_decide`/`implemented_by`/`extern`/`unsafe`, 41-job clean `lake build` on both macOS and Jupiter):
  - `SixBitLean.verifyCert_sound`, `SixBitLean.verifyTopCert_sound` (`VerifyCore.lean`): soundness of forced-block cutting, rank/residual projection, branching, DAG-cut reachability, fractional LP duals, and disjoint-alphabet component splitting (`SBW2`).
  - `SixBitLean.verifyYes_sound`, `SixBitLean.yes_no_mutually_exclusive` (`VerifyYes.lean`): verifies constructive `"yes"` dictionaries directly against the identical `ValidDict` specification and proves `"yes"` and `"no"` certificates cannot both pass for the same raw corpus, rule, and budget.
  - `SixBitLean.Utf8.decodeUtf8_utf8Len`, `encodeUtf8_decodeUtf8`, `decodeUtf8_injective` (`Utf8.lean`, total, zero `partial`): proves raw UTF-8 decoding preserves exact UTF-8 byte length (`W2_cap160`) and is injective on raw bytes.
- **Explicit Soundness TCB (`--raw` and `--yes-raw` modes):**
  1. Lean 4 kernel/compiler/runtime + `IO.FS.readBinFile`.
  2. ~60 lines of CLI/IO glue in `lean_checker/Main.lean` (`parseRule`, `budgetStr.toNat?`, file reads).
  3. `SixBitLean/Spec.lean` matching the problem statement (`ValidDict`).
  - `Json.lean` is completely bypassed in `--raw` / `--yes-raw` modes.
  - `WitnessParser.lean` (`partial def`s) is **outside the soundness TCB**: `verifyTopCert_sound` and `verifyYes_sound` quantify universally over every inhabitant of `TopCert` / `YesWitness`, so any parser bug can only cause false rejection, never an unsound acceptance.
  - By contrast, RoundingSat + VeriPB 3.0.2 relies on an unverified Python encoder (`sixbit-blind-encodings/sbenc`) reducing raw UTF-8 files to OPB/WCNF before VeriPB checks the formula.
- **Adversarial & Regression Tests (`lean_checker/test_adversarial.py`):** `16/16` corrupted `"no"` certificates, `6/6` corrupted `"yes"` witnesses, invalid raw UTF-8 sequences, and overlapping-alphabet `SBW2` splits all rejected.

### Exact Resolution of `A08` (Six `three.js` Storage Files)
- **`W2_cap160` exact minimum = `72`** (closing the Dec 12 paper's open `[71, 72]` interval): refuted budget `71` via a 61-node DAG-cut + Peel + half-integral fractional LP-dual (`Q = 2`) certificate (`a08_resolution/a08_cap160_71.cert.json`, `313,713` bytes, SHA-256 `6ddef35b...`), formally verified in Lean 4 `--raw` in **`10.00 s`** (down from `153.8 s` before bigram suffix indexing). A08-70 (`12` nodes) verifies in **`0.36 s`**.
- **`W2_uncapped` exact minimum = `68`** (closing the Dec 12 paper's open `[67, 71]` interval): proved budget `67` impossible in Lean 4 `--raw` (`0 ms`) and constructed a 68-entry working dictionary (`a08_resolution/a08_uncapped_68.dict.json`, `63` `S_in` entries + `5` `E_out` entries of byte lengths `257, 227, 395, 7, 86`), verified in Lean 4 `--yes-raw` in **`1 ms`**.
- **B1 (`704` `three.js` files, `4.01 MB`):** Refutation of budget `109` verifies in Lean 4 `--raw` in **`1.72 s`**.

### Parametric Family `F_t` (`t >= 2`) & Structural Theorems (`SixBitLean/Theory.lean`)
- Resolved `F_1..F_8` (`rank = 3t`, `exact_min = 4t`, gap `t`) via disjoint-alphabet component splitting (`SBW2`) in `t` proof nodes (`240..2,083` bytes), verified in Lean 4 `--raw` in `0–1 ms` (`theory_parametric_family.json`).
- Proved 10 structural theorems in pure Lean 4 core (`SixBitLean/Theory.lean`), including `ft_capacity_ge_4t`, `monolithic_leaves_ge_pow2`, and `split_vs_monolithic_exponential_separation` (establishing an exponential `2^t` vs `t` proof-size separation between monolithic branching and component-split certificates), plus `minTokDP_sound` (`theory_archive_bounds.json`) and `fixedWidth_strict_bit_jump`.

### Memory-Sensitivity Control — `V2_OOM_SENSITIVITY` (`40 GiB`)
- Receipt: `receipts/v2_oom_sensitivity_40gib.jsonl` (`8` rows). Raising the budget from `16 GiB` to `40 GiB` eliminated all four v2 `pino` OOM kills: `roundingsat` solved `3/4` in `202.53–263.18 s` at `18.85–20.69 GiB` RSS and timed out on `H01.W2_uncapped.60` (`300.07 s`, `20.69 GiB`), while `sixbit-v3-lean` solved and verified all `4/4` in `0.39–0.54 s` at `0.08 GiB` RSS.
