# Stage II Held-Out Panel Pass Criteria & Reporting Contract (`rung3-heldout-v1`)

Date frozen: 2026-12-04 (UTC) — frozen and committed **before** launching job 1.
Solver invariant: Uses unchanged `../run_matched_rung3_screen_v2.py` (`ARMS`, worker logic, `verify_independent.py`, `60 s` wall cap, `4096 MiB` soft RAM cap). No solver or panel edits are permitted once job 1 begins.

---

## 1. Panel Scope & Wording Constraint
- **10 repositories were pinned** in `source-pins.json` across 5 languages (Python, TypeScript, Rust, Go, C/C++), completely disjoint from all prior development, delivery, and 73-corpus panels (`0` file hash overlap across `119` files).
- **9 repositories contributed instances** (`32` corpora total; `syn` yielded `0` non-saturated families out of its `15` eligible files in `src`).
- **Pre-run nullity split:** `27/32` corpora have low nullity (`d <= 6`) and `5/32` have `d > 6`. Because `27/32` are low-nullity, even a clean Stage II pass supports **a low-nullity method that transfers across repositories**, not a general win across arbitrary source code.

---

## 2. Metrics, Resource Accounting, and Proof Artifacts
- **Primary metric:** Number of **independently certified exact minima** (`checked_exact_minima`, where verified lower bound equals verified upper bound).
- **Secondary metric (reported separately):** Independently certified settled canonical budget questions (`checked_settled_budgets`).
- **Resource accounting:** Preprocessing, forced-cut block rank, left-nullspace projection, defect-context construction, and subset flow MILP are all charged inside each arm's `60 s` single-core wall-clock cap and `4096 MiB` soft RAM cap. Independent verification (`verify_independent.py`) runs separately.
- **Proof artifact retention:** Every claimed exact minimum must retain on disk:
  1. its verified `YES` dictionary witness (`stage2-artifacts/<arm>/<cid>.dict.json`), and
  2. its verified impossibility certificate (`stage2-artifacts/<arm>/<cid>.cert.json`) whenever `verified_lower_bound > block_rank`, or verified deterministic `block_rank` equality (`verified_lower_bound == block_rank`, where `verify_independent.py` and the shared block-rank verifier independently confirm `rank == verified_lower_bound`).

---

## 3. Explicit Stage II Pass Criterion (Frozen Pre-Run)
Stage II **passes** for `D_nullspace_cover` if and only if **all** of the following hold in the single un-tuned run:
1. **`0` contradictions** across all `32 x 5 = 160` jobs (`contradictions == 0`), and `100%` of claimed exact minima have complete retained proof artifacts on disk.
2. **`D_nullspace_cover` beats every frozen control** (`A_baseline_unrestricted`, `B_unranked_primal_fixed`, `C_ranked_primal`, and `B_freq_cover`) by **`>= +3` net independently certified exact minima** overall across the `32` corpora.
3. **Cross-repository transfer (no single-repo artifact):** `D_nullspace_cover` achieves positive net exact-minimum wins (`wins - losses > 0`) over `B_freq_cover` across **`>= 2` distinct repositories**. If gains come from only one repository, Stage II fails the cross-repository bar and that fact must be stated explicitly.

---

## 4. Mandatory Reporting Breakdowns
Every Stage II report and receipt (`stage2-heldout-receipt.json`) must include:
1. **Overall 5-arm totals** (`checked_exact_minima`, `checked_settled_budgets`, total wall time, total verification time, contradictions).
2. **Stratified by fixed pre-run nullity cutoff:** `d <= 6` (`n = 27`) vs. `d > 6` (`n = 5`).
3. **Paired head-to-head wins, losses, and ties (`D_nullspace_cover` vs. `B_freq_cover`, and vs. all other controls) by repository** (`9` contributing repositories) **and by corpus**, plus explicit reporting of open upper-bound wins by `B_freq_cover` (especially at `d > 6`) and by language.
