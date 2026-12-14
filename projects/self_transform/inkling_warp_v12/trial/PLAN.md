# Exact forward comparisons inside Inkling

The [development protocol](../service/TRAIN.md) fixes the objective, sites, budget and enrollment requirements. This file fixes the remaining execution details before the positive-control data arrive. It uses the same program implementation, same CPU path and one model per run. All data are development data. No original test CSV or earlier sealed set is available. No Rung 3 decision follows from this experiment.

## Computation

Recompute eligibility from the [fixed scorer](../service/judge_service.py) and require the in-memory opening weights and full base vocabulary scores to agree with the earlier run. Reproduce the first site gradient and singular spectrum from each admitted task, once per run. Share this initial gradient only within that task and charge its cost separately to every arm. No other arm's trained parameters, joint loss or target scores enter fitting. Stop immediately on any error in the forward, inverse or transition checks. An out-of-range packet is a rejected proposal. Report it without clipping or changing the step.

Run each full layout at all three attention output projections, in this order of **channel pairing**.

1. Split the 128 coordinates of each head into low and high halves.
2. Use adjacent coordinates in each head.
3. Use the same coordinate in two adjacent heads.

Also run the reduced 492-byte layout at the split-half pairing. Within each configuration test independently trained shift, combined turn and harmonic lifts, three independent linear shears, turn only and harmonic lifts only. Every arm includes the shift. Parameter bytes remain present when inactive. The reduced layout has its own fit. Train both eligible decisions before evaluating their joint state. Start every fit on the original weights. Scoring one fit cannot change a later fit.

## What can establish a contribution

For the combined arm, first disable the turn at fixed coefficients. Then restore it and disable both harmonic lifts. For the turn alone remove the angle, then remove the shift instead. For the harmonic-only arm remove each harmonic direction in turn. The same row values, quantization and eligibility test apply. Report the same transformation with a fixed pseudorandom sign change of each nonzero pair coefficient as a direction control for the combined program. The random sign comes from the low bit of the first SHA-256 byte of the ASCII sequence IW12/sign/site/offset with the decimal layer and coefficient byte offset. Use one map for all tasks. Make no search over it. A favorable disabling comparison alone cannot establish the value of a nonlinear parameter.

An eligible complex candidate must preserve every initially correct factual answer, score at least the uncompressed teacher on the relevant bit, beat the signed-byte LoRA and exceed the separately fitted translation, ordinary three-shear control and each of the two disabled versions by at least three development answers. Report absolute counts, changes in both directions and the unrestricted decoder. The more permissive threshold for a useful specialist in isolation is 48/64 with 12 net gains over raw and no factual losses. Keep the two comparisons distinct. If we do not reach a given bar, study the measured failure separately. Do not choose a favorable threshold after scoring.

## Composition and independent verification

For each paired condition with two eligible teachers compare A alone, B alone, A then B in one forward pass and B alone after removing A. Read the full vocabulary at the end of every development request. Verify the complete three-site hash and replay of all development and retention logits for B. Check B then A on the recovered base for the combined arm and count order changes. No assumption of commutativity. Final state and factual logits must match the initial model exactly. If only one specialist qualifies, mechanical composition of different programs for that skill can be checked separately. It cannot stand in for a two-skill behavioral result.

The full trial runs in fixed groups to allow clean restarts at group boundaries. Process it serially. The grouping is for operational use only. Report initialization, Adam updates, fitting scores, complete per-request predictions, comparisons, all switch components and cumulative memory. A later real deployment comparison would require its own numerical and cost verification. No estimate from an isolated matrix is a resident runtime measurement.
