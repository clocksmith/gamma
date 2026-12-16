# Can feedback on a whole call fix the field choices that token weighting missed?

**A four-sample group update can be computed without sampling wrong strings when every continuation after the first mismatch earns the same reward.** Test this on the [constrained assistant calls](DECISIONS.md). This calculation eliminates sampling noise in one on-policy update for a specific score. It cannot promise better greedy answers.

## What the simulator accepts

Each request has one reference call with a known operation and one to four fields in order. The grammar emits each allowed name and literal with its canonical encoding. An earlier occurrence of the same phrase can change the available continuations but gives no second string for a given reference. The score is for tokens under this grammar. A different API that accepts aliases, different orders or multiple valid calls would require summing over those paths too.

Freeze two reward functions. Whole pays one for a complete exact call including the end token, zero otherwise. Stair pays one unit for each complete correct prefix, starting at the bar after the operation and continuing at each bar or end token. There is no further credit after a mismatch. Returning the right value but closing early can therefore forfeit that field's credit. Within each request the scale cancels. This is a prefix score. It does not count arbitrary correct fields after a mistake.

## Exact update

Let $c_j$ be the probability of emitting the first $j$ correct segments. Compute each by multiplying the conditional probabilities of reference tokens up to its delimiter. Forced tokens contribute one. With $c_0=1$ and $m$ segments, the category probabilities are

$$q_j=c_j-c_{j+1}\ \ (0\le j<m),\qquad q_m=c_m.$$

For a group of four independent samples subtract the mean reward and divide by the population standard deviation. Assign zero advantage to a constant group. Let $A_j$ be the mean standardized credit for the first sample conditioned on category $j$. Calculate it by enumerating only the other three categories, at most $6^3$ combinations, weighted by the current $q$.

The expectation of the average sequence score-function gradient is

$$\sum_j A_j \nabla q_j.$$

To see this, all four terms have the same expectation. In the first term, sum the probability times the gradient of the log probability over every complete string in category $j$. This is the gradient of its total mass. The other three samples affect the first term only through its advantage. Hold $A_j$ constant during differentiation. The surrogate scalar cancels in exact arithmetic. Its gradient generally does not. This is the expected first-step direction for sequence-level group-relative feedback. It does not implement repeated off-policy epochs, token-length normalization, a KL penalty or a clipped trajectory objective. The equality is before Adam, gradient clipping and the packet quantization estimator.

[The independent enumeration](group_credit.py) uses a binary tree with different logits even after an incorrect decision. It sums every four-sample group for depths one through three and both scores. Require 8,736 enumerated groups across six gradient comparisons and maximum gradient error below $10^{-12}$ in double precision. This checks the identity. It says nothing about the utility of the resulting updates.

## Paired screen

Use the [selected static and stage-dependent corrections](CALL-FIT-RESULT.md), plain and focused, as starting points. Capture the same terminal states afresh, checking each activation and target digest against choice01. Only the 192 training requests contribute updates. Run 64 Adam steps using the same order, three requests per step, seed 152009, half the earlier learning rates, same quantization, clipping and optimizer restart for three treatments per program. Compare continuation under uniform masked cross-entropy, whole-call reward and correct-prefix reward. One fixed pass each, no best-of-checkpoint selection. Measure the starting and ending number of completely correct greedy paths on the 64 validation requests. Also sum their exact probabilities and report the expected fraction of four-draw groups with reward variation.

A greedy path is correct if and only if every choice on its reference path is the greedy one. This lets us score the count cheaply on stored states. It assumes identical logits at identical prefixes. Quantization, batch shape and finite arithmetic can perturb close choices. Require real free generation and separate active retention before any serving claim.

Advance a reward variant only if at least 40 of 64 paths are correct and it beats **both** its starting count and matched token continuation by at least five. If more than one advances, use the largest gain over its better control, then earlier program and reward in the order above. Carry the token control with it. The full-call screen remains 80 out of 128, 13 more than all eligible ordinary comparators, 15/15 active facts and exact undo. The user target remains 116. Stop this reward recipe if none advances.

Run python3 -Bu group_fit.py desks.json ../choice01 terminal.selection FRESH_DIRECTORY with the same six CPU threads and original pinned assignment. Use at most 80 minutes, 52 GiB peak RSS, and four MiB output. One model, no reserve. Recheck all original checkpoint and factual logit digests after capture and fitting. Mars grades the public receipt. Do not ship or deploy.
