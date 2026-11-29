# Fresh-Panel CPU Results: Six-Bit Rung 2 -> Rung 3 (`capacity-hybrid-certificate-v1`)

Date: 2026-11-29 (UTC)
Commit pinning frozen fresh panel before any arm ran: `635a038400b001422acb1f1c3b8362df267c00b7` (`SHA256SUMS-CORPUS`)
Audit & code freeze: `SHA256SUMS-CODE`, [`audit-hybrid-receipt.json`](audit-hybrid-receipt.json) (`11,038` checks, `1,620` certs, `274` brute-force leaf checks, `0` unsound, `10/11` positive-control catches)
Independent verifier: [`verify_independent.py`](verify_independent.py) (stdlib-only, zero shared code with solver/hybrid modules; written against `PREREGISTRATION.md` schema and audited against `capacity-ladder-v1/check_certificate.py` on `5/5` stored certificates + `4/4` tampered copies)
Spend: **$0** (local CPU only; zero GPU spend; learned vocabulary-row holdout remains sealed)

---

## Executive Verdicts (Keep These Separate)

Across **73 unseen external corpora** (`40` hard non-saturated families across `13` packages + `33` file-disjoint ordinary corpora across `14` packages: `19` ordinary families `OF01..OF19` and `14` full ordinary directories `OD01..OD14`), all **438 isolated runs** (`73 x 6` arms, `60 s` wall limit, `4096 MiB` soft limit) finished with **`0` contradictions** after full independent certificate re-verification (`score.py --reverify`):

