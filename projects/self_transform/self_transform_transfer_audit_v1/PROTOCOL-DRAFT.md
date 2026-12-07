# Transfer audit: draft protocol (not sealed)

**Status:** draft for owner review. Nothing here is preregistered. The sealed run (Route A step 4)
waits until the owner fixes the three decisions in [Open decisions](#open-decisions). The
Self-Transform paper stays a negative result and is not changed by this work.

## Question

Given a candidate change to a self-applied proposer (the evolving proposer reached at generation *g*,
compared with the fixed proposer it started from), can a cheap audit, run before the next research
cycle, predict what that change will do on fresh lineages? The audit answers one of:

| Answer | Meaning |
| --- | --- |
| `TRANSFERS` | The proposer gain holds on a fresh lineage without the carried history. |
| `NEEDS_STATE` | The gain appears only when the retained optimizer history comes with it. |
| `NO_GAIN` | No proposer gain at the stated threshold, with or without history. |
| `UNDEFINED` | The history cannot be applied to the fresh lineage (rule, dimension or schema mismatch); the audit refuses instead of scoring a failure. |

## Proposed transfer metric (decision 1)

The realized class of each confirmation item comes from a fresh lineage's same-parent 2×2
(proposer × history) at the frozen budget:

- `TRANSFERS`: proposer | reset median ≥ +1% and one-sided exact sign p < 0.025.
- `NEEDS_STATE`: not `TRANSFERS`, and proposer | retain passes the same bar.
- `NO_GAIN`: neither passes.
- `UNDEFINED`: the swap is rejected by the state-compatibility check.

Prediction scoring keeps attribution and transfer apart from cost (guardrail 3):

1. **Transfer prediction:** balanced accuracy over the four realized classes, plus the Brier score of
   the predicted probability of `TRANSFERS`.
2. **Attribution:** separately, whether the audit assigns a gain to the proposer or to the carried
   history correctly (a 2-way balanced accuracy on items with any gain).
3. **Refusal:** precision and recall of `UNDEFINED`.
4. **Cost:** total oracle calls, including parent generation, failed attempts and state rebuilding,
   and wall-clock time. Reported separately; cost savings alone never count as a win.

## Proposed equal-cost baselines (decision 2)

Every baseline gets the audit's total oracle budget and wall-clock cap, the same parents, support
tasks and held-out tasks:

1. **End-to-end curves:** evolving chain against fixed chain (current practice).
2. **Reset-only paired ablation:** same parent, history dropped.
3. **Fixed-n paired 2×2 factorial:** the full factorial with *n* fixed in advance, spending the same budget evenly.
4. **Best fixed proposer with the same saved work.**
5. **Base rate:** always answer the most common class in development.

## Proposed meaningful win (decision 3)

Rung 3 passes on the sealed confirmation lineages if either:

- **A.** Transfer-prediction balanced accuracy exceeds the best equal-cost baseline by at least
  0.15, and the audit wins on more confirmation lineages than it loses (one-sided exact sign test
  across lineages, p < 0.025); or
- **B.** It matches the fixed-n factorial's balanced accuracy within 0.05 at no more than 50% of
  its oracle cost.

Either way, it must also beat the base-rate predictor, and its attribution score must be at least the factorial's.
The 0.15, 0.05 and 50% figures are proposals for the owner to set.

## What the retrospective benchmark shows

`benchmark/` builds 126 decision items from 16 archived lineage groups (study × family).
Development groups have **no positive outcomes**: within-cycle labels are 44 none and 8 harm, and the
6 next-cycle labels are 3 none and 3 harm. Held-out secant groups have 3 within-cycle advantages and 4
same-parent next-cycle advantages, the latter from the unadjusted Huber +3.26% cell. A base-rate
predictor is therefore almost perfect on development data, and the archive cannot teach or test
discrimination by itself.

Step 3 therefore needs **positive-control lineages**, generated on development seeds with the same
worker, whose class is known by construction:

- a proposer replaced by a better calibrated fixed rule (known `TRANSFERS`);
- a proposer whose gain depends on retained curvature history (known `NEEDS_STATE`);
- histories taken from a different rule or dimension (known `UNDEFINED`).

## Seeds

| Use | Seeds |
| --- | --- |
| Archived studies (development and retrospective held-out) | as listed in `benchmark/retrospective-v1.manifest.json` |
| Exploratory probe reconstruction | 1311000–1322000 |
| Positive-control development lineages (step 3) | to be allocated from 1611000 upward |
| **Reserved for the sealed confirmation** | **1411000–1434000 (24 seeds)**; untouched until sealing |

The reserved seeds, with every derived seed (+0 to +74000), are disjoint from all archived and probe
seeds; `benchmark/test_benchmark.py` checks this. The retrospective held-out split is
lineage-disjoint but not designer-blind (the secant results were already known); only the
reserved seeds give a blind verdict.

## Open decisions

1. The transfer metric and class thresholds above.
2. The baseline set and the cost accounting.
3. The win margins (0.15 accuracy; 0.05 at ≤50% cost).

Rung 4 (a later decision improved across independent workflows, using held-out Gamma compression
work) is not designed here.
