> Initial [comparison](../../primary/PLAN.md) on the three primary programs. The two wider Walsh sizes are reported separately if completed. No independent confirmation.

# Do the integer programs beat trained LoRA on decisions?

Public development comparison on two retired panels. A group has 32 questions in 16 contrast pairs. The methods share the same 48 fitting examples per group. Only a strictly positive margin gives YES. No validation input or label is used to fit intercepts.

**A local win** needs strictly more correct items and more complete pairs at the unadjusted program endpoint. Every reference receives its raw and training-adjusted cutoff. The two reference maxima can come from different methods. A fitted comparison requires a rank-four reference that reached loss below 0.35 and ordered at least 22 of 24 training pairs. A lead over an entirely underfit rank-four set is marked weak. A tie fails.

WH01 uses both recurrent references. CS01 adds the two terminal references. QR01 has a different starting query grid and uses a LoRA fitted to that same query site. The final comparison gives all five adapters both cutoffs. This is a diagnostic across different training algorithms and starting representations. Neither comparison establishes generalization or a better deployment.

| Group | Program | Items / pairs | Applicable lead | Result | All five lead | Result | Newly broken |
|---|---|---:|---:|---|---:|---|---:|
| Exactly two | WH01 · 512 B | 15 / 1 | -7 / -5 | no | -7 / -6 | no | 0 |
| Exactly two | CS01 · 448 B | 15 / 1 | -7 / -5 | no | -7 / -6 | no | 0 |
| Exactly two | QR01 · 448 B | 15 / 1 | -6 / -6 | no | -7 / -6 | no | 0 |
| Exactly two · binding | WH01 · 512 B | 18 / 3 | +2 / -1 | no | -2 / -2 | no | 0 |
| Exactly two · binding | CS01 · 448 B | 17 / 4 | -1 / +0 | no | -3 / -1 | no | 0 |
| Exactly two · binding | QR01 · 448 B | 16 / 3 | -4 / -2 | no | -4 / -2 | no | 0 |
| Amendment parity | WH01 · 512 B | 16 / 3 | -7 / -5 | no | -7 / -5 | no | 0 |
| Amendment parity | CS01 · 448 B | 19 / 6 | -4 / -2 | no | -4 / -2 | no | 0 |
| Amendment parity | QR01 · 448 B | 19 / 6 | -3 / -1 | no | -4 / -2 | no | 0 |
| Amendment parity · binding | WH01 · 512 B | 19 / 3 | +0 / -2 | no | -1 / -2 | no | 0 |
| Amendment parity · binding | CS01 · 448 B | 17 / 4 | -3 / -1 | no | -3 / -1 | no | 0 |
| Amendment parity · binding | QR01 · 448 B | 21 / 5 | +7 / +2 | win | +1 / +0 | no | 0 |
| Disagreement · binding | WH01 · 512 B | 17 / 6 | -7 / -4 | no | -7 / -4 | no | 0 |
| Disagreement · binding | CS01 · 448 B | 15 / 5 | -9 / -5 | no | -9 / -5 | no | 0 |
| Disagreement · binding | QR01 · 448 B | 17 / 6 | -3 / +1 | no | -7 / -4 | no | 0 |

Newly broken counts compare the 16 unrelated decision probes with the original Q16 base. For QR01 the comparison also includes its paired query grid and takes the union of newly broken cases.

## Decisions and complete contrasts

Cells give correct items / correctly ordered pairs / pairs with both decisions correct. Dashes mean the control does not apply to that panel. Adjusted means adding the single offset from the method’s own 48 fitting scores and the known balanced training prevalence.

