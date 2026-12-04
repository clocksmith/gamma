# Preregistration: Six-Bit Rung 3 (Matched Subspace Ablation) & Rung 4 (Repository-Scale Capability)

Date: 2026-12-04 (UTC)
Scope: Additive experiment in `gamma/projects/algorithm_solver/literals/capacity-hybrid-certificate-v1/`.
Frozen baseline integrity: **No frozen file in `SHA256SUMS-CODE` or `SHA256SUMS-CORPUS` is modified.**

---

## 1. Exact Problem & Soundness Contract

Given a fixed corpus, find the smallest dictionary that reconstructs every file byte for byte. Single Unicode code points are exempt from the sharing rule. Longer entries must occur in at least two distinct files and fit within 160 UTF-8 bytes. No entry may be an entire input file. If a pair of adjacent code points occurs in only one file, no shared entry can span that pair, so the segmentation must cut between them.

- An **independently certified `YES`** at budget $K$ requires an archived dictionary $D$ with $|D| \le K$ verified by `verify_independent.py` with a valid segmentation reconstructing every file byte for byte under the same rules.
- An **independently certified `NO`** at budget $K$ requires an archived impossibility proof (block rank, disjoint-position packing, Lemma 2 potential certificate, or defect tree) verified by `verify_independent.py` within the `30 s` cap to prove no dictionary of size $K$ or smaller can reconstruct the corpus under the same rules.
- An **independently certified exact minimum** at $K$ requires **both** a retained, verified $K$-entry dictionary and a retained, verified proof that no dictionary of size $K-1$ or smaller can do so, emitted during the timed run.
- **Restricted solver soundness invariant:** A restricted solve (e.g., Flow MILP restricted to subspace candidate set `p_tids`) may supply **`YES` witnesses only**. Its infeasibility or dual bound counts as a lower bound **only** if the restriction is proved to preserve feasibility at the tested budget (never adopted from restricted Flow MILP).

---

## 2. Primary Metrics & Accounting

- **Primary metric:** Number of **independently certified exact minima** (`checked_exact_count`).
- **Secondary metric (reported separately):** Independently certified settled canonical budget questions (`checked_settled_q`), so multiple budget hits on one corpus never inflate the exact-minimum count.
- **Resource accounting:** Candidate generation, forced-cut preprocessing, defect-context construction, and subspace projection are all charged inside each arm's single-core wall-clock cap (`60 s`) and soft RAM cap (`4096 MiB`). Independent verification time is measured and reported separately.

---

## 3. Matched Comparisons (No Cross-Pair Confounds)

Four arms run under identical Stage 1 (packing + fast Lagrangian + HiGHS root LP) and Stage 3 (Lagrangian refinement + unrestricted HiGHS MILP fallback), with **100% dictionary and certificate retention on disk**:

1. **Arm A (`baseline_unrestricted`):** Unrestricted baseline (Stage 1 + Stage 3).
2. **Arm B (`unranked_primal` — matched control for C):** Stage 2 runs the exact same Lagrangian primal dictionary search (`time_budget_s = min(2.0, rem*0.25)`, `extract_primal=True`) **with the rank filter removed** (`allowed_tids=None`).
3. **Arm C (`ranked_primal` — matched against B):** Stage 2 runs mandatory-cut `E(0)` + `beam=1` subspace dive (up to 3 steps, zero branching) and passes `allowed_tids=p_tids` to the exact same Lagrangian primal search.
4. **Arm D (`subspace_milp` — matched against A):** Stage 2 computes `p_tids` (charged to total budget) and runs HiGHS Flow MILP restricted to `p_tids` (`YES` witnesses only), using the exact same Flow MILP formulation and solver settings as Arm A.

**Only matched comparisons count:**
- **`C vs. B`** isolates the algebraic rank filter inside primal dictionary search.
- **`D vs. A`** isolates the algebraic rank filter inside Flow MILP.
- `D vs. B` is never used to claim an algebraic advantage.

---

## 4. Two-Stage Execution & Kill Rules