1. **Rung 2 — Standalone Tree Gating Predictor (`frozen_gating_rule.json`, trained ONLY on the 59 seen dev corpora): PASS on the combined fresh panel.**
   - `r2_gated_tree` settled **`179/225`** certified budget questions (`+67` over `r2_never_tree`'s `112/225`, `46/73` exact), retaining **`95.7%`** of `r2_always_tree`'s `+70` gain (`>= 90%` bar) while using **`44.15%`** of `r2_always_tree`'s total wall time (`98.75 s` including `23.70 s` charged diagnostic vs `223.70 s`; `<= 50%` bar) and beating `r2_never_tree` by `+67 >= 12`.
   - Gating slashed median independent verification time **`43x`** (`0.094 s` vs `4.02 s`), cut `30 s` verification-cap rejections from **`4` to `1`**, and achieved **more** certified open lower-bound lifts than `r2_always_tree` (`11` vs `8`) by staying at Level 0 instead of emitting uncheckable `>30 s` `L1` proofs on `H35`, `OF02`, and `OF03`.
   - By stratum: **PASS on Hard** (`52/54 = 96.3%` gain in `35.0%` wall time); **mixed on Ordinary** (`15/16 = 93.8%` gain, `82.2%` wall time because `23/33` ordinary corpora saturate immediately in `<0.25 s`, leaving smaller tree wall time to amortize `11.44 s` of diagnostic cost on the `10` non-saturated ordinary corpora).
2. **Rung 3 — Gated Hybrid Inside Shared-Baseline Solver: PASS on the predeclared certified-question win margin, driven 100% by primal subspace dictionary construction (NOT dual lower-bound refutation).**
   - `r3_baseline_plus_gated_tree` settled **`212/225`** certified budget questions (`56/73` exact minima) vs `r3_baseline_only`'s **`200/225`** (`50/73` exact) — a **`+12` certified gain** (passing the predeclared `>= 5` bar on combined, `+9 >= 4` on Hard, `+3 >= 3` on Ordinary), matching `r3_baseline_plus_always_tree` (`212/225`), running **`124.0 s` faster** than `r3_baseline_only` (`764.33 s` vs `888.33 s`), cutting tree+diagnostic time `32.4%` vs `always_tree` (`47.95 s` vs `70.90 s`), with `0` contradictions, `0` cap rejections, and `0.074 s` median verification time (`<= 2.0 s` bar).
   - **Critical Mechanism Attribution (do not conflate primal `YES` with dual `NO`):**
     - **Primal `YES` upper bounds (`107 -> 119`, `+12` questions, `+6` exact minima):** ALL `+12` newly settled certified budget questions came from zero-defect (`TRY_LEVEL0_ONLY`) and bounded-defect (`TRY_DEEP_TREE`) subspace search constructing independently replayed feasible dictionaries where the shared baseline's Lagrangian primal heuristic + HiGHS Flow MILP stalled within `60 s` (`H07`, `H18`, `H25`, `H32`, `H36`, `OF13` closed to exact `r` in `2.2x-4.0x` less wall time; `H33`, `H40`, `OF06`, `OF12` tightened on open intervals, NOT counted as exact).
     - **Dual `NO` lower bounds (`93 -> 93`, `+0` questions, `0/23` baseline-open corpora lifted):** Defect/hybrid trees produced **zero** certified lower-bound lifts above `r3_baseline_only` (packing + Lagrangian + HiGHS root LP) across all 73 fresh corpora. Every tree LB (`H28: 73`, `H33: 109`, `H40: 70`, `OF01: 42`, `OF05: 190`, `H04: 44`, `H16: 51`, `OD04: 356`) was already matched or exceeded by the baseline duals.
3. **Original Pre-Amendment Lower-Bound-Only Hybrid Claim (`C2` / Kill Condition `(a)`): KILL `(a)` FIRES (`0/40 < 5/40`).**
   - Consistent with `PREREGISTRATION.md`'s skeptical forecasts `P4` and `P6`, lower-bound-only hybrid trees bounded by the `r + 4` ceiling (`O1` still open) did **not** beat the strong baseline duals on any of the 40 hard families (`0/40 < 5/40`). The hybrid lower-bound-only direction under the current `r + 4` ceiling is therefore **retired** unless Obligation `O1` (sound leaves past spare 1) is discharged in a new registration.
   - What *did* earn its keep on unseen code is **(a) the Rung 2 two-ply subspace gate** and **(b) gated zero-/low-defect subspace primal search inside the shared baseline**, which settled `+12` additional certified budget questions (`+6` exact minima) in `14%` less total wall time.

---

## 1. Combined Fresh Panel Scorecard (`73` Corpora, `225` Canonical Budget Questions)

Source receipts: [`fresh-scorecard-combined.json`](fresh-scorecard-combined.json), [`fresh-scorecard-hard.json`](fresh-scorecard-hard.json), [`fresh-scorecard-ordinary.json`](fresh-scorecard-ordinary.json).

### Primary Certified vs Separate Solver-Reported (O5) Table

| Arm | Certified Settled Q (`/225`) | Cert `NO` | Cert `YES` | Cert Exact (`/73`) | Solver-Reported Settled Q (O5) | Solver Exact (O5) | Open LB Lifts vs Base | Open Shrinkage |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `r2_never_tree` | 112 | 56 | 56 | 23 | 112 | 23 | 0 | 0 |
| `r2_always_tree` | 182 | 74 | 108 | 46 | 192 | 46 | 8 | — |
| `r2_gated_tree` | **179** | 71 | 108 | **46** | 183 | 46 | **11** | — |
| `r3_baseline_only` | 200 | 93 | 107 | 50 | 200 | 50 | 0 | 0 |
| `r3_baseline_plus_always_tree` | 212 | 93 | 119 | 56 | 212 | 56 | 0 | 15 |
| `r3_baseline_plus_gated_tree` | **212** | **93** | **119** | **56** | **212** | **56** | **0** | **15** |

*Notes:*
- **Strict O5 two-interval separation:** On `r3_*`, `solver_reported_settled_q == certified_settled_q` (`200 == 200`, `212 == 212`) because SciPy/HiGHS MIP never delivered a solver-only `NO` above the certified packing/Lagrangian/root-LP lower bounds within `60 s`. On `r2_always_tree` (`192` vs `182`) and `r2_gated_tree` (`183` vs `179`), the gap reflects certificates rejected solely for exceeding the `30 s` independent verification cap (`H10`, `H35`, `OF02`, `OF03`).
- **Exactness discipline:** Open intervals such as `109..110` (`H33`), `70..72` (`H40`), `208..210` (`OF06`), and `74..75` (`OF12`) are **never** counted as exact minima; only `certified_lb == certified_ub` counts.

### Separate Timing, Diagnostic Overhead, and Independent Verification Cost Table

| Arm | Total Wall (`s`) | Median Wall (`s`) | Diag (`s`) | Tree (`s`) | Tree Certs | Verify Median (`s`) | Verify Max (`s`) | Bytes Median / Max | Nodes Med / Max | Cap Rejects |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `r2_never_tree` | 14.55 | 0.104 | 0.00 | 0.00 | 0 | — | — | — | — | 0 |
| `r2_always_tree` | 223.70 | 0.437 | 0.00 | 208.70 | 12 | 4.016 | 45.426 | 6,719 / 1,050,296 | 2.5 / 479 | 4 |
| `r2_gated_tree` | **98.75** | 0.435 | 23.70 | 60.15 | 12 | **0.094** | 40.528 | 4,942 / 46,762 | 1.0 / 86 | **1** |
| `r3_baseline_only` | 888.33 | 3.254 | 0.00 | 0.00 | 0 | — | — | — | — | 0 |
| `r3_baseline_plus_always_tree` | 780.31 | 3.555 | 0.00 | 70.90 | 3 | 0.072 | 0.279 | 2,566 / 5,556 | 1.0 / 5 | 0 |
| `r3_baseline_plus_gated_tree` | **764.33** | 3.537 | 3.18 | 44.77 | 3 | **0.074** | **0.267** | 2,566 / 5,556 | 1.0 / 5 | **0** |

---

## 2. Stratum-by-Stratum Breakdown

### Stratum 1: Hard Non-Saturated Families (`instances-hard.json` — `40` families, `139` questions)

- **Headroom:** `83` open questions under `r2_never_tree`; `17` open corpora / `19` open questions under `r3_baseline_only` (`SUFFICIENT`).
- **Rung 2:** `r2_never_tree` `56/139` (`0/40` exact, `7.36 s`) -> `r2_always_tree` `110/139` (`+54`, `20/40` exact, `180.49 s`, `2` cap rejects, verify median `3.22 s`) vs `r2_gated_tree` **`108/139` (`+52` = `96.3%`, `20/40` exact, `63.24 s` = `35.0%` wall time incl. `12.26 s` diag, `1` cap reject, verify median `0.097 s`)**. All 3 Rung 2 criteria **PASS**.
- **Rung 3:** `r3_baseline_only` `120/139` (`51 NO / 69 YES`, `23/40` exact, `656.49 s`) vs `r3_baseline_plus_always_tree` `129/139` (`51 NO / 78 YES`, `28/40` exact, `550.13 s`) vs `r3_baseline_plus_gated_tree` **`129/139` (`51 NO / 78 YES`, `28/40` exact, `542.90 s`, `2.75 s` diag + `33.61 s` tree, verify median `0.165 s`)**. Predeclared win margin (`+9 >= 4`) **PASS** (100% primal `YES` upper-bound wins).

### Stratum 2: Ordinary-Directory Stratum (`instances-ordinary.json` — `33` corpora: `19` `OF` + `14` `OD`, `86` questions)

- **Saturation rate on unfiltered ordinary code:** **`23/33` (`69.7%`)** saturated immediately by block rank (`11/19` ordinary families, `12/14` full ordinary directories), settling in `0.00-0.25 s` across all arms. Only `10/33` (`8` `OF`, `2` `OD`: `OD03` `d3-shape`, `OD04` `dayjs`) were non-saturated.
- **Headroom:** `30` open questions under `r2_never_tree`; `6` open corpora / `6` open questions under `r3_baseline_only` (`SUFFICIENT`).
- **Rung 2:** `r2_never_tree` `56/86` (`23/33` exact, `7.19 s`) -> `r2_always_tree` `72/86` (`+16`, `26/33` exact, `43.21 s`, `2` cap rejects on `OF02` & `OF03`, verify median `21.50 s`, max `45.36 s`) vs `r2_gated_tree` **`71/86` (`+15` = `93.8%`, `26/33` exact, `35.52 s` = `82.2%` wall time incl. `11.44 s` diag, `0` cap rejects, verify median `0.072 s`, max `1.48 s`, `5` open LB lifts vs `3` for `always_tree`)**.
- **Rung 3:** `r3_baseline_only` `80/86` (`42 NO / 38 YES`, `27/33` exact, `231.84 s`) vs `r3_baseline_plus_always_tree` `83/86` (`42 NO / 41 YES`, `28/33` exact, `230.18 s`, `26.96 s` tree) vs `r3_baseline_plus_gated_tree` **`83/86` (`42 NO / 41 YES`, `28/33` exact, `221.43 s`, `0.43 s` diag + `11.16 s` tree = `57.0%` less tree+diag time than `always_tree`)**. Predeclared win margin (`+3 >= 3`) **PASS** (100% primal `YES` upper-bound wins).

---

## 3. Every Corpus Where Rung 3 Gated Hybrid Differed from Shared Baseline (`10/73`)

| Corpus | Stratum / Source | `r / |Sigma|` | `r3_baseline_only` | `r3_baseline_plus_gated_tree` | Gate Action | Tree (`s`) | Effect |
| --- | --- | ---: | --- | --- | --- | ---: | --- |
| `H07` | hard / `mathjs` | `81 / 82` | `[81, 82]` (`58.0 s`) | **`[81, 81]` (`14.8 s`)** | `TRY_LEVEL0_ONLY` | `2.05` | Closed exact (`3.9x` faster) |
| `H18` | hard / `eslint-plugin-react` | `73 / 74` | `[73, 74]` (`14.6 s`) | **`[73, 73]` (`4.9 s`)** | `TRY_LEVEL0_ONLY` | `0.38` | Closed exact (`3.0x` faster) |
| `H25` | hard / `eslint-plugin-react` | `81 / 82` | `[81, 82]` (`36.7 s`) | **`[81, 81]` (`10.8 s`)** | `TRY_LEVEL0_ONLY` | `0.68` | Closed exact (`3.4x` faster) |
| `H32` | hard / `eslint-plugin-react` | `80 / 81` | `[80, 81]` (`8.5 s`) | **`[80, 80]` (`3.9 s`)** | `TRY_LEVEL0_ONLY` | `0.28` | Closed exact (`2.2x` faster) |
| `H36` | hard / `graphql` | `75 / 78` | `[75, 78]` (`16.6 s`) | **`[75, 75]` (`6.1 s`)** | `TRY_LEVEL0_ONLY` | `0.34` | Closed exact (`2.7x` faster) |
| `OF13` | ordinary / `mathjs` | `75 / 76` | `[75, 76]` (`15.6 s`) | **`[75, 75]` (`4.5 s`)** | `TRY_LEVEL0_ONLY` | `0.40` | Closed exact (`3.5x` faster) |
| `H33` | hard / `dayjs` | `107 / 112` | `[109, 112]` (`17.9 s`) | **`[109, 110]` (`23.5 s`)** | `TRY_DEEP_TREE` | `5.14` | Tightened UB (`YES` at `K=110`; NOT exact) |
| `H40` | hard / `graphql` | `69 / 75` | `[70, 75]` (`10.6 s`) | **`[70, 72]` (`15.0 s`)** | `TRY_DEEP_TREE` | `4.22` | Tightened UB (`YES` at `K=72`; NOT exact) |
| `OF06` | ordinary / `dayjs` | `208 / 211` | `[208, 211]` (`59.7 s`) | **`[208, 210]` (`59.7 s`)** | `TRY_LEVEL0_ONLY` | `2.30` | Tightened UB (`YES` at `K=210`; NOT exact) |
| `OF12` | ordinary / `mathjs` | `74 / 76` | `[74, 76]` (`13.7 s`) | **`[74, 75]` (`15.9 s`)** | `TRY_LEVEL0_ONLY` | `2.36` | Tightened UB (`YES` at `K=75`; NOT exact) |

Meanwhile, on all `7` high-gap corpora where baseline duals already exceeded the `r + 3` ceiling (`H04`, `H10`, `H16`, `H35`, `OD04`, `OF02`, `OF03`), `r3_baseline_plus_gated_tree` returned `SKIP_TREE` in `0.000 s` (zero wasted tree search), saving `22.95 s` relative to `r3_baseline_plus_always_tree`.

---

## 4. Cheap-to-Find, Expensive-to-Verify O4 Proofs Caught by Separate Verification Accounting

Recording independent verification separately from proof generation caught four concrete instances where `r2_always_tree` generated a small-byte `L1` / hybrid certificate rapidly (`3-8 s`) whose pure-Python O4 rank-union verification exceeded the `30 s` hard cap and was properly rejected:

| Corpus / Arm | Proof Gen Wall (`s`) | Nodes | Canonical Bytes | Independent Verify (`s`) | Cap Verdict | `r2_gated_tree` Behavior |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| `H10` / `r2_always_tree` | 5.4 | 86 | 46,762 | **40.49** | REJECTED (`>30 s`) | Also ran `TRY_DEEP_TREE` -> REJECTED (`40.53 s`) |
| `H35` / `r2_always_tree` | 3.0 | 1 (`L1`) | 6,075 | **32.83** | REJECTED (`>30 s`) | Gated to `TRY_LEVEL0_ONLY` -> **ACCEPTED (`0.053 s`)** |
| `OF02` / `r2_always_tree` | 3.9 | 1 (`L1`) | 7,362 | **39.29** | REJECTED (`>30 s`) | Gated to `TRY_LEVEL0_ONLY` -> **ACCEPTED (`0.061 s`)** |
| `OF03` / `r2_always_tree` | 8.5 | 1 (`L1`) | 10,480 | **45.43** | REJECTED (`>30 s`) | Gated to `TRY_LEVEL0_ONLY` -> **ACCEPTED (`0.114 s`)** |

In addition, on `OD04` (`dayjs` full ordinary directory, `r=352/373`), `r2_always_tree` emitted a `479`-node, `1.05 MB` tree that took `21.14 s` to verify (within cap), whereas `r2_gated_tree` emitted a `1`-node, `19.8 KB` Level-0 certificate verified in `1.49 s`.

---

## 5. Deviations and Platform Caveats (Reported Verbatim)

1. **Pre-Freeze Amendment 2 (`PREREGISTRATION.md`, before `SHA256SUMS-CORPUS` committed and with zero solver runs):**
   - Fixed `select_instances.py` to parse Lua `5.4.7`'s split `#define LUA_VERSION_MAJOR/MINOR/RELEASE` macros in `src/lua.h`.
   - Under the initial draft seed (`2026-11-26`, `max_per_source = 4`), the 15 packages exhausted at `39/40` non-saturated families (voided per Selection rule item 4 without adding anything by hand).
   - Superseded pre-freeze to fresh seeds (`2026-11-29-v2`), `50 * len(dirs_order)` retry limit (matching `capacity-deficit-race-v1/select_instances.py:118`), and a two-pass per-source cap (`4`, overflow `5`). Pass 1 alone reached `40/40` across `13` packages (`0` overflow entries needed, `0` drops) plus `33` file-disjoint ordinary corpora (`19` `OF`, `14` `OD`).
2. **macOS single-core & memory-limit caveats on HiGHS MILP (`r3_*` arms only):**
   - macOS does not expose `os.sched_setaffinity`, and SciPy's bundled HiGHS C++ solver spawns internal threads on some MILP calls, producing `cpu_over_wall` between `1.07` and `1.22` on `7/73` corpora in `r3_baseline_only` (`H01: 1.15`, `H06: 1.15`, `H26: 1.13`, `H27: 1.22`, `H35: 1.09`, `OF06: 1.07`, `OF17: 1.18`) and `5/73` in both tree arms (`H01`, `H27`, `H35`, `OF06`, `OF17`). All `r2_*` arms had **`0` CPU/wall violations**.
   - macOS `RLIMIT_DATA` does not hard-cap `mmap` allocations from NumPy/SciPy sparse matrix construction; `2/73` large corpora (`H22`: `4.58-5.13 GiB`; `OD04`: `8.96-9.36 GiB`) exceeded `4096 MiB` RSS identically across all three `r3_*` arms (and remained unresolved/identical across all three arms). All `r2_*` arms stayed at `<= 1.59 GiB`.

---

## 6. Offline Reproducibility Commands

All frozen code, corpus panels, raw measurements, scorecards, and all `60` retained certificates (`35` hard + `25` ordinary) are committed in this directory:

```bash
cd projects/algorithm_solver/literals/capacity-hybrid-certificate-v1
shasum -a 256 -c SHA256SUMS-CODE
shasum -a 256 -c SHA256SUMS-CORPUS
python3 -B score.py --measurements fresh-measurements-hard.json --instances instances-hard.json --cert-dir fresh-certificates-hard --reverify
python3 -B score.py --measurements fresh-measurements-ordinary.json --instances instances-ordinary.json --cert-dir fresh-certificates-ordinary --reverify
```
