# Asymmetric Option B Public Development Family (`asymmetric_context_dev`)

Date: 2026-11-30 (UTC)
Status: **Frozen fixed comparator on CPU BEFORE independent sealed holdout authoring (`SHA256SUMS-OPTION-B-SCORER-FREEZE` 14/14 intact; `SHA256SUMS-OPTION-B-ASYMMETRIC-COMPARATOR-FREEZE` 7/7 verified; `jupiter` parked; `$0` GPU spend; sealed holdout deferred).**
Code, freeze & receipt: [`OPTION_B_ASYMMETRIC_COMPARATOR_FREEZE.md`](OPTION_B_ASYMMETRIC_COMPARATOR_FREEZE.md), [`SHA256SUMS-OPTION-B-ASYMMETRIC-COMPARATOR-FREEZE`](SHA256SUMS-OPTION-B-ASYMMETRIC-COMPARATOR-FREEZE), [`option_b_asymmetric_dev.py`](option_b_asymmetric_dev.py), [`option_b_asymmetric_baselines.py`](option_b_asymmetric_baselines.py), [`run_asymmetric_dev_audit.py`](run_asymmetric_dev_audit.py), [`asymmetric_dev_audit_receipt.json`](asymmetric_dev_audit_receipt.json), [`test_asymmetric_dev.py`](test_asymmetric_dev.py).

---

## 1. Structural Design (Fixing the `pipeline_synth_dev` Zero-Headroom Failure)

As documented in [`CORRECTION_PIPELINE_SYNTH_DEV.md`](CORRECTION_PIPELINE_SYNTH_DEV.md), `pipeline_synth_dev` was solved `128/128` (`1.37 s`) by [`pipeline_synth_fixed_128_baseline.py`](pipeline_synth_fixed_128_baseline.py) because both agents saw `buggy_source`, Sender A saw verifier inputs, and public rules published a `16`-bit coupled catalog.

`asymmetric_context_dev` removes all three shortcuts while keeping the frozen Option B scorer (`budget_runner.py`, `channels.py`, `prompt_isolation.py`, `shuffle_controls.py` — `14/14` `SHA256SUMS-OPTION-B-SCORER-FREEZE`) bit-for-bit untouched:

1. **Strict asymmetric visibility (ONLY Receiver B sees surrounding code):**
   - Sender A sees ONLY a uniform public black-box interface stub (`def run_pipeline(xs): ...`, identical across all 8 groups — no group-identifying `fn_name`) and `16` diagnostic observations (`12` publicly agreed `PUBLIC_DIAGNOSTIC_INPUTS` + `4` case-specific runtime calls).
   - Receiver B sees the complete surrounding Python module (`_pre_transform`, buggy `_mid_core`, `_post_transform`, `run_pipeline`) and `PUBLIC_DIAGNOSTIC_INPUTS` inside `INSTRUCTIONS:`, byte-identical within each group (`g00..g07`) and distinct across groups (`8/8` distinct rendered pre-message B views).
   - Enforced by `assert_asymmetric_visibility(task)` directly on rendered prompts (`0` surrounding-code leaks into A, `0` diagnostic-trace leaks into B).
2. **Verifier exercises strictly fresh inputs separate from diagnostic inputs:**
   - Every task enforces `set(diagnostic_inputs).isdisjoint(set(FRESH_VERIFIER_INPUTS))` (`12` `PUBLIC_DIAGNOSTIC_INPUTS` + `4` runtime calls vs `26` fresh unseen verifier test lists; mid/high diagnostic scalars also disjoint from multi-element verifier scalars).
3. **Unindexable public repair grammar (`2^37` public triples) + constructive `>= 12`-bit minimum proof:**
   - Public rules specify a `24`-bit 3-stage `_mid_core(u)` grammar (`16,777,216` legal repairs) and a `13`-bit surrounding `(_pre_transform, _post_transform)` space (`8,192` wrappers) -> `37` public bits (`137.4 billion` triples), with NO published sub-manifold formula.
   - Constructive proof (`prove_asymmetric_12bit_minimum_on_fresh_inputs()`): under ONE byte-identical rendered B view (`asym_dev_g00`), **`4,096 / 4,096`** repairs are pairwise mutually incompatible strictly on the **`26` fresh verifier inputs** ($\chi(G) \ge 4,096$, strict `>= 12`-bit minimum, verified in `0.060 s`).
4. **Non-memorizing identifiability check (zero access to `FRESH_VERIFIER_INPUTS`):**
   - Purely from the `12` `PUBLIC_DIAGNOSTIC_INPUTS` + B's surrounding code, fresh-verifier behavior is uniquely determined on **`28/32` (`87.5%`)** of 1-site tasks (among all `1,341` 1-site repairs) and **`64/64` (`100.0%`)** of 3-site tasks (among all `16,384` active 14-bit sub-manifold 3-site repairs).

---

## 2. CPU Benchmark: 20-Bit Public-Diagnostic Fingerprint Comparators vs Harness Capacity Check

