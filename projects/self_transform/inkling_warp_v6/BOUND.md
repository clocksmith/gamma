# Secondary diagnostic fixed before reading labels

How many paired exchanges could change one binary answer if an oracle knew
which margin to change? This is an expressivity check. It cannot select a
program that generalizes.

Let x be the coordinate contributions to the raw difference of logits
and s the sign of their sum (+1 if positive and -1 otherwise). Changing
the sign of any k terms subtracts twice their sum from the margin.
For a given k the largest reduction in the winning margin is twice the
sum of the k largest entries of s times x. The first prefix to reach the
absolute margin (strictly exceed it if NO currently wins) gives the
minimum number of exchanges. This follows by replacing any chosen smaller
entry with an unchosen larger entry. If all contributions are zero there
is no flip. FP accumulation may perturb this real-arithmetic prediction.

Compute that minimum on all 48 unedited query vectors with no labels and
no saved edit. Compare the distribution to the eight-coordinate smallest
nonzero search budget. If an error could be corrected in isolation but
persists with the learned edit, insufficient single-message reach does
not explain it. A common mask can still be inadequate for the block.
Check the formula against exhaustive enumeration on small signed arrays.
Do not credit this oracle as accuracy or use it to change any arm.
