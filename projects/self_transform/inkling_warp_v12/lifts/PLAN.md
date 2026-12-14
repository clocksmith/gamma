# Exact paired maps in ordinary resident weights

## Prior to fitting or trial on a resident model

The public [qualification](../teachers/PLAN.md) runs independently. No model input, assessment label or adapter values enter the generated tests. We ask first whether mechanics can give an ordinary FP32 CPU projection, an explicit inverse and exactly the starting words without keeping a second weight array, even when two specialists have different angles, amplitudes and pairings. Previous integer studies restored a chosen quantization.

### Invariant

Use the fixed grid of integers of absolute value below 2^24 with real unit 2^-23. Each is exactly representable as a single-precision IEEE value. Only +0 represents integer zero. A pair belongs to the active set if both values are exactly on the grid. A pair containing an off-grid word or signed negative zero is the identity for that step, never rounded into it. Reject nonfinite inputs. Only accept a change if every active pair will end on the same grid. Always return +0 for a computed zero. The two images are disjoint and applying the inverse tests exactly the same membership. No saved exception mask. Measure how many words are excluded and how many actually move.

At each active pair use signed 64-bit temporary arithmetic. Round ties away from zero. A plane has three signed coefficients controlling a turn and two bounded shears independently. The half-angle tangent is a = 16t / D for a signed byte t and D = 16384. Derive b = 2a / (1 + a²) rounded to the nearest multiple of 1/D. Apply these triangular moves in order.

    x -= round(a y)
    y += round(b x)
    x -= round(a y)
    x += round(g sin(y))
    y += round(h sin(x))
    x += u[c] A[j] 2^s
    y += u[c] B[j] 2^s

The periodic function has period 2^20 grid units, tabulated at the nearest of 1024 phases with ties toward the higher index, amplitude D and signed coefficients g,h in units of 256 grid steps. We use a pinned table and exact division by D. The other coordinate c spans 2,304 positions. For the real-shear arm the same three parameter bytes each control an independent linear shear at 16/D. A translation-only arm disables all three. Reverse the order and subtract each increment with the same rounding. There is no floating-point trigonometry in the program executor. A rotation approximates multiplication by a unit complex number. A harmonic shear is invertible on pairs and need not be complex analytic. No theorem about real orthogonality after rounding is assumed.

Each instruction selects a projection and a pairing. For the output projection index the 3,072 input coordinates as 24 groups of 128. Toggle bit 0 for neighbors, bit 6 for two halves of the same group and bit 7 for two neighboring heads with equal within-head coordinates. For query projection use the corresponding output rows. Use the lower member first, in increasing order, for each of the 1,536 planes. At a site parameter values can be shared by deterministic equal consecutive groups. A fully independent step costs 2,304 + 5 × 1,536 parameter bytes. The compact choice uses 24 + 5 × 24. Charge framing separately. The decoder carries the table. No step may touch any external state, run a prompt or infer the current task.

### Falsifiers

* A different bit, including a signed zero, on any generated boundary test or any direct versus peeled state fails the implementation. Compare to a separately written scalar reference. Require malformed or overflowed instructions to leave every matrix word unchanged after preflight. Require at least 100 randomized generated round trips. Test a full-size 2,304 × 3,072 projection on one low-priority local CPU worker before use on a real checkpoint.
* In a physical session require identical starting and recovered bytes including the exceptions, all sites checked before commit, independent recovery of B after A then B, and a return to the same base logits. Reverse the suffix, remove the unwanted operation, replay the suffix. No claim of commutativity. Report timings with and without verification. Report compilation, live storage, workspace, encoded payloads and read bandwidth separately. No accelerator or full model performance follows from a generated test.
* Training uses true gradients through the shared recurrent graph with a continuous relaxation for the discrete coefficients. The discrete program determines forward answers. A training improvement, nonzero fitted angles, or greater numerical rank alone is insufficient. Any behavioral claim requires separate held-out gains against translation, ordinary real shear, budget-matched LoRA and the original teacher. Give the strongest simpler competitor the same data and count search.

Related approaches include [LoRA](https://arxiv.org/abs/2106.09685), [Givens fine tuning](https://arxiv.org/abs/2404.04316), [orthogonal butterfly layers](https://arxiv.org/abs/2311.06243) and [integer discrete flows](https://arxiv.org/abs/1905.07376). Pair rotation, orthogonal parameterization and integer coupling each have precedents. The open question is a useful advantage of learned reversible operations under a measured serving constraint.
