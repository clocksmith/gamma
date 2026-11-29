# Development-Only Rung 2 Gating Rule Fit (`DEV_GATING_FIT.md`)

Date: 2026-11-28 (UTC) | Scope: **59 seen corpora of `capacity-ladder-v1` ONLY** (zero fresh packages opened or scored).
Frozen rule: [`frozen_gating_rule.json`](frozen_gating_rule.json) (SHA-256: `87b1ce92ab6cab1efac1c6f810020854993cae4af0d92becc1b1390be7d83492`).

> Note: `families/A08` is a worked example on seen data, **not** validation of the rule. Generalization is evaluated only once the separately frozen fresh panel (hard stratum + ordinary-directory stratum) is opened.

## Why Distinct Next Defect Subspaces (Not Raw Fragment Matches)

Across the 59 seen corpora (38 saturated `r == |Sigma|`, 15 rank-attained `OPT == r`, 6 with `OPT > r`),
the 2-ply probe separates tractable trees from exploding/dominated trees using **distinct next defect subspaces**
in `F_p^d / Phi` where raw fragment counts fail completely:

| Seen corpus (non-saturated, `OPT > r`) | `r` | `d` | Ladder interval | Ladder nodes | `stk1` | `q1` (subspaces) | `raw1` (fragments) | `p2all` | `maxq2` | `sumq2` | `raw2` | Rule from rank | Probe s |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | --- | ---: |
| `families/A15` | 78 | 1 | `79..79` | 1 | 8 | 1 | 210 | False | None | None | None | `TRY_DEEP_TREE` | 0.0002 |
| `public/P03` | 72 | 3 | `73..73` | 1 | 30 | 1 | 12880 | False | None | None | None | `TRY_DEEP_TREE` | 0.0234 |
| `boundary/JS-2` | 64 | 2 | `65..65` | 1 | 80 | 30 | 1721 | False | None | None | None | `TRY_LEVEL0_ONLY` | 0.0221 |
| `families/A08` | 67 | 6 | `71..72` | 12 | 68 | 1 | 10735 | True | 2 | 2 | 12789 | `TRY_DEEP_TREE` | 0.0741 |
| `boundary/PY-3` | 51 | 17 | `55..68` | 4141 | 281 | 10 | 9310 | True | 18 | 116 | 115045 | `TRY_LEVEL0_ONLY` | 2.2135 |
| `race/B04` | 22 | 43 | `25..65` | 86 | 5129 | 2 | 2 | True | 82 | 83 | 98 | `TRY_LEVEL0_ONLY` | 0.7938 |

- All **38 saturated** corpora (`r == |Sigma|`) return `SKIP_TREE` immediately (`0.0000 s`).
- All **15 rank-attained** corpora (`OPT == r`) have `stk1 == 0`: at `needed == 0` they run only the 0-branch `J = 0` kernel-space `L0` leaf (`TRY_LEVEL0_ONLY`, extracting exact `r`-entry dictionaries in ~`0.1-2 s` with zero tree branching), and at `needed >= 1` they return `SKIP_TREE`.
- Raw fragment counts fail: `public/P03` has `raw1 = 12,880` and `families/A08` has `raw1 = 10,735`, yet both have `q1 = 1` distinct defect subspace; conversely `race/B04` has `raw1 = 2, q1 = 2` at ply 1 (which would fool a 1-ply rule), while ply 2 immediately exposes `maxq2 = 82, sumq2 = 83` (and baseline packing already gives `46-48`, far above the `r + 4` tree ceiling).

## Frozen Rule (`frozen_gating_rule.json`)

- `max_needed_levels_above_rank = 3` (skip whenever `baseline_certified_lb - r > 3`, above the tree's `r + 4` ceiling)
- `max_ply1_distinct_subspaces = 8`
- `max_ply2_sum_subspaces = 32`, `max_ply2_child_subspaces = 16` (when all ply-1 children remain stuck)
- `allow_level0_only_shortcut = true` (when `baseline_certified_lb == r` and `stk1 > 0` with large branching fan-out, emit only the 1-node `J = 0` stuck certificate without branching)
- `try_level0_when_unstuck_at_rank = true` (when `baseline_certified_lb == r` and `stk1 == 0`, run only the 0-branch `J = 0` `L0` kernel-space dual/primal step with zero tree branching)

## Seen-Data Sanity Check (59 Corpora, 25 s/arm Cap, 0 Contradictions)

| Arm | Certified Settled Q | Certified Exact | Solver-Reported Settled Q (O5 separate) | Total Wall s | Diag s | Tree s | Certs | Median Verify s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `r2_never_tree` | 99/150 | 38/59 | 99/150 | 7.41 | 0.00 | 0.00 | 0 | - |
| `r2_always_tree` | 135/150 | 50/59 | 135/150 | 86.14 | 0.00 | 78.60 | 6 | 0.2655 |
| `r2_gated_tree` | 132/150 | 50/59 | 132/150 | 52.99 | 25.32 | 20.19 | 6 | 0.2679 |
| `r3_baseline_only` | 137/150 | 50/59 | 137/150 | 262.98 | 0.00 | 0.00 | 0 | - |
| `r3_baseline_plus_always_tree` | 142/150 | 53/59 | 142/150 | 213.60 | 0.00 | 39.91 | 1 | 0.9782 |
| `r3_baseline_plus_gated_tree` | 142/150 | 53/59 | 142/150 | 213.14 | 2.98 | 14.89 | 1 | 1.0265 |

### Key Seen-Corpus Checks

- `families/A08`: `baseline_only` certified `69..73` (solver-reported `69..73`); `baseline_plus_gated_tree` certified `71..73` (`12` nodes, `11704` B, verified in `1.0265` s; NOT counted as exact).
- `race/B04`: `baseline_plus_gated_tree` certified `48..65` (gate `SKIP_TREE`, reason `baseline_lb_minus_rank_24_exceeds_tree_ceiling_3`, `tree_seconds=0.0` s).
- `boundary/PY-3`: `baseline_plus_gated_tree` certified `58..63` (gate `SKIP_TREE`, reason `baseline_lb_minus_rank_6_exceeds_tree_ceiling_3`, `tree_seconds=0.0` s).
- Total dev-fit runtime: `1042.7 s`. Contradictions: `0`.
