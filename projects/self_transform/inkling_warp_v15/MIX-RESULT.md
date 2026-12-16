# A mixture of two histories cannot reach 42 on these validation scores

**The exact maximum was 39 correct paths out of 64 for any tested pair, even if we used all the answers to set three independent coefficients.** Learning the coefficients on five domains and predicting the sixth yielded at most 35 across the six rotations. Examples and the edit together in a single history got 37. The [required score](MIX.md) was 42. Close this family of two-history mixtures.

[All six comparisons](MIX-TABLE.md) · [Decision intervals](receipts/potential01.mix.json) · [Original measurements](POTENTIAL-RESULT.md)

## Why this is a limit

Within each phase the required token beats one competitor over an interval of possible coefficients. Intersect those intervals until the whole phase succeeds. A complete answer with different coefficients for operations, names and values then requires one point in a three-dimensional box. On the recorded scores the set of successful requests can change only on a boundary. We checked the endpoints themselves as well as one interior point between consecutive boundaries. At a tie the lower token ID wins.

This covers coefficients from −1 through 2, including extrapolation and both originals. The best coefficient triple fitted to all domains used either examples versus examples with the edit or the edit versus examples with the edit. For both of these pairs, rounding the chosen coefficients to FP32 lowered the count from 39 to 38. Those are counts under the recorded scores with rounded coefficients. They do not bound every finite-precision kernel or a policy that changes coefficients within a phase.

For the transfer check even the boundary list came only from the other five domains. The selected single coefficient combined examples with the edit as alternative branches. It reached 35 on the excluded domains together, matching examples alone. This is a diagnostic on reused validation data. Earlier model choices had access to the same domains.

## Reproduction

All 422 legal decisions used identical earlier answer tokens and differed in prompt or attention program. The recount verifies all original unmixed outcomes. Direct enumeration of 26,973 score and coefficient combinations checked ties and crossings. Two independent grading processes took 1.23 and 1.18 seconds and peaked at 534,167,552 and 506,937,344 bytes. Their interval files matched exactly. Run `python3 -B mix_scores.py potential01` after checking [the manifest](MIX-RESULT.sha256).

No new model work, free generation or reserved material entered this calculation. Maintaining two contexts would require charging for both histories on a single checkpoint.
