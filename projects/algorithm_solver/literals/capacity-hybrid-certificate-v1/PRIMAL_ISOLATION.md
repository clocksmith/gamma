# Six-Bit Primal Dictionary Isolation (`capacity-hybrid-certificate-v1`)

Date: 2026-11-29 (UTC)
Frozen baseline integrity: [`SHA256SUMS-CODE`](SHA256SUMS-CODE) and [`SHA256SUMS-CORPUS`](SHA256SUMS-CORPUS) **untouched and 100% verified**.
Additive script & receipt: [`ablate_primal_isolation.py`](ablate_primal_isolation.py), [`primal-isolation-receipt.json`](primal-isolation-receipt.json).
Spend: **$0** (local CPU only; zero GPU spend).

---

## Key Finding: 100% (`12/12`) of the Rung 3 Gain Comes from Branch-Free Subspace Primal Construction, Not Defect-Tree Branching

Six-Bit's earned CPU result on the 73-corpus (`225` canonical budget question) fresh panel stands: `r3_baseline_plus_gated_tree` raised certified decisions from **`200/225` to `212/225`** (`50/73` -> `56/73` exact minima), with all `+12` wins from independently replayed feasible dictionaries and `0` new certified lower-bound wins.

To isolate **primal dictionary construction** from **defect-tree branching** before crediting the tree, we ran four additive arms in fresh single-core isolated subprocesses across all `23` baseline-open fresh corpora under the exact same hard caps (`60 s` wall limit, `4096 MiB` soft memory cap, independent verification via [`verify_independent.py`](verify_independent.py), `0` contradictions):

| Arm (73 Corpora, 225 Canonical Questions) | Settled Q (`/225`) | Delta vs Base | Cert `NO` | Cert `YES` | Exact (`/73`) | Branching / Proof Tree? |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `r3_baseline_only` (frozen) | 200 | +0 | 93 | 107 | 50 | None |
| `r3_gated_tree_dual_only_no_primal` (ablation) | **200** | **+0** | **93** | **107** | **50** | Full gated defect tree (`extract_primal=False`) |
| `r3_primal_e0_zero_branch` (ablation) | **209** | **+9** | 92* | **117** | **56** | **ZERO** (`E(0)` primal only) |
| `r3_primal_unitprop_zero_branch` (ablation) | **211** | **+11** | **93** | **118** | **56** | **ZERO** (`E(0)` + forced `q==1` unit prop only) |
| `r3_primal_beam1_dive_no_tree` (ablation) | **212** | **+12** | **93** | **119** | **56** | **ZERO** (`beam=1` greedy subspace dive, no tree) |
| `r3_baseline_plus_gated_tree` (frozen) | 212 | +12 | 93 | 119 | 56 | Full gated defect tree + primal extraction |

*\*Note on `H28` in `r3_primal_e0_zero_branch`:* spending `3.55 s` constructing the defect context on `H28` (where `E(0)` has 94 stuck occurrences) left slightly less time for Stage 3 Lagrangian refinement, finishing at `[72, 78]` instead of `[73, 78]` (`-1` `NO` question under the `60 s` cap) while gaining `+10` primal `YES` questions (`+9` net).

## Exact Attribution of All 12 Newly Settled Certified Decisions

1. **Pure zero-defect `E(0)` primal dictionary construction (`10/12` primal `YES` wins, `6/6` exact minima):**
   - `H07` (`[81, 82] -> [81, 81]`, +1), `H18` (`[73, 74] -> [73, 73]`, +1), `H25` (`[81, 82] -> [81, 81]`, +1), `H32` (`[80, 81] -> [80, 80]`, +1), `H36` (`[75, 78] -> [75, 75]`, +3), `OF13` (`[75, 76] -> [75, 75]`, +1), plus open upper-bound tightenings `OF06` (`[208, 211] -> [208, 210]`, +1) and `OF12` (`[74, 76] -> [74, 75]`, +1).
   - Zero branching, zero unit propagation, zero proof tree.
2. **Deterministic forced `q == 1` unit propagation + primal construction (`+1/12`):**
   - `H40` (`[70, 75] -> [70, 72]`, +1): `E(0)` had `4` stuck occurrences whose best occurrence had a unique forced extension (`q = 1`), yielding a size-`72` dictionary with zero branching choice.
3. **Single-path greedy subspace dive `beam = 1` + primal construction (`+1/12`):**
   - `H33` (`[109, 112] -> [109, 110]`, +1): `2` single-path greedy steps picking the child with minimum remaining stuck occurrences (`beam = 1`, zero branching/backtracking, zero proof tree) reached an unstuck subspace yielding a size-`110` dictionary.
4. **Defect-tree branching + dual lower-bound proofs alone (`0/12`):**
   - `r3_gated_tree_dual_only_no_primal` reproduced `r3_baseline_only`'s exact `200/225` (`+0` settled decisions, `0` new lower bounds, `0` new exact minima) while increasing open-corpora wall time from `604.9 s` to `850.0 s`.

*Note on wall-clock comparability:* `r3_baseline_plus_gated_tree` (`526.6 s` open-corpora wall time) was measured in the frozen batch with fewer concurrent background processes than this additive run (`710.6 s` open-corpora wall time for `r3_primal_beam1_dive_no_tree`, which ran concurrently with cooperative-repair CPU test execution). Wall-time comparison therefore remains anchored to the frozen isolated batch; mechanism attribution (`200` vs `209` vs `211` vs `212` out of `225`) is invariant.

## Language Headroom vs. Transfer and Rung 2 Tradeoff

- **Language split on the `25` baseline-open canonical budget questions:** `22` JavaScript (`12` closed -> `10` remaining open) and `3` Python (`Pygments`, `0` closed -> `3` remaining open), separating low non-JS opportunity (`3` queries) from observed non-transfer (`0/3` on `Pygments`).
- **Rung 2 benefit and price (`40` hard groups in `fresh-measurements-hard.json`):**
  - `4` `Day.js` hard groups: `16.97 s` gated (`7` questions settled) vs `133.35 s` always searching (`10` settled) — saves `116.38 s` on heavy-tail stalls at a cost of `3` missed settlements.
  - Other `36` hard groups: `46.27 s` gated (`101` settled) vs `47.14 s` always searching (`100` settled).

## Scope Boundary

- **Do not credit defect-tree branching for the Rung 3 gain (`200 -> 212`).** Credit belongs strictly to subspace-restricted primal dictionary construction (primarily zero-defect `E(0)` primal search, plus deterministic unit propagation / `beam=1` greedy subspace diving).
- **None of Six-Bit's solver or primal-subspace evidence transfers to learned communication.**
