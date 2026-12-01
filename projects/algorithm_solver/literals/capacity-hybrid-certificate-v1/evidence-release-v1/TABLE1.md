# Derived Table 1 and Checker-Timeout Ledger (`per-budget-evidence-index.json`)

Derived strictly from `per-budget-evidence-index.json` via solver-free stdlib verification (`verify_independent.py`).

- **Preregistered lower-bound target:** MISSED (`0/40` hard corpora lifted vs `>= 5/40` target). Proof-tree search alone (`r3_gated_tree_dual_only_no_primal`) matched `r3_baseline_only`'s historical `200/225` and added `0` lower-bound decisions.
- **Missing baseline witnesses:** Original worker runs (`run.py:504`) verified non-singleton baseline dictionaries in memory and discarded their word lists, leaving `51` historical baseline `YES` verdicts (`26` historical exact minima) as `solver_verdict_only`.
- **Recovered 12 gains:** Targeted construction on ONLY the `10` winning pinned corpora recovered archived `regenerated_witness` dictionaries for all `12` newly settled decision IDs (including `H36@75`, `H36@76`, `H36@77`), raising independently checked answers from `149` to `161` (`+12`) and checked exact minima from `24` to `30` (`+6`).
- **Censored / timeout policy:** A checker timeout (`>30 s`) or missing verification is NEVER counted as a `NO`.

## Table 1 (73 Corpora, 225 Canonical Budget Questions)

| Arm | Checked YES (sing. + regen.) | Checked NO (rank + cert) | Solver-only (hist.) | Timeouts | Checked Ans. | Checked Exact (`/73`) | Hist. Ans. (`YES/NO`) | Hist. Exact (`/73`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Nothing (baseline) (`r3_baseline_only`) | 56 (56+0) | 93 | 51 (51Y/0N) | 0 | 149 | 24 | 200 (107/93) | 50 |
| Proof search only (`r3_gated_tree_dual_only_no_primal`) | 56 (56+0) | 86 | 58 (51Y/7N) | 0 | 142 | 24 | 200 (107/93) | 50 |
| Build in the original space (`r3_primal_e0_zero_branch`) | 66 (56+10) | 86 | 57 (51Y/6N) | 0 | 152 | 30 | 209 (117/92) | 56 |
| Also follow a forced extension (`r3_primal_unitprop_zero_branch`) | 67 (56+11) | 86 | 58 (51Y/7N) | 0 | 153 | 30 | 211 (118/93) | 56 |
| Follow one path, no backtracking (`r3_primal_beam1_dive_no_tree`) | 68 (56+12) | 86 | 58 (51Y/7N) | 0 | 154 | 30 | 212 (119/93) | 56 |
| Build dictionaries and branch (`r3_baseline_plus_gated_tree`) | 68 (56+12) | 93 | 51 (51Y/0N) | 0 | 161 | 30 | 212 (119/93) | 56 |

*Note on the 4 ablation rows:* `ablate_primal_isolation.py:445` did not persist separate per-arm certificate files for the 3 non-`SKIP_TREE` open corpora with `lb > rank` (`H28`, `H33`, `H40`, totaling `7` NO questions — or `6` in `r3_primal_e0_zero_branch` where `H28@72` remained open). Strictly per-arm those `6`–`7` NO verdicts are classified as `solver_verdict_only`, though identical frozen baseline certificates (`H28: 73`, `H33: 109`, `H40: 70`) are retained and checked under `r3_baseline_only`.

## Distinct Checker-Cap Timeouts (`>30 s` Verification Cap, Rung 2 Arms Only)

| Corpus | Arm | Method | Nodes | Claimed LB | Rank | Frozen Verify (`s`) | Replay Verify (`s`) | Censored Budgets (NOT counted as NO) | What Can Be Verified |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `H10` | `r2_always_tree` | `hybrid_tree(L1,branch,stuck)` | 86 | 82 | 78 | 40.49 | 39.66 | H10@78, H10@79, H10@80, H10@81 | rank=78; r2_gated also >30s cap; r3_base LB=84 (lagrangian-dual, 0.145s) |
| `H35` | `r2_always_tree` | `hybrid_tree(L1)` | 1 | 38 | 36 | 32.83 | 35.16 | H35@36, H35@37 | rank=36; r2_gated LB=37 (0.053s); r3_base LB=44 (lagrangian-dual, 0.077s) |
| `OF02` | `r2_always_tree` | `hybrid_tree(L1)` | 1 | 27 | 25 | 39.29 | 43.45 | OF02@25, OF02@26 | rank=25; r2_gated LB=26 (0.061s); r3_base LB=35 (lagrangian-dual, 0.094s) |
| `OF03` | `r2_always_tree` | `hybrid_tree(L1)` | 1 | 34 | 32 | 45.43 | 48.48 | OF03@32, OF03@33 | rank=32; r2_gated LB=33 (0.114s); r3_base LB=54 (lagrangian-dual, 0.250s) |
| `H10` | `r2_gated_tree` | `hybrid_tree(L1,branch,stuck)` | 86 | 82 | 78 | 40.53 | 41.55 | H10@78, H10@79, H10@80, H10@81 | rank=78; r2_gated also >30s cap; r3_base LB=84 (lagrangian-dual, 0.145s) |
