# Preregistration: Six-Bit Rung 3 (Matched Subspace Ablation) & Rung 4 (Repository-Scale Capability)

Date: 2026-12-04 (UTC)
Scope: Additive experiment in `gamma/projects/algorithm_solver/literals/capacity-hybrid-certificate-v1/`.
Frozen baseline integrity: **No frozen file in `SHA256SUMS-CODE` or `SHA256SUMS-CORPUS` is modified.**

---

## 1. Exact Problem & Soundness Contract

Given a corpus $T_1, \dots, T_m$ under the shared-entry rule (multi-character entries occur in $\ge 2$ files, $\le 160$ UTF-8 bytes, no whole file as an entry):
- An **independently certified `YES`** at budget $K$ requires an archived dictionary $D$ with $|D| \le K$ verified by `verify_independent.py` to spell every file byte-for-byte.
- An **independently certified `NO`** at budget $K$ requires an archived proof (block rank, disjoint-position packing, Lemma 2 potential certificate, or defect tree) verified by `verify_independent.py` within the `30 s` cap to prove $\text{opt} > K$.
- An **independently certified exact minimum** at $K$ requires **both** a retained, verified $K$-entry dictionary and a retained, verified proof that $K-1$ is impossible, emitted during the timed run.
- **Restricted MILP soundness invariant:** A Flow MILP restricted to subspace candidate set `p_tids` may supply **`YES` witnesses only**. Its solver infeasibility or dual bound is **never** counted as a certified or solver-reported lower bound.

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

### Stage I — 23-Corpus Screen (23 baseline-open corpora from the 73-corpus set, including all 10 original gaining corpora)
- **Hard serial cap:** `23 x 4 x 60 s = 92 min` worst-case (parallelizable across isolated single-core workers, or serial if verifying strict wall-time).
- **Kill rule:** If neither `C > B` nor `D > A` achieves at least `+3` additional independently certified exact minima (or `+5` additional independently certified settled budgets) on the 23 corpora, **stop chasing Rung 3 with these methods**, complete full witness retention on the remaining 50 corpora to clean up Table 1, and publish as **Rung 2**.

### Stage II — Fresh Unseen Panels (run ONLY if Stage I passes)
1. **Rung 3 — Repository-disjoint unseen panel:** Freeze a new multi-language panel (repositories completely disjoint from all seen dev and 73-corpus repositories, including Python, C/C++, Rust, Go, TypeScript) before running any arm. Pass requires `C > B` or `D > A` on independently certified exact minima with `0` contradictions.
2. **Rung 4 — Blind repository-scale panel:** Freeze a panel of 20–30 large repositories (200–2,000 files each) strictly by size and inclusion rules *before* testing. Separate trivial rank=alphabet matches from genuinely hard repositories (`r < |Sigma|`). Run:
   - `cheap_control`: block rank + trivial/greedy dictionary (no subspace search),
   - `baseline_milp` (plus a **generous baseline check** at `3x` time / `2x` RAM on open hard repos),
   - `ranked_primal` (`C`) and `subspace_milp` (`D`).
   - Report the full panel; count only independently certified exact minima; phrase baseline failures as *"couldn't certify under these limits."*