| Method | Exactly two | Exactly two · binding | Amendment parity | Amendment parity · binding | Disagreement · binding |
|---|---:|---:|---:|---:|---:|
| Base | 18 / 6 / 3 | 16 / 7 / 1 | 16 / 6 / 0 | 16 / 6 / 0 | 17 / 9 / 1 |
| Base adjusted | 14 / 6 / 1 | 14 / 7 / 3 | 16 / 6 / 3 | 17 / 6 / 4 | 15 / 9 / 5 |
| Query grid base | 18 / 6 / 3 | 16 / 7 / 1 | 16 / 6 / 0 | 16 / 6 / 0 | 17 / 9 / 1 |
| Query grid base adjusted | 14 / 6 / 1 | 14 / 7 / 3 | 16 / 6 / 3 | 17 / 6 / 4 | 15 / 9 / 5 |
| Four examples | 16 / 10 / 2 | 16 / 8 / 5 | 18 / 8 / 4 | 12 / 4 / 3 | 16 / 8 / 7 |
| Eight examples | 20 / 12 / 5 | 17 / 9 / 1 | 20 / 9 / 4 | 15 / 8 / 4 | 21 / 9 / 8 |
| Separate questions | 24 / 15 / 9 | — | 14 / 8 / 1 | — | — |
| Role contrast | — | 20 / 10 / 8 | — | 13 / 6 / 6 | 27 / 13 / 13 |
| Focused question | — | 16 / 7 / 1 | — | 16 / 6 / 0 | 17 / 8 / 1 |
| Recurrent SVD LoRA | 22 / 12 / 6 | 16 / 9 / 0 | 17 / 13 / 1 | 16 / 8 / 0 | 16 / 12 / 0 |
| Recurrent SVD LoRA adjusted | 21 / 12 / 5 | 16 / 9 / 4 | 23 / 13 / 8 | 18 / 8 / 3 | 24 / 12 / 10 |
| Recurrent standard LoRA | 16 / 10 / 1 | 14 / 6 / 3 | 15 / 8 / 1 | 13 / 6 / 3 | 17 / 8 / 5 |
| Recurrent standard LoRA adjusted | 15 / 10 / 3 | 14 / 6 / 3 | 18 / 8 / 7 | 19 / 6 / 5 | 17 / 8 / 5 |
| Fixed-output rank one | 18 / 5 / 3 | 16 / 7 / 1 | 16 / 8 / 0 | 16 / 6 / 0 | 17 / 9 / 1 |
| Fixed-output rank one adjusted | 14 / 5 / 1 | 16 / 7 / 4 | 16 / 8 / 3 | 20 / 6 / 5 | 16 / 9 / 6 |
| Output LoRA | 21 / 12 / 5 | 18 / 8 / 2 | 20 / 11 / 5 | 15 / 7 / 1 | 19 / 11 / 4 |
| Output LoRA adjusted | 21 / 12 / 5 | 18 / 8 / 2 | 20 / 11 / 5 | 15 / 7 / 1 | 19 / 11 / 4 |
| Query LoRA | 21 / 13 / 7 | 20 / 12 / 5 | 22 / 13 / 7 | 14 / 6 / 3 | 20 / 9 / 5 |
| Query LoRA adjusted | 21 / 13 / 7 | 20 / 12 / 5 | 22 / 13 / 7 | 14 / 6 / 3 | 20 / 9 / 5 |
| WH01 · 512 B | 15 / 8 / 1 | 18 / 8 / 3 | 16 / 10 / 3 | 19 / 6 / 3 | 17 / 9 / 6 |
| CS01 · 448 B | 15 / 6 / 1 | 17 / 7 / 4 | 19 / 9 / 6 | 17 / 6 / 4 | 15 / 9 / 5 |
| QR01 · 448 B | 15 / 6 / 1 | 16 / 7 / 3 | 19 / 9 / 6 | 21 / 6 / 5 | 17 / 9 / 6 |
| CS01 translation | 15 / 5 / 1 | 15 / 7 / 3 | 18 / 9 / 5 | 20 / 6 / 5 | 15 / 9 / 5 |
| CS01 random mask | 15 / 6 / 1 | 15 / 7 / 3 | 18 / 9 / 5 | 18 / 6 / 5 | 15 / 9 / 5 |
| Standard LoRA · int8 | 16 / 10 / 1 | 14 / 6 / 3 | 15 / 8 / 1 | 12 / 6 / 3 | 18 / 8 / 6 |
| SVD LoRA · int8 | 22 / 12 / 6 | 16 / 9 / 0 | 17 / 13 / 1 | 16 / 7 / 0 | 16 / 12 / 0 |
| Real rotation | 18 / 6 / 3 | 16 / 7 / 1 | 16 / 6 / 0 | 16 / 6 / 0 | 17 / 9 / 1 |
| Activation equivalent | 15 / 6 / 1 | 16 / 7 / 3 | 19 / 9 / 6 | 21 / 6 / 5 | 17 / 9 / 6 |

## Fit and retention

Cells give training loss, correctly ordered fitting pairs out of 24, and correct unrelated decisions out of 16. Offsets are disabled.

| Method | Exactly two | Exactly two · binding | Amendment parity | Amendment parity · binding | Disagreement · binding |
|---|---:|---:|---:|---:|---:|
| Recurrent SVD LoRA | 0.587 · 20 · 14 | 0.694 · 11 · 8 | 0.574 · 20 · 12 | 0.691 · 15 · 11 | 0.647 · 19 · 10 |
| Recurrent standard LoRA | 0.678 · 16 · 15 | 0.698 · 11 · 15 | 0.691 · 13 · 15 | 0.701 · 14 · 15 | 0.628 · 16 · 15 |
| Fixed-output rank one | 0.922 · 11 · 15 | 1.305 · 11 · 15 | 1.416 · 14 · 15 | 1.521 · 13 · 15 | 0.732 · 15 · 15 |
| Output LoRA | 0.127 · 24 · 15 | 0.127 · 24 · 14 | 0.127 · 24 · 15 | 0.127 · 24 · 15 | 0.126 · 24 · 9 |
| Query LoRA | 0.127 · 24 · 13 | 0.127 · 24 · 12 | 0.127 · 24 · 14 | 0.127 · 24 · 15 | 0.127 · 24 · 14 |
| WH01 · 512 B | 0.815 · 11 · 15 | 0.895 · 11 · 15 | 0.824 · 14 · 15 | 0.914 · 14 · 15 | 0.660 · 16 · 15 |
| CS01 · 448 B | 0.822 · 9 · 15 | 0.792 · 12 · 15 | 0.735 · 12 · 15 | 0.756 · 13 · 15 | 0.654 · 16 · 15 |
| QR01 · 448 B | 0.759 · 10 · 15 | 0.784 · 11 · 15 | 0.710 · 13 · 15 | 0.737 · 11 · 15 | 0.646 · 16 · 15 |

## Limit on choosing a single primary endpoint

The choices below clear the two-count lead over all five adapters including a fitted rank-four reference. This uses hindsight and ignores retention. It describes the available outcomes even if a dispatcher knew all scores. It cannot establish learnability or rule out other programs, combinations or per-input decisions.

* Exactly two — none
* Exactly two · binding — none
* Amendment parity — none
* Amendment parity · binding — none
* Disagreement · binding — none

See [raw counts and individual differences](recount.json) and the [frozen comparison](../PLAN.md). The application, training and memory receipts are in the [recurrent](../../duel/), [Walsh](../../signed/), [output](../../coupling/) and [query](../../query/) studies. Separately trained competitors have different exposure to matrix derivatives, costs and degrees of freedom. Converting existing float factors to int8 adds no independent training evidence.
