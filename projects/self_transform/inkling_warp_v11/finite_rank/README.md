# One common score changes 480 decisions after finite-precision saturation

The [rank-two construction](../decision_rank/README.md) gave the correct class a strictly higher raw score on all **512 fitting requests**, with a minimum gap over 229 in FP32. After applying the CPU reference's 30 tanh(z/30) in FP32, **488 examples had a tie at the top and only 32 were correct**. Eight of the ties went to the target. All ties use the lowest destination index.

A third component subtracts the same number from every class on a given request. In real arithmetic it leaves every raw pairwise difference unchanged. It puts the winning score back near the range of the original scores. All **512 winners were again strict after the cap**. Half-precision factor storage with FP32 arithmetic gave the same counts and a much smaller worst capped gap of 0.060. All three predictions in the [fixed test](PLAN.doc.jsonl) held.

[Full metrics](TABLES.doc.jsonl) · [Decisions and ties](verdict.json) · [Stored coefficients and scores](runs/) · [Independent calculation](assess.py)

## What this demonstrates

A mathematically monotone cap can erase differences when evaluated in finite precision. The change in raw margin from rounding the FP32 factors was at most 0.65 for either construction. Every desired raw margin was still positive. The deployed tie rule, the scale and the chosen representation matter. Other rank-two solutions could do better. Reading the raw logits before the cap would also retain all winners.

The solution used all fitting labels, the full feature matrix and weight changes with Frobenius norms above 300,000. It carries no practical accuracy or efficiency claim. The model received no new requests and no specialist was installed. The smaller rank does not explain the difference on [the 1,024 other requests](../route/README.md).

## Verification

In this directory run **bash verify.sh** with NumPy and Python 3.10 or later. The second implementation scores the serialized factors, checks the FP32 raw outputs against the corresponding FP64 products using a forward error bound, checks every capped entry, and recomputes all decisions. Add WITH_TENSORS=1 for PyTorch fixtures. Set MODEL to the pinned Inkling directory and WITH_CHECKPOINT=1 for an additional comparison against the original rows. Without the model, the second implementation takes the committed FP32 base scores as given.

To regenerate, use an empty directory. Set STUDY to the absolute projects/self_transform directory, FIRST to the [bithead directory](../bithead/README.md) and MODEL as above. The fitting matrix comes from the existing nearest-neighbor packet. The FP32 implementation used one CPU thread on Jupiter. Other libraries may round differently.

~~~sh
bash "$STUDY"/inkling_warp_v11/finite_rank/stage.sh
timeout 5m bash start.sh
~~~
