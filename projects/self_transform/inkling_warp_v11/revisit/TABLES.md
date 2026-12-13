# Replaying optimization on the original decision tables

Each row traces the same eight fitting items. Loss is mean binary cross-entropy. Step zero is after initialization. No checkpoint selection is allowed.

| Task | Setting | Initial | Step 3 | Step 25 | Items / 8 | Ordered / 4 | Complete / 4 | Fit |
|---|---|---:|---:|---:|---:|---:|---:|---|
| intake | continued | 1.27112 | 0.69070 | 0.34897 | 7 | 4 | 3 | pass |
| intake | schedule | 1.27112 | 0.84322 | 0.69440 | 4 | 2 | 0 | fail |
| intake | svd | 12.76778 | 3.36105 | 0.69541 | 3 | 1 | 0 | fail |
| intake | both | 12.76778 | 0.69633 | 0.69287 | 4 | 3 | 0 | fail |
| appeal | continued | 2.38328 | 1.40453 | 0.67522 | 4 | 4 | 0 | fail |
| appeal | schedule | 2.38328 | 0.70945 | 0.69358 | 4 | 1 | 0 | fail |
| appeal | svd | 3.63262 | 0.76134 | 0.69380 | 4 | 2 | 0 | fail |
| appeal | both | 3.63262 | 0.69452 | 0.69465 | 4 | 3 | 0 | fail |
| release | continued | 1.42772 | 0.77836 | 0.58312 | 7 | 4 | 3 | fail |
| release | schedule | 1.42772 | 0.72002 | 0.59089 | 5 | 4 | 1 | fail |
| release | svd | 8.06564 | 1.04152 | 0.68762 | 4 | 4 | 0 | fail |
| release | both | 8.06564 | 0.69488 | 0.69284 | 4 | 4 | 0 | fail |

## What changes under the same number of updates?

Cells give differences in endpoint loss. Negative values favor the first setting. Changing the schedule also changes regularization. Changing the initializer also changes the initial displacement.

| Setting minus reference | Intake | Appeal | Release |
|---|---:|---:|---:|
| svd minus continued | +0.34644 | +0.01857 | +0.10450 |
| both minus schedule | -0.00153 | +0.00107 | +0.10195 |
| schedule minus continued | +0.34543 | +0.01836 | +0.00777 |
| both minus svd | -0.00254 | +0.00085 | +0.00522 |

## Known validation decisions

Cells give correct items / correctly ordered pairs / complete pairs. The denominators are 16 / 8 / 8 per stream and 64 / 32 / 32 overall. The last column gives the sum of four separate increasing threshold ceilings with all validation labels known.

| Method | Intake | Appeal | Release | Joint | All | Ceiling |
|---|---:|---:|---:|---:|---:|---:|
| base | 8 / 5 / 0 | 8 / 4 / 0 | 8 / 4 / 0 | 8 / 4 / 0 | 32 / 17 / 0 | 12 |
| icl4 | 8 / 6 / 0 | 8 / 5 / 0 | 10 / 6 / 2 | 9 / 7 / 1 | 35 / 24 / 3 | 14 |
| icl8 | 9 / 6 / 1 | 8 / 4 / 0 | 9 / 4 / 2 | 8 / 3 / 1 | 34 / 17 / 4 | 10 |
| rank4 | 8 / 6 / 0 | 8 / 5 / 0 | 7 / 4 / 0 | 10 / 4 / 2 | 33 / 19 / 2 | 12 |
| continued | 10 / 6 / 2 | 5 / 2 / 1 | 10 / 6 / 2 | 8 / 5 / 0 | 33 / 19 / 5 | 10 |
| schedule | 8 / 4 / 0 | 8 / 4 / 0 | 10 / 7 / 3 | 8 / 5 / 0 | 34 / 20 / 3 | 13 |
| svd | 7 / 4 / 0 | 8 / 3 / 0 | 9 / 6 / 1 | 8 / 4 / 0 | 32 / 17 / 1 | 10 |
| both | 8 / 6 / 0 | 8 / 4 / 0 | 8 / 4 / 0 | 8 / 4 / 0 | 32 / 18 / 0 | 10 |