### Stage I — 23-Corpus Screen (Pilot Scope)
- **Manifest pinned as-is:** Exact 23 baseline-open corpora from the 73-corpus set (`H04`, `H07`, `H09`, `H10`, `H16`, `H18`, `H21`, `H22`, `H23`, `H25`, `H28`, `H32`, `H33`, `H34`, `H36`, `H39`, `H40`, `OD04`, `OF02`, `OF03`, `OF06`, `OF12`, `OF13`), which already include all 10 corpora behind the 12 new budget answers. **Use this manifest as-is; no extra winner batch, and do not substitute the 13 budget questions that remained open after the new solver ran.**
- **Hard serial cap:** `23 x 4 x 60 s = 92 min` worst-case (parallelizable across isolated single-core workers, or serial if verifying strict wall-time).
- **Kill rule:** If neither `C > B` nor `D > A` achieves at least `+3` additional independently certified exact minima (or `+5` additional independently certified settled budgets) on the 23 corpora, **stop chasing Rung 3 with these methods**, complete full witness retention on the remaining 50 corpora to clean up Table 1, and publish as **Rung 2**.

### Stage II — Fresh Unseen Panels (run ONLY if Stage I passes)
1. **Rung 3 — Held-out panel:** Freeze a new held-out multi-language panel with no repositories in common with development (disjoint from all seen dev and 73-corpus repositories, including Python, C/C++, Rust, Go, TypeScript) before running any arm. Compare the same dictionary search with vs. without rank guidance (`C vs. B`) and the same flow MILP with vs. without the subspace restriction (`D vs. A`). The primary metric is the number of independently certified minima under equal time and memory limits, including preprocessing. A restricted solve's infeasibility counts as a lower bound only if the restriction is proved to preserve feasibility at the tested budget. Pass requires `C > B` or `D > A` on independently certified minima with `0` contradictions.
2. **Rung 4 — Repository-scale panel:** Freeze a panel of 20–30 large repositories (200–2,000 files each) strictly by size and inclusion rules *before* testing. Separate trivial `rank == |Sigma|` matches from genuinely hard repositories (`r < |Sigma|`). Compare against both:
   - `cheap_control`: block rank paired with a greedy dictionary (no subspace search),
   - `baseline_milp`: the strongest unrestricted exact solver (including with more time and memory — e.g., `3x` time / `2x` RAM — on open hard repos),
   - `ranked_primal` (`C`) and `subspace_milp` (`D`).
   - Test whether the method closes gaps that both controls leave open, including when the exact solver gets more time and memory. Every reported minimum ships with its witness and impossibility certificate for verification without rerunning the solver; phrase baseline failures as *"couldn't certify under these limits."*
3. **Rung 2 fallback:** If comparative gains do not hold, the paper remains a **Rung 2** result on bounds and certificates for minimum shared string cover.

---

## 5. v2 Amendment & v1 Invalidation (2026-12-04)

### Protocol Change Timeline & Provenance
- **2026-12-04T19:25Z–20:17Z UTC (v1, INVALID):** Initial 4-arm protocol (`A_baseline_unrestricted`, `B_unranked_primal` with `allowed_tids=None`, `C_ranked_primal`, `D_subspace_milp`) ran via `run_matched_rung3_screen.py` and produced `matched-rung3-screen-receipt.json` (completed `2026-12-04T20:17Z UTC`). Partial pre-crash artifacts were pushed in commit `f7eeff94f`.
- **2026-12-04T20:32Z UTC (Confound Identified & v1 Invalidated):** Audit of frozen `baseline_common.py:549-552` revealed `allowed_tids=None` (`B`) vs `allowed_tids != None` (`C`) caused `B` to skip `prune_dictionary` whenever `len(used_tids) >= |Sigma|`. Passing `allowed_tids=ALL` reproduced all `10/10` v1 `C vs. B` wins (`0` true algebraic lift). **`matched-rung3-screen-receipt.json` (v1) is MARKED INVALID** and retained solely as a historical audit record.
- **2026-12-04T20:54Z–21:15Z UTC (v2, Current):** Updated protocol to the 5-arm v2 screen (`run_matched_rung3_screen_v2.py`), fixing `B_unranked_primal_fixed` (`allowed_tids=ALL`), adding matched non-algebraic control `B_freq_cover`, and upgrading `D_nullspace_cover` (`solve_subset_flow_milp` targeting `Sigma_out` with `E(0)`). Stage I v2 completed `2026-12-04T21:15Z UTC` (`matched-rung3-screen-v2-receipt.json`, `matched-screen-artifacts-v2/`, `0` contradictions).

