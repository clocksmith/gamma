# Could a skipped request have qualified?

A separate calculation checks whether the unknown first-pass result could have brought an unread request into the top five. It uses only the shortcut records and the coefficients from teaching. The full run, helper replies and reference answers are unnecessary for this check. The [registered comparison](PLAN.md#exact-computation) still requires direct agreement with a second, complete run.

## Two ways to bound the score

The live worker uses an upper tangent. The [offline check](check_bounds.py) solves for the highest possible score directly. It was added during the comparison as a second way to check the arithmetic. It has no role in deciding which requests to send, how to answer them or whether the registered criteria pass.

Let `p` be the unknown probability of Yes on the first pass. Let `q` be the second-pass probability and `r` the final probability. Set `c = q + r`. The fitted score as a function of `p` is

```text
f(p) = fixed + a (2p - 1) + w [ H((p+c)/3) - (H(p)+H(q)+H(r))/3 ]
```

Here `H` is binary entropy in nats. The coefficient `a` includes the sign of the final vote and `w` is negative. For finite logits, both known probabilities are strictly between zero and one. The [concavity argument](PLAN.md#exact-computation) gives a unique maximum inside the interval. Setting the derivative to zero gives

```text
p (3-p-c) = k (1-p) (p+c)            k = exp(-6a/w)
(k-1) p^2 + [3-c-k(1-c)] p - kc = 0
```

The polynomial is negative at zero and positive at one. Solve for the interior root and evaluate the score there and at the endpoints. The offline computation uses 70 decimal digits and reconstructs probabilities directly from the recorded gaps. It checks that every stored upper bound covers that maximum and recomputes each opened score. For each unopened request, its maximum must fall below the recomputed fifth score. A numerical tolerance of `1e-12` applies to opened scores and is required as minimum separation on skipped ones.

This is a numerical check of the recorded inputs. It does not certify an arbitrary implementation, precision, coefficient set or future batch. A batch with no skipped reads has no skip margin to report. A different fitted model would need its own analysis.

## Reproduce

```sh
python3 -B -m unittest -v test_check_bounds
python3 -I -B check_bounds.py
```

The tests exercise invented gaps at saturation, a zero linear term, unread states, a false upper bound and an incorrect ranking. The second command requires the final published measurements. It reproduces each batch cutoff, the maximum for every unopened request and the distance between them.
