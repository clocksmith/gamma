# Full-capacity turns in four dimensions

The [previous binary comparison](../phase_nonlinear/PROOF.md) allowed only one axis of each pair to change. Dropping that condition admitted a binary code with fewer changes for a uniform byte. We want a less restricted test with **both axes available**, unrestricted observations of the final cell indices, and a useful reason for a short block. A fourth numerical adapter increases the rate requirement. Here we solve a finite problem first. Any subsequent application to adapter arrays will have its own contract.

## What is already known

This is proof development, not a prospective statistical experiment. During exploration we counted shapes of individual inverse images in blocks of four, solved a relaxed minimum, found candidate partitions, and checked simple linear maps into groups of order 16. We expect all three shapes to attain the minima below. We have not yet enumerated arbitrary separable contributions to an abelian group, checked the finite program independently or scored these codes on the model. No correctness or likelihood test is unlocked by this work.

## Fixed problem

Four consecutive positions in two of the interval pairs from the [library](../native_library/FORMAT.md). After sorting by width there are t ternary indices, 2 ≤ t ≤ 4, and 4−t binary indices. Each may stay or move by one in its own interval. Each change costs one word. A decoder sees the four final indices only, with no extra metadata conveying information about the input. It must receive a uniform four-bit symbol from every starting point. At a corner there are only 16 destinations. This is the highest guaranteed fixed rate. The question concerns recovering the label. Actual recovery of the originating weights requires a separate inverse index in the application.

Two product distributions. In the first, each position is uniform on its own interval. In the second the first and last ternary positions have probabilities 1/4 each and the middle 1/2. Binary positions are fair in both. For a given code, choose a closest admissible destination. Prove or refute the following proposed **global minima** of expected movement times 16 times the integer mass of the starts.

| Number of ternary axes | Uniform | More middle positions |
|---:|---:|---:|
| 2 | 1048 | 1776 |
| 3 | 1514 | 3368 |
| 4 | 2213 | 6544 |

Give an exact lower bound that covers every partition of the observations, including any nonlinear rule. Try to attain it for both distributions with one partition per shape. Verify every start, every symbol and all three shapes. Publish the four-bit outputs as two Gaussian units (four phases each) and compute the price of the tables. Conditional turns can be implemented with tables. Calling an arbitrary table a complex map is insufficient to attribute a gain to complex arithmetic.

## What kind of interaction matters?

Compare four binary parities, independent two-axis decoders, a single cyclic phase, two coupled quarter-turn phases and the best group sum of order sixteen. Also check a stronger class that allows **arbitrary functions of each coordinate**, summed over any finite abelian group of order 16 with any final relabeling. A repeated label or a corner failure disqualifies that map. Can the phase program reach the universal minimum? Does conditioning the phase on the other coordinates buy a strict movement advantage over all the separable sums on any shape? Report every tie. A strict inequality for linear phases disappears as a distinct claim if the enlarged class matches the optimum. No statement about noncommutative groups, longer blocks, inference quality or hardware time follows.

First write a counting solver and an independent integer checker. The verifier must exhaust the label-wise lower bounds without trusting pruning in the search program, reconstruct all observations from the phase instructions and compare costs exactly. Give a replayable certificate of the separable sum comparison. At most one low priority numerical worker for this check after the [current array comparison](../phase_bank/PLAN.md) finishes. Smaller reasoning checks and preparation can proceed during the array test. Preserve original and failed hypotheses.