Every non-silence arm receives the identical public rules, `AllowedTools(allow_candidate_exec=True)`, strict `20` payload bits (`2^20` codewords) in `3` serialized bytes (`24` wire bits), reset-charged `60 s` wall cap, and `200` verifier calls. **Every fixed comparator decoder receives ZERO evaluation answers and ZERO verifier inputs.**

| Arm (`asymmetric_context_dev`, `128` Tasks) | Wire (Payload) | Wall (`s`) | Solved (`/128`) | 1-Site (`/32`) | 2-Site (`/32`) | 3-Site (`/64`) | Status |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `silence_0b` | `0.0b` (`0b`) | `0.03` | `0/128` (0.0%) | `0/32` | `0/32` | `0/64` | Receiver-only floor |
| `fixed_public_rule_indexer_20b` | `24.0b` (`20b`) | `0.15` | `0/128` (0.0%) | `0/32` | `0/32` | `0/64` | Deployable fixed |
| `fixed_coordinate_free_summary_20b` | `24.0b` (`20b`) | `1.48` | `2/128` (1.6%) | `2/32` | `0/32` | `0/64` | Deployable fixed |
| `fixed_two_witness_20b` | `24.0b` (`20b`) | `0.16` | `3/128` (2.3%) | `3/32` | `0/32` | `0/64` | Deployable fixed |
| `fixed_witness_plus_delta_20b` | `24.0b` (`20b`) | `0.27` | `6/128` (4.7%) | `6/32` | `0/32` | `0/64` | Deployable fixed |
| `fixed_single_witness_20b` | `24.0b` (`20b`) | `0.24` | `12/128` (9.4%) | `12/32` | `0/32` | `0/64` | Deployable fixed |
| `fixed_public_diag_fp20_1site` | `24.0b` (`20b`) | `0.43` | `31/128` (24.2%) | `31/32` | `0/32` | `0/64` | Deployable fixed (Tier 1) |
| `fixed_public_diag_fp20_1_2site` | `24.0b` (`20b`) | `19.95` | `63/128` (49.2%) | `31/32` | `30/32` | `2/64` | Deployable fixed (Tier 1+2) |
| **`fixed_public_diag_fp20_1_2_3site`** | `24.0b` (`20b`) | **`50.63`** | **`67/128` (52.3%)** | **`31/32`** | **`30/32`** | **`6/64`** | **Strongest frozen fixed comparator** |
| `asymmetric_slepian_wolf_5x16_positive_control` | `24.0b` (`20b`) | `0.05` | `128/128` (100.0%) | `32/32` | `32/32` | `64/64` | Lookup-table harness-capacity check ONLY (non-deployable) |
| `asymmetric_slepian_wolf_4x32_positive_control` | `24.0b` (`20b`) | `0.09` | `128/128` (100.0%) | `32/32` | `32/32` | `64/64` | Lookup-table harness-capacity check ONLY (non-deployable) |

---

## 3. Search Volume & Multi-Match Collision Telemetry (`fixed_public_diag_fp20_*`)

Sender A hashes the `12` expected outputs observed on `PUBLIC_DIAGNOSTIC_INPUTS` into `20` payload bits (`sym_5x16_wire24b`; unit tests also confirm exact parity on `sym_4x32_wire24b`). Receiver B simulates plausible repairs hierarchically by edit distance from `buggy_mid` using ONLY B's visible surrounding code and `PUBLIC_DIAGNOSTIC_INPUTS` under the reset-charged `60 s` budget (`0` wall aborts, `0` budget-exhausted cases across all runs and shuffles), collecting **all** matching candidates inside the matched tier and submitting the deterministic midpoint match `matches[len(matches) // 2]`:

| Comparator | Total Candidates Searched | Mean / Case (Min .. Max) | Unique Match (`=1`) | Multiple Matches (`>1`) | Zero Matches (`=0`) | Mean Matches (When `>1`, Max) | False Tier-2 Hijacks on 3-Site | Pure 20-Bit Hash Collision Cases |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `fixed_public_diag_fp20_1site` | `171,648` | `1,341.0` (`1,341 .. 1,341`) | `27/128` (21.1%) | `5/128` (3.9%) | `96/128` (75.0%) | `13.20` (`23`) | `0/64` (0.0%) | `0/128` (`0` extra) |
| `fixed_public_diag_fp20_1_2site` | `32,944,032` | `257,375.2` (`1,341 .. 342,720`) | `56/128` (43.8%) | `27/128` (21.1%) | `45/128` (35.2%) | `8.52` (`23`) | `17/64` (26.6%) | `23/128` (`63` extra) |
| **`fixed_public_diag_fp20_1_2_3site`** | **`68,195,232`** | **`532,775.2` (`1,341 .. 1,126,080`)** | **`64/128` (50.0%)** | **`40/128` (31.2%)** | **`24/128` (18.8%)** | **`7.20` (`23`)** | **`17/64` (26.6%)** | **`39/128` (`89` extra)** |

