# A cost ceiling for any binary observation, even with a decoder that knows the ordinary merge

Fix every starting word. Suppose the desired symbol is uniform on 2^m values independent of decoder information. One channel observation is visible per coordinate. A method may change w physical words. Assume at coordinate j there are at most d_j alternative observations when that word changes. Give the observer information about the exact starting location, the universe of possible outputs, the candidate state, unlimited computation, and all metadata fixed before the command. The binary comparator may read **any** binary function of a local word, choose different functions on different positions, and identify output using a joint, arbitrary function of their bits. It need not be linear or use a bounded block or be independently decodable at each coordinate. For a binary function d_j ≤ 1. In a signed, one-step channel d_j ≤ 2 even for observations at full precision, since at most two different physical neighbors are allowed. For an actual interval give its endpoint d_j = 1, interior 2 and singleton 0. All components that can carry command information must appear in this accounting. A decoder that can also read a message-dependent seed, a different macro state or a factor index carried elsewhere is a different model.

Let M be a full uniform request. Choose one valid output for every possible M. These observation vectors must be distinct. Let D be the number of coordinates whose observations changed. Certainly D ≤ w. For any real x in (0,1), enumerating observations with weight x per changed coordinate and using convexity gives

    2^m x^E[w] ≤ 2^m x^E[D] ≤ 2^m E[x^D] ≤ ∏_j (1 + d_j x).

This holds also in expectation over any fixed-before-demand random choices and for a mixture of valid encoders. Hence a lower bound is

    E[w] ≥ (m ln 2 − ∑_j ln(1 + d_j x)) / ln(1/x).

It is the usual generating function or entropy converse. The inequality does not need uniform starts, independent weight coordinates, a particular code, or an assumption about the optimum. It is an average over **all** requests, not just sixteen global shifts. A worst-case guarantee for all requests also has to pay at least this much. One particular command might cost zero. For the binary bound grant the control all 644,087,808 physical positions, even unusable ones, without metadata, inverse or verification costs, to carry only 572,007,200 payload bits. For the two-neighbor bound grant every position both neighbors. The latter may be sharpened from the measured intervals. A method that counts storage of the active adapter as implicit because the corresponding numerical merge is already known has a different m. This proof cannot lower-bound storage of the active factors given the merge.

## Certificate

[limits.py](limits.py) searches for a rational x using a floating search for the entropy crossing at a grid of step 1/100,000. Only the resulting x matters for validity. For any needed r ≥ 1 put u = (r−1)/(r+1). Sum 120 positive terms in

    ln r = 2 ∑_{k≥0} u^(2k+1)/(2k+1).

If the next index is k, substituting the denominator 2k+1 throughout the tail gives an upper error bound 2 u^(2k+1)/((2k+1)(1−u²)). Evaluate both interval endpoints as exact rational numbers. Use a lower numerator and an upper denominator. An independent checker uses the series for −ln(1−v) with v = 1−1/r and rounds outward on an integer grid. No float comparison is needed.

## Weighted comparison

The same proof works for any additive nonnegative cost. Replace x^D by x^(sum of costs) and d_j x by the sum of x^(cost) over its alternatives. A binary observer may take the cheaper alternative on each position. The tests here use unit costs only. Even a strict binary separation cannot rule out a competitive ternary method, a different lossless compressor, an in-memory export of factors, or conventional LoRA when retaining separate adapters is affordable.