The external rule engine solved all 64 historical cases. The prompts include an explicit decision list. The earlier rank4 row uses three updates. Every extended fit uses 25.

| Setting | Three fits qualify | Transfer criterion | Corrected vs rank4 | Lost vs rank4 | Fit time (s) | Validation (s) |
|---|---|---|---:|---:|---:|---:|
| continued | no | no | 22 | 22 | 1140.71 | 43.41 |
| schedule | no | no | 4 | 3 | 1119.63 | 44.08 |
| svd | no | no | 3 | 4 | 1184.71 | 43.80 |
| both | no | no | 1 | 2 | 1186.86 | 43.36 |

The model process took 4763.31 s including loading and recorded 27.37 GiB peak RSS, including mapped weights.
Time charges the gradient and SVD to each arm that uses them, though the trace computes them once per task. Fitting includes initialization of trainable factors, updates, final fitting rescore and writing factors. Per-arm fitting excludes shared tokenization, initial random draws and loading. Validation includes adapter loading and inference with previously packed inputs. This is a single sequential CPU run.

## Every changed answer

* continued versus base corrected validation-appeal-15, validation-appeal-5, validation-intake+appeal-1, validation-intake+appeal-11, validation-intake+appeal-13, validation-intake+appeal-14, validation-intake+appeal-2, validation-intake+appeal-5, validation-intake+appeal-6, validation-intake+appeal-9, validation-intake-0, validation-intake-11, validation-intake-13, validation-intake-15, validation-intake-2, validation-intake-5, validation-intake-8, validation-release-0, validation-release-10, validation-release-12, validation-release-14, validation-release-5, validation-release-6, validation-release-9
* continued versus base lost validation-appeal-12, validation-appeal-14, validation-appeal-3, validation-appeal-7, validation-appeal-9, validation-intake+appeal-0, validation-intake+appeal-10, validation-intake+appeal-12, validation-intake+appeal-15, validation-intake+appeal-3, validation-intake+appeal-4, validation-intake+appeal-7, validation-intake+appeal-8, validation-intake-1, validation-intake-10, validation-intake-14, validation-intake-4, validation-intake-9, validation-release-1, validation-release-11, validation-release-13, validation-release-15, validation-release-7
* continued versus rank4 corrected validation-appeal-15, validation-appeal-5, validation-intake+appeal-1, validation-intake+appeal-13, validation-intake+appeal-2, validation-intake+appeal-5, validation-intake+appeal-6, validation-intake+appeal-9, validation-intake-0, validation-intake-11, validation-intake-13, validation-intake-15, validation-intake-2, validation-intake-5, validation-intake-8, validation-release-0, validation-release-10, validation-release-12, validation-release-14, validation-release-5, validation-release-6, validation-release-9
* continued versus rank4 lost validation-appeal-12, validation-appeal-14, validation-appeal-3, validation-appeal-7, validation-appeal-9, validation-intake+appeal-0, validation-intake+appeal-10, validation-intake+appeal-12, validation-intake+appeal-15, validation-intake+appeal-3, validation-intake+appeal-4, validation-intake+appeal-7, validation-intake+appeal-8, validation-intake-1, validation-intake-10, validation-intake-14, validation-intake-4, validation-intake-9, validation-release-11, validation-release-13, validation-release-15, validation-release-7
* schedule versus base corrected validation-release-5, validation-release-6, validation-release-9
* schedule versus base lost validation-release-15
* schedule versus rank4 corrected validation-release-1, validation-release-5, validation-release-6, validation-release-9
* schedule versus rank4 lost validation-intake+appeal-11, validation-intake+appeal-14, validation-release-15
* svd versus base corrected validation-release-0, validation-release-14, validation-release-5
* svd versus base lost validation-intake-7, validation-release-1, validation-release-4
* svd versus rank4 corrected validation-release-0, validation-release-14, validation-release-5
* svd versus rank4 lost validation-intake+appeal-11, validation-intake+appeal-14, validation-intake-7, validation-release-4
* both versus base corrected none
* both versus base lost none
* both versus rank4 corrected validation-release-1
* both versus rank4 lost validation-intake+appeal-11, validation-intake+appeal-14
