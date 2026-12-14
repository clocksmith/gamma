# Cutoff and contrast audit

Each group has 32 evaluation items in 16 opposite-answer pairs. Entries are correct items / complete pairs. The training cutoffs use 48 fitting items each. A pair-aware variant may additionally use pair membership. Shift uses only the mean training change from the fitted integer program, added to the original logits. These are post hoc controls on public development questions.

| Task | Original | Scalar | Paired | Shift | Rotation | LoRA | Activation |
|---|---:|---:|---:|---:|---:|---:|---:|
| binding-S1 | 17 / 1 | 15 / 5 | 15 / 5 | 15 / 5 | 17 / 6 | 20 / 5 | 17 / 6 |
| binding-S2 | 16 / 1 | 17 / 2 | 17 / 2 | 15 / 3 | 16 / 3 | 20 / 5 | 16 / 3 |
| binding-S4 | 16 / 0 | 13 / 2 | 13 / 2 | 20 / 5 | 21 / 5 | 14 / 3 | 21 / 5 |
| solo-S2 | 18 / 3 | 18 / 3 | 18 / 3 | 16 / 2 | 15 / 1 | 21 / 7 | 15 / 1 |
| solo-S4 | 16 / 0 | 16 / 3 | 16 / 3 | 17 / 4 | 19 / 6 | 22 / 7 | 19 / 6 |

## Can a single threshold on the original score match the rotation?

Each frontier lists every undominated pair of counts attainable by moving the cutoff on the **validation set with access to its answers**. This describes a ceiling. The next column gives the smallest number of disagreements with the rotation across every cutoff, using the original scores. Gained and lost count correctly ordered pairs. The last column tests the registered strict simultaneous improvement over both maxima and raw ordering.

| Task | Joint frontier | Min. disagreements | Gained | Lost | Strict |
|---|---|---:|---:|---:|---|
| binding-S1 | 19 / 8 | 1 | 0 | 0 | False |
| binding-S2 | 17 / 5, 18 / 4 | 2 | 0 | 0 | False |
| binding-S4 | 21 / 6 | 0 | 0 | 0 | False |
| solo-S2 | 19 / 3 | 1 | 1 | 1 | False |
| solo-S4 | 18 / 5 | 5 | 3 | 0 | True |

## What moved within each pair?

Each hybrid uses two questions at once. It is a diagnostic. Common changes only the midpoint of their margins. Contrast changes only half their difference. The percentage is the fraction of squared movement in the common shift. The last two columns attribute the change in correct answers to the two movements, averaging the two orders of insertion. Before and after pairing, an increase in complete pairs can occur with no increase in correctly ordered pairs.

| Task | Fit | Actual | Common | Contrast | Common energy | Common credit | Contrast credit |
|---|---|---:|---:|---:|---:|---:|---:|
| binding-S1 | integer | 17 / 6 | 16 / 6 | 17 / 1 | 97.45% | -0.5 | +0.5 |
| binding-S1 | angles | 17 / 1 | 17 / 1 | 17 / 1 | 82.47% | +0 | +0 |
| binding-S1 | lora | 20 / 5 | 15 / 1 | 21 / 5 | 66.64% | -1.5 | +4.5 |
| binding-S2 | integer | 16 / 3 | 16 / 4 | 16 / 1 | 99.49% | +0 | +0 |
| binding-S2 | angles | 16 / 1 | 16 / 1 | 16 / 1 | 92.31% | +0 | +0 |
| binding-S2 | lora | 20 / 5 | 18 / 4 | 15 / 0 | 68.15% | +3.5 | +0.5 |
| binding-S4 | integer | 21 / 5 | 20 / 5 | 16 / 0 | 99.87% | +4.5 | +0.5 |
| binding-S4 | angles | 16 / 0 | 16 / 0 | 16 / 0 | 86.21% | +0 | +0 |
| binding-S4 | lora | 14 / 3 | 19 / 3 | 15 / 0 | 91.34% | +1 | -3 |
| solo-S2 | integer | 15 / 1 | 16 / 3 | 17 / 1 | 91.15% | -2 | -1 |
| solo-S2 | angles | 18 / 3 | 18 / 3 | 18 / 3 | 86.96% | +0 | +0 |
| solo-S2 | lora | 21 / 7 | 16 / 3 | 22 / 6 | 79.47% | -1.5 | +4.5 |
| solo-S4 | integer | 19 / 6 | 16 / 5 | 16 / 0 | 99.63% | +1.5 | +1.5 |
| solo-S4 | angles | 16 / 0 | 16 / 0 | 16 / 0 | 93.29% | +0 | +0 |
| solo-S4 | lora | 22 / 7 | 16 / 2 | 16 / 0 | 90.74% | +3 | +3 |

## All training-only threshold fits

| Task | Method | No extra shift | Scalar | With pairs | Ordered /16 |
|---|---|---:|---:|---:|---:|
| binding-S1 | angles | 17 / 1 | 16 / 6 | 16 / 6 | 9 |
| binding-S1 | integer | 17 / 6 | 17 / 6 | 17 / 6 | 9 |
| binding-S1 | lora | 20 / 5 | 20 / 5 | 20 / 5 | 9 |
| binding-S1 | qbase | 17 / 1 | 15 / 5 | 15 / 5 | 9 |
| binding-S2 | angles | 16 / 1 | 17 / 2 | 17 / 2 | 7 |
| binding-S2 | integer | 16 / 3 | 18 / 3 | 18 / 3 | 7 |
| binding-S2 | lora | 20 / 5 | 20 / 5 | 20 / 5 | 12 |
| binding-S2 | qbase | 16 / 1 | 17 / 2 | 17 / 2 | 7 |
| binding-S4 | angles | 16 / 0 | 15 / 3 | 15 / 3 | 6 |
| binding-S4 | integer | 21 / 5 | 14 / 3 | 14 / 3 | 6 |
| binding-S4 | lora | 14 / 3 | 14 / 3 | 14 / 3 | 6 |
| binding-S4 | qbase | 16 / 0 | 13 / 2 | 13 / 2 | 6 |
| solo-S2 | angles | 18 / 3 | 18 / 3 | 18 / 3 | 6 |
| solo-S2 | integer | 15 / 1 | 18 / 3 | 18 / 3 | 6 |
| solo-S2 | lora | 21 / 7 | 21 / 7 | 21 / 7 | 13 |
| solo-S2 | qbase | 18 / 3 | 18 / 3 | 18 / 3 | 6 |
| solo-S4 | angles | 16 / 0 | 16 / 3 | 17 / 5 | 6 |
| solo-S4 | integer | 19 / 6 | 18 / 5 | 18 / 5 | 9 |
| solo-S4 | lora | 22 / 7 | 22 / 7 | 22 / 7 | 13 |
| solo-S4 | qbase | 16 / 0 | 16 / 3 | 16 / 3 | 6 |