### Per-Site Breakdown for Strongest Frozen Comparator (`fixed_public_diag_fp20_1_2_3site`)

| Site Bucket | Solved | Candidates Searched (Mean/Case) | Unique (`=1`) | Multi (`>1`, Mean / Max) | Zero (`=0`) | Matched Tier Distribution | Collision Origin Breakdown |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `1_site` (`32`) | **`31/32` (96.9%)** | `42,912` (`1,341.0`) | `27/32` (84.4%) | `5/32` (15.6%, `13.20` / `23`) | `0/32` | `tier1: 32` | `32/32` target found; `5/32` behavioral equiv on public probes (`61` extra); **`0/32` hash collisions** |
| `2_site` (`32`) | **`30/32` (93.8%)** | `10,967,040` (`342,720.0`) | `15/32` (46.9%) | **`17/32` (53.1%, `7.06` / `22`)** | `0/32` | `tier2: 32` | `32/32` target found; `14/32` behavioral equiv (`96` extra); **`6/32` hash collisions** (`7` extra) |
| `3_site` (`64`) | **`6/64` (9.4%)** | `57,185,280` (`893,520.0`) | `22/64` (34.4%) | **`18/64` (28.1%, `5.67` / `21`)** | `24/64` (37.5%) | `tier2: 19, tier3: 21, none: 24` | `3/64` true target hit in Tier 3 (+ `3` equiv); **`17/64` (26.6%) false Tier-2 hash hijacks**; **`33/64` (51.6%) hash collisions** (`82` extra) |

### Why the 20-Bit Public-Diagnostic Fingerprint Hits a Principled Ceiling on 3-Site Repairs

1. **Exhaustive 1-site + 2-site simulation works extraordinarily well (`61/64 = 95.3%` across 1- and 2-site repairs):** raising the strongest fixed baseline from `12/128` (`9.4%`) to **`67/128` (`52.3%`)** under the reset-charged `60 s` budget (`68.2 million` candidates simulated, `0` timeouts).
2. **Two compounding information-theoretic walls cap 3-site compositional repairs (`6/64 = 9.4%`):**
   - **Tier-2 false collision hijack rate:** Exhaustively checking `341,379` 2-site repairs against a `20`-bit hash generates `341,379 / 2^20 = 0.326` expected false collisions per task -> theoretical hijack rate `1 - exp(-0.326) = 27.8%`, matching the observed **`17/64` (`26.6%`)** false Tier-2 hijacks on 3-site tasks.
   - **Combinatorial space & Pigeonhole wall:** The public 3-site grammar contains `16,434,492` repairs. Even with **infinite CPU** searching all `16,434,492` 3-site repairs with zero Tier-2 hijacks, a `20`-bit fingerprint yields `16,434,492 / 2^20 = 15.67` false hash collisions per bin (`~1 / 16.67 = 6.0%` expected accuracy, i.e., `~4/64`). Under `60 s`, `fixed_public_diag_fp20_1_2_3site` already reaches **`6/64` (`9.4%`)**, right at the Pigeonhole limit.

---

## 4. Controls and Explicit Scientific Scope

- **Dual Shuffle Controls (`0` dropped items, `0` budget-exhausted cases):**
  - `fixed_public_diag_fp20_1_2_3site`: unconditional `5.5%` (`45.36 s`, `0` drops) | changed-payload stress `0.0%`, changed subset `0.0%` (`47.67 s`, `100.0%` coverage, `0` unavoidable collisions, `0` drops).
  - `asymmetric_slepian_wolf_5x16_positive_control`: unconditional `6.2%` (`1/16 = 6.25%` chance, `0` drops) | changed-payload stress `0.0%` (`100.0%` coverage, `0` drops).
- **Stateless-Session Canaries:** All 11 arms (including `fixed_public_diag_fp20_*` on both `5x16` and `4x32`) pass `run_stateless_session_canary`.
- **Non-Overclaiming Disclaimer:**
  - `asymmetric_slepian_wolf_5x16_positive_control` and `asymmetric_slepian_wolf_4x32_positive_control` build a task-to-codeword lookup table before inference; they are **harness-capacity checks ONLY** (non-deployable, NOT a deployable codec or learned result).
  - The **`+47.7 pp`** gap above `fixed_public_diag_fp20_1_2_3site` (`67/128 = 52.3%` vs `128/128 = 100.0%`) is **verified room to improve on this development family — NOT a learned result**.
  - **Both learned Rung 2** (predicting when communication pays without explicit `SELF_CONTAINED_SPEC` spoiler markers) **and learned Rung 3** (a learned pair outperforming the frozen `fixed_public_diag_fp20_1_2_3site` comparator on fresh sealed holdout families) **remain open**.
  - `jupiter` remains parked (`$0` GPU spend), and independent sealed holdout authoring remains deferred until this frozen comparator is reviewed.