### Reduced Nullspace-Cover MILP Soundness Wording
- The reduced MILP searches for a dictionary that keeps the in-span singletons and covers the remaining characters with shared fragments. **Do not claim every rank-optimal dictionary has that form.**
- A verified full-corpus witness at block rank proves an exact minimum; **failure of this restricted search does not prove anything is impossible** (`YES` witnesses only, never adopted as a lower bound).

### v2 Matched 5-Arm Protocol (Stage I, 23 Baseline-Open Corpora As-Is)
All five arms share identical Stage 1 (`packing` + `lagrangian_fast` + `highs_root_lp`) and Stage 3 (`lagrangian_refine` + `highs_mip`), `60 s` single-core wall cap, `4096 MiB` soft RAM cap, `100%` disk retention, and independent verification via `verify_independent.py`:

1. **`A_baseline_unrestricted`**: Unrestricted baseline (Stage 1 + Stage 3).
2. **`B_unranked_primal_fixed`**: Same Stage 2 Lagrangian primal search as `C` with `allowed_tids = set(range(pre["num_tokens"]))` (zero rank filter, confound eliminated).
3. **`C_ranked_primal`**: Stage 2 subspace-filtered Lagrangian primal search (`allowed_tids = p_tids`), verifying `C vs. B_fixed` confound removal.
4. **`B_freq_cover` (matched non-algebraic control for `D_nullspace_cover`)**: Stage 2 runs the exact same joint non-overlapping block-flow cover MILP (`solve_subset_flow_milp`, same minimal-span deduplication, `max_multi_tokens = 20_000`, same time budget `min(rem * 0.35, 15.0)`, same full-corpus reconstruction/pruning, `YES` witnesses only) on the rarest `min(len(non_pinned), max(4, min(2 * d + 2, 16)))` non-pinned characters, with **no** nullspace filter (`tok_filter_fn = None`).
5. **`D_nullspace_cover`**: Stage 2 computes the left nullspace $N(B^T)$ directly from `pre["rref_rows"]` (wall/RAM charged), sets `target_chars = Sigma_out = {ch : N[ch] != 0}` and `tok_filter_fn = E(0)`, and runs the **exact same** `solve_subset_flow_milp` (`YES` witnesses only).

### Stage I v2 Pass Bar & Frozen Stage II Reporting Contract (Fixed Before Stage II)
- **Stage I pass bar:** `D_nullspace_cover` must beat `A_baseline_unrestricted`, `B_unranked_primal_fixed`, and `B_freq_cover` by at least **`+3` independently certified exact minima** (or **`+5` independently certified settled budgets**) with **`0` contradictions** before freezing the Stage II held-out panel.
- **Stage II stratification & head-to-head reporting (fixed up front):**
  1. Report Stage II results **both overall and stratified by nullity with fixed cutoff `d <= 6` vs. `d > 6`**.
  2. Report **head-to-head per-corpus win / loss / tie counts for `D_nullspace_cover` vs. `B_freq_cover`** (and vs. `A_baseline_unrestricted` / `B_unranked_primal_fixed`), explicitly showing where each arm wins rather than totals alone.
  3. Keep claims strictly within the supported regime: if comparative gains hold only for `d <= 6`, report that narrower boundary explicitly rather than claiming improvement across arbitrary corpora.
  4. Do not rewrite the manuscript around a Rung 3 win until the frozen held-out Stage II panel passes.
