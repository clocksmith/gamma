# Which part of the loss did the updates reduce?

This is an additional diagnosis of the [archived fitting experiment](../revisit/PLAN.md). It leaves its tests unchanged. The idea follows inspection of the three publicly reported v10 endpoints and their zero-factor gradient logs. At the time of writing we had also verified original three-step tensor parity on the first extended run and inspected the startup derivative summaries. We had not inspected any extended endpoint or post-initialization SVD predictions. The old tasks are known, and none is confirmation evidence.

## Exact split

For an opposite-answer pair let p and n be the YES margins on the positive and negative items. Let c=(p+n)/2 and d=(p−n)/2. At an additive offset b the pair contributes

    [softplus(−d−c−b) + softplus(−d+c+b)] / 2

to the average cross-entropy L(b). Convexity gives the best private intercept for that pair, b=−c. The value is softplus(−d). Write D for its average over pairs and H for the minimum of L(b) over one common offset. Then

    L(0) = D + (H − D) + (L(0) − H).

All three terms are nonnegative. The last is the loss avoidable by one common offset. The middle is the remaining cost of inconsistent pair centers, weighted by the gaps. The first depends only on within-pair gaps. The first two terms cannot change under a common logit shift. The last term requires only scores and class counts since the derivative equation for an optimal common intercept uses only those counts. D requires the labeled pairing. A change in D can reflect a larger gap with unchanged ordering. No term alone measures new knowledge or explains a causal mechanism.

## Paired checks and falsifiers

* For the original three updates compare steps zero and three, pooling the three fitting sets with equal weight. If the loss falls and **more than half of that fall** is the decline in L(0)−H, the main reduction in this sample is reproducible in magnitude by addressing an offset. Otherwise reject that specific explanation. Also compute L(b*) at step zero and compare it directly with the observed final value. No fitting score or validation label changes the optimization.
* Apply the same test separately to the four extended settings between their own initializations and step 25. Compare each with the common unedited start too. Record all components even if the total loss grows. A ratio of term changes can exceed one if another term worsens. Do not clamp negative contributions.
* Evaluate each validation stream at zero and also at the offset estimated **on its own eight fitting outputs**. For the joint arm report only zero as the operating point. Its optimized common offset is a bound only. Never fit on validation labels or recalibrate a joint stream without supports.
* Independent check by bisecting the sum of tanh half-margins, direct pairwise recentering, constant-shift perturbations and a separate recomputation of every loss from recorded logits. Read no blind files. Verification uses the CPU logs from each fit, no new model calls or optimization. No claims of a new loss or a deployable improvement from the identities.

Separate follow-up hypothesis, conditional on the primary three-step test above. If the offset term accounts for more than half the fall, try training a control whose weight gradients cannot spend an update on a shared logit shift. Freeze its code, score, effects and feedback constraints separately. Do not select any new schedule by validation performance. This does not reopen the narrative panel.
