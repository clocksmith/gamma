# Can any reweighting of two earlier states preserve the third pass's decisions?

A single lost decision falsifies exact replacement. It is harder to show that a whole class of replacements must lose useful decisions than to show that one poorly fitted predictor does. This validation-only diagnostic fixes the existing forward word classifier and allows an oracle to choose **different arbitrary real coefficients at every word**, even with access to the answer.

## Claim under test

Consider the layer-17 endpoint at each marked word after the first two core visits, x and y. Let the replacement z be any vector in their span with norm at most 48, the radius of the frozen normalized classifier input. This contains all normalized mixtures of those endpoints, including arbitrary nonlinear functions of their angles and scalar metadata. An operator with only these vector inputs that commutes with every common orthogonal change of coordinates lies in their span. Reflect the entire orthogonal complement, fixing both inputs. Its output must also be fixed, so the output has no component in the complement.

This argument does not apply to an operator supplied with additional vector directions, other tokens, channel-specific basis vectors or weight tensors as inputs. It also does not describe a two-port continuation through six nonlinear layers. We are testing a bottleneck for **this frozen classifier**. A changed readout is an important competitor. This is separate from the [two-port generation experiment](SHORTCUT.md).

## Certificate

For the third pass's predicted class t, choose some convex mixture of other classes. Let v and b be the weighted-average classifier row and intercept minus t's row and intercept. For all eligible replacements, the advantage of the competitor mixture is at least

    b − 48 ||projection of v onto span(x,y)||.

If the lower bound exceeds 1/1024 logit, some other class must beat t for every eligible z. Ties need no special assumption. Obtain mixtures numerically from vertices, edges and triangles of the two-dimensional projected class differences. Then round their weights to nonnegative integers summing to 2³⁰ and **prove** every reported exclusion using integer arithmetic on the exact binary32 input values and decoded coefficients. The search can miss witnesses. A miss is an unknown. It does not prove reachability.

Store A = x·x, B = x·y, C = y·y, D = x·v, E = y·v in fixed-point form. The squared projected norm is

    (C D² − 2 B D E + A E²) / (A C − B²).

The two input vectors may be scaled independently without changing this ratio. Check positive determinant and strict positive margin before squaring. Include the coefficient scale and integer counts in the comparison. Recheck every successful certificate in independent standard-library code. Release sufficient statistics for checking the inequality and label the dependency on the captured inputs explicitly. This is a statement about real mixtures of stored values. Hardware arithmetic that leaves this span or changes the classifier is outside the theorem.

## Fixed falsifier

Use exactly 959 validation words from 64 English EWT documents in the archived forward run. Exclude the 80 development documents and the entire independent reserve from this calculation. Require the reloaded third-pass head to reproduce its recorded validation counts. Validate the predicted class from integer projections against all classes. Report earlier states through that same head, the archived independently fitted second-pass head, and the oracle upper bound on **retaining** third-pass successes. Failed third-pass answers may be corrected, so separately bound total attainable correct answers. The previous reading-order gate remains failed.

Eight certified losses among the 748 correct validation words rule out even 99% preservation of these successes. At least 38 would force losses above 5%. A failure to find eight is inconclusive. There is no claim about new tasks, complete generation or serving speed. Use one thread on Mars, at most two GiB of working memory and ten minutes. No model load or refit. Examine only recorded activation files verified against [the manifest events](receipts/words01.jsonl), the published packet, validation prompts and original validation keys. Freeze sources and score criteria before calculation.
