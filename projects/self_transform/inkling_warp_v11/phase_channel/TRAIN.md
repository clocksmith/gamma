# Fitting adjacent turns on generated interval coordinates

No new activation or model request. This supplements the [question](PLAN.md) before training. The two mathematical lower bounds are known.

## Local functions

Let S be 16 or 64, always a power of four. Use two consecutive weights a,b and sometimes a third c. Letters stand for word offsets from the start of their observable interval, reduced modulo four. Missing c is zero. A leg contains 4B steps carrying 2 bits each for B bytes. Use up to 16 bytes per leg. Divide the available N words by the boundaries floor(j N / (4B)) for j = 0 through 4B. This assigns two or three words to each step. The state s is 0 initially and in [0,S) thereafter. Write a group in base four from the low end. One output symbol is the lowest digit of the incoming s combined with the contribution below, the new state is everything above it. All groups have size 4S. A, B', C, D, E, F are byte parameters indexed by step modulo eight. These locally named coefficients have no relation to adapter names.

* Binary. XOR contributions A, B', C gated by the parity of a,b,c.
* Multilevel. Same, plus XOR D,E,F gated by their second bits.
* Carry. Sum A a + B' b + C c plus s modulo 4S.
* Phase. Each base-four digit multiplies the corresponding powers of i from A a, B' b, C c and s. There is no carry from one phase to the next.
* Coupled. As Phase, also turn each future phase by its digit of D ab + E ac + F bc in powers of i. This interaction cannot affect the current digit. The mixed term is a discrete nonlinear operation on weights.

A and C are odd. B' has low digit two. D, E and F have low digits zero. To emit any required output from any state, leave c unchanged, set the parity of a for the low bit then set the parity of b for the next. Both parities are always reachable in a nonsingleton interval, by no movement or one step. Adjusting b toggles the upper bit of the current digit without changing its low bit. Thus *every* command sequence is feasible. Full dynamic programming minimizes movement over all paths in a leg. There is no restriction on the last state. The receiver computes exactly the same sequence from the installed values. Installations with published adapters must also account for how to recover the pre-merge words. This mechanism alone does not do that.

## Training

Minimize **physical word count**, including weights moved on both sides of a pair. Optimize the 48 byte coefficients shared across the entire library with 96 evaluations at each state count per family. Start from 32 independent legal uniform arrays. Starting from the best, make a further 64 updates. Each trial uniformly chooses 1 through 6 distinct active entries in the best table and replaces them with fresh legal coefficients. D, E and F are fixed to zero in models without them. Accept only strict improvements. Ties among starts go to earliest. This is search with an exact finite optimizer inside each step, without a gradient estimate. Record all costs. Use the same input, demand, search count and evaluation split for every family. No retries. Allow the initial state to affect the encoder choice, never the trained global decoder.

For training use 128 legs with 16 bytes apiece. Each has 142 body words. Choose alternately the following profiles, simulating the two frequent seven-word intervals and the two-word edge of a nine-word run.

* Half of the positions have offset three in a seven-word interval. The rest follow the broad distribution below.
* Broad distribution. Each position has probability 1/8 of width two and 7/8 of width seven. Conditional on width, position is uniform.

Repeat on 2,048 new legs **per distribution** after locking training. Derive streams by SHAKE-256 with the domain tags in the software. The generated runs have no starting arrays, spectra or retained adapter bytes. Estimate total changes at the actual word count using an additional conservative 4,341,120 changes for the 4,080 headers atop the full measured body fraction. The generated rate includes room for an origin index of at least 500,000 bytes over the numerical library. Report all ten fits. Report expected compute from independent uninstrumented passes with decoding, excluding model, index work and preflight.

Use **the smaller state count at which either phase candidate** achieves 5% fewer changes than the binary lower bound **in both distributions**. Choose the phase candidate at that count by the smaller worst result with ties to Phase. Carry both phase candidates and all equally sized competitors forward. A failed generated gate precludes testing these candidates on the real arrays. Compare ordinary nonbinary cost at the larger width as a separate resource sensitivity. Compute projections over four hours block the full test until an identical faster implementation is proved. No decision count or physical array claim from this generated study.
