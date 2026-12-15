# Can new correct answers offset the lost ones?

This secondary question comes after [the 175 certified losses](SPAN-RESULT.md). That study allowed all 211 original errors to become correct. Here we ask what is actually possible, given the same two earlier states, the same third-pass classifier and an oracle that may choose any two real coefficients **separately at every word**. The classifier and 959 validation words stay fixed. We fit nothing and open no new cases.

## An exact calculation

Scale each of the two binary32 input vectors independently to an integer vector, X and Y. A general candidate has form z = uX + vY. Write a = X·X, b = X·Y and c = Y·Y. Compute the integer classifier projections P = WX, Q = WY and use the same common power-of-two denominator for all weight and bias coefficients. For a desired tag t to beat class j requires

    (P[t] − P[j])u + (Q[t] − Q[j])v ≥ bias[j] − bias[t].

This is a closed half-plane. Their intersection is a convex polygon, possibly empty or unbounded. Use exact integer comparisons on rational points. Count every tie in the desired class's favor for the upper bound. Separately increase every right-hand side by one integer unit for a strict constructive lower bound. The two tests bracket the actual winner rule. They can differ at boundary cases.

A nonempty intersection has a point minimizing the positive definite quadratic a u² + 2b uv + c v². It is either the origin, the metric projection onto a single constraint line or the intersection of two nonparallel lines. This covers isolated points and lower-dimensional intersections too. Enumerate those candidates, keeping feasible ones only. For any feasible class, ask whether a point lies within radius 48 as well. We give the oracle the whole disk. Normalized nonzero states normally reach its boundary. Letting the oracle vary norm arbitrarily provides a second, even more generous test.

As an independent check on the unbounded case, eliminate v directly from the half-planes. Compare every lower bound with every upper bound and solve the remaining interval in u. This derivation uses no distances or projection search.

## Predeclared comparisons

Run on the same 64 validation sentences with the original word boundaries. Count word and complete-sentence ceilings. Compute candidate tag sets **before** joining targets. Match the archived third-pass counts and all earlier certified exclusions. Keep class labels, words and hidden vectors off Git. Record only independent projections, arithmetic evidence and aggregate scores. Verify every positive and negative finite-radius decision by checking the published geometry again. The private regrade must recover the aggregate label joins.

- If even the favorable upper bound is below 748 correct words, compensating for the previously lost correct answers cannot recover the full third pass's total with this head.
- If it is also below 624, refitting an ordinary second-pass head beats any two-state replacement with the original head. Otherwise this stronger conclusion is unavailable.
- If the no-radius upper bound fails a threshold too, removing normalization cannot rescue that comparison.
- If the conservative and strict counts differ, report both. Any comparison error, changed source or missed earlier certificate invalidates the calculation. Exact real geometry is distinct from rounded arithmetic that moves the candidate outside the specified plane.

Limit each invocation to ten minutes, one CPU thread and 2 GiB RAM. This analysis is a diagnostic on a validation set already used for model selection. It cannot establish a general specialist or end-to-end speed advantage.
