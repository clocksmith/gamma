# Self-Transform, working revision

Draft. The reviewed upload slot and its 13-page source remain unchanged.
The owner asks whether one checkpoint can become many useful specialists,
undo edits without keeping original weights, and improve how it edits itself.

The claim to test is narrower. A comparison against stopping credits a
proposer with continued training. A comparison against unedited generation
can similarly credit a weight program with a decision the base already got
right. We can isolate these effects with matched continuations and separate
content, representation and restoration checks.

* Keep the v1 matched writer experiments and both proposer snapshots from
  the [frozen archive](../../../docs/papers/self-transform-matched-state).
* Use [IQ03](../inkling_warp_v3/README.md) only for replay and cost.
  Report the fresh integer comparison and the formatter separately.
* Prior art includes [ROME](https://arxiv.org/abs/2202.05262),
  [Integer Discrete Flows](https://arxiv.org/abs/1905.07376),
  [Transformer²](https://arxiv.org/html/2501.06252v1),
  [LoraHub](https://arxiv.org/abs/2307.13269) and
  [W-ISA](https://github.com/eax/w-isa). No first-edit or first-router claim.
* Open for independent review, author approval and any submission. Do not
  attribute model-directed self-improvement to an externally fitted edit.
* The [new pairs](../inkling_warp_v5/COMBINATION.md) test behavioral
  composition. The staged text formatter ties the programs. The
  [free-text compiler](../inkling_warp_v5/DISPATCH.md) is scored strictly.
  Choosing among [three actions](../inkling_warp_v5/CHOICE.md) is a
  separate controller test. Neither controller updates its own strategy.
* The [matched fork](../inkling_warp_v6/README.md) tests a controller that
  updates its prior over readout exchanges. Both arms continue fitting.
  The base already got every post-fork decision right. The result rules
  out the proposed gain on this stream and cannot identify whether a
  better selector would help on harder tasks.
* The [binary16 projection study](../inkling_warp_v7/README.md) moved
  beyond final readout exchanges. The nonlinear program passed its
  inverse test and failed its decision test. This experiment permits
  no claim about autonomous selection, a nonlinear advantage, or a
  predictive rule on unseen tasks.
* [CL01](../inkling_warp_v8/README.md) supports exact recovery of one
  quantized projection across 100 scheduled transitions. Its fitted
  sine program corrected one decision that plain translation also
  corrected. No distinct nonlinear advantage, autonomous routing,
  sealed quality win or strict 20 ms bound was established.
* [Reversible half-precision merges](../inkling_warp_v11/native/README.md)
  recover nine FP16 projections whose starting words belong to a smaller
  alphabet. The guarantee depends on that alphabet, a bounded shift and
  use of the identical factors. An ordinary merge with a small stream of
  ambiguity indices also recovers every original word.
* The [extended optimizer comparison](../inkling_warp_v11/revisit/README.md)
  repeated the earlier three-step adapters exactly. No recipe qualified
  on all three tables. The [loss split](../inkling_warp_v11/attribution/)
  distinguishes effects of a common cutoff from changes in separation.
  It describes the scores and gives no causal allocation of the updates.
* A [one-matrix bound](../inkling_warp_v11/extent/) holds for every sign
  program in one 448-byte family on the clean quantized projection.
  It bounds approximation of a weight change. It does not constrain
  different sites, task performance, or what a trained adapter can
  achieve without copying this change.
* For [one prescribed output map](../inkling_warp_v11/fold/) the best
  rank-eight correction has 96.29% relative error. An in-place word
  transformation has 4.99% error and exact original-byte restoration.
  The tolerance requires rank 63 at this site. Any simpler method that
  implements the rule directly can bypass this rank restriction.
* On [64-way routing](../inkling_warp_v11/route/), the
  [sign edit](../inkling_warp_v11/bithead/) fits one bit per coefficient.
  Eight trained or regression-based low-rank corrections lost to it.
  An external binary classifier of identical serialized size did better.
  The second reversible edit tied a classifier with the same 18,496-byte
  budget and surpassed rank eight by 16.21 percentage points. Those
  comparisons use the same frozen hidden representations.
  Development data supply no independent confirmation.
* The [fitting-rank result](../inkling_warp_v11/decision_rank/) holds
  under real arithmetic at the specified head. The [finite test](../inkling_warp_v11/finite_rank/)
  concerns one explicit construction. The [simultaneous readouts](../inkling_warp_v11/lanes/)
  use tagged words with separate decoding. They share a task and are
  selected externally.

* [Real public factor pairs](../inkling_warp_v11/peft_live/README.md)
  test complete execution and return to the integer representation.
  Sixteen repeated questions do not establish domain competence.
  [Replacing two updates](../inkling_warp_v11/complex_turn/README.md)
  also reproduced erroneous continuations. [Rotation](../inkling_warp_v11/complex_budget/README.md)
  can improve coding without benefiting from the rotation of live weights.
  The effect missed the required margin.
* [Moving attention](../inkling_warp_v11/split17/README.md) alone
  did not teach which person qualified. None of the query heads
  newly reached the cap at initialization. The split fit missed
  its training criterion, so the result concerns that recipe.
* [Calibrating a change](../inkling_warp_v11/phase_response/README.md)
  preserved internal responses better than an earlier weight-only
  procedure. Three paired functions received the same search as three
  ordinary transformations. The selected turn missed the comparison.
  The experiment holds inputs fixed at each projection.
* [The rank argument](../inkling_warp_v11/response_rank/README.md)
  grants a continuous competitor access even to the evaluation inputs.
  It cannot exclude the same ranks after rounding. The
  [phase limit](../inkling_warp_v11/radius/README.md) concerns
  reorientation of fixed pairs. It allows unlimited angle information.
* [Finite optimization](../inkling_warp_v11/phase_exact/README.md) resolves
  the four remaining single-step comparisons at the level of pooled releases.
  Changing partners or adding a translation can escape this limit.
  [Learning a turn for coefficient coding](../inkling_warp_v11/phase_path/README.md)
  gives small gains and misses the prescribed transfer margin.
* [Changing the plane](../inkling_warp_v11/phase_plane/README.md) escapes
  the fixed-pair limit. Adding the same field reproduces the desired
  change more closely. The advantage of the turn concerns row lengths.
* [The native inverse](../inkling_warp_v11/native_phase/README.md)
  stores the missing rounding information in active words. The count is
  optimal on the free positions. The comparison about the number of
  changes missed its twofold target. All factors remain available.
* [Rank-coordinate turns](../inkling_warp_v11/native_gauge/README.md)
  can restore all 120 ordinarily merged projections while the complete
  adapter remains resident. Unsigned permutations suffice. Exact recovery
  covers the compiled factors and the starting binary16 model arrays.
* [Joint recovery](../inkling_warp_v11/native_joint/README.md) includes
  every original adapter byte while allowing one low bit of eligible
  binary16 weights to change. Four methods passed. The stronger binary
  code caused the smallest disturbance in all five families.
* [Adapter training](../inkling_warp_v11/duel/README.md) failed the
  prespecified fit test in all ten settings. [Exact bounds](../inkling_warp_v11/frontier/README.md)
  exclude monotone recombination of these scores as a way to match
  two stronger controls on particular groups.
* [Resident switching](../inkling_warp_v11/resident/README.md) preserves
  every decision and returns both integer arrays exactly. All methods
  lose five unrelated decisions under the three-way stack. No 5% speed
  advantage appeared on the CPU stream.
* [The row turn](../inkling_warp_v11/phase_sphere/README.md) nearly
  minimizes error at fixed integer length. Simple addition wins on
  these matrices with no length restriction. There is no behavioral
  claim.
* [Three retained adapters](../inkling_warp_v11/native_library/README.md)
  demonstrate inactive storage and exact recovery. The
  [movement advantage](../inkling_warp_v11/phase_rate/README.md)
  applies to uniform codes under one-axis moves. Allowing both
  axes to move changes which code wins.
* For six pairs, the [parity lower bound](../inkling_warp_v11/phase_nonlinear/PROOF.md) covers every parity function, allowing unequal classes. The strict separation is in expectation under a specified distribution with one change per pair.
* In [seven physical trials](../inkling_warp_v11/phase_bank/README.md), all binary and phase codes retained all three public adapters. Six-pair phases meet the movement target only under the one-axis restriction. A grading correction checks both compressors against their own lengths.
* The [four-coordinate bound](../inkling_warp_v11/phase_four/README.md) covers all fixed decoders under two distributions. The gap to independent contributions is strict on three or four ternary axes. [Free reassignment](../inkling_warp_v11/phase_prices/README.md) can reverse the result at many starts.
* [Quarter turns](../inkling_warp_v11/phase_shell/README.md) maximize sums of the largest worst-direction responses for four commands in a recoverable pair. Actual training loss is outside this bound. The hundredfold gates failed.

The [comparison across all groups of order 16](../inkling_warp_v11/phase_groups/PROOF.md) leaves the sharp minima unchanged. The [four-adapter check](../inkling_warp_v11/phase_many/README.md) measures capacity and expected change counts across sixteen shifts. It misses the required saving in one state.

* One [448-byte query rotation](../inkling_warp_v11/query/PRIMARY.md) beat a rank-four adapter on two-person amendments. The [threshold audit](../inkling_warp_v11/phase_margin/README.md) explains why this local advantage and the ordering improvements on a different group do not establish superiority. No group showed more correct items and complete pairs than the strongest combination of adapter counts.

The published [AntiLoop control](../inkling_warp_v11/loop_decision/README.md) started a thought on all 24 histories. In a [separate installation](../inkling_warp_v11/native_live/README.md), both the binary and quarter-turn encoders reproduced the ordinary merge’s initial decisions and returned the numerical adapter and binary16 starting arrays. Later logits differed. No corrective behavior can be attributed to these deployments.

A [second source](../inkling_warp_v11/phase_transfer/README.md) supports one competitive claim. In 16,192 bytes Triple beat the three in-budget trained low-rank readouts under the registered accuracy and contributor criteria. It missed against the best native and external alternatives. Installing and restoring the readout also cost more than the cached scoring saved at this request count. The [shared-direction comparison](../inkling_warp_v11/phase_pencil/PROOF.md) shows why requiring coupled operations in a subspace is insufficient to establish a useful end-to-end advantage.

The [public reference study](../inkling_warp_v12/teachers/README.md) separates higher likelihood from correct completion. The [bounded-turn comparison](../inkling_warp_v12/turns/README.md) also lacked the errors necessary to qualify a teacher. The [paired weight instruction](../inkling_warp_v12/lifts/README.md) restores accepted single-precision words. On three full generated projections even the faster verification regime missed its worst-case timing requirement. A switch on generated data supplies no evidence of a better model.

A later [language comparison](../inkling_warp_v12/generation/README.md) found an example in which fitting and removing a term answer different questions. The 4,092-byte turn and harmonic program solved eight known development requests. Removing the turn or both waves cost one. Refitting a general real shear recovered all eight. The equally small two-bit adapter, the learned shear, four examples and the larger rank-four adapter produced the same token sequences as the combined fit. The 2,048 versus one rank contrast applies to matrices, with no observed benefit on these outputs. The [optimized switch](../inkling_warp_v12/gqa_cpu/README.md) used three variants of this one behavior.

For one [punctuation choice](../inkling_warp_v12/punctuation/README.md), additive changes in scores predict the win obtained by composing the turn and the waves. A separate [finite encoding](../inkling_warp_v12/residues/PROOF.md) reaches every in-range BF16 source without a stored exception list. The bound minimizes worst-case encoding displacement under fixed sign and ordinary code assignments. It does not predict an increase in task scores.

With three bounded operations and the measured magnitude limit, one carry bit per center is sufficient after reassigning exceptional BF16 values. Seven bits permit a more accurate representation on small movements but require a range check. On the [492-byte development comparison](../inkling_warp_v12/micro/README.md) every trained program emitted the wrong opening token on all eight functions. No size lower bound follows.

Recovering small weights [reduced error](../inkling_warp_v12/precision/README.md) without changing any of the 281 generated tokens. A [separate CPU test](../inkling_warp_v12/residue_cpu/README.md) timed already registered transitions. With both source and destination checked, one missed 20 ms. There is no measured four-skill serving advantage.

A model with access to the correct preceding answer tokens can obtain 796/808 fitting tokens without the input request on one [policy task](../inkling_warp_v12/decisions/README.md). Increasing a training measure of ordering harmed complete programs in this example. A classifier given an explicit generator solved [108/128 two-request jobs](../inkling_warp_v12/dispatch/README.md), while the best of twelve alternatives completed [38/128 calls with arguments](../inkling_warp_v12/slot_calls/OUTSIDE.md). These are development screens. Neither result estimates a minimum necessary matrix rank.

The [two-byte inverse](../inkling_warp_v12/narrow_merge/README.md) kept the original BF16 word recoverable through 100 changes by embedding some source information inside active FP16 values. We never needed a clean matrix. A [separate index](../inkling_warp_v12/recovery_cost/README.md) also restored those originals while preserving the ordinary rounded outputs. It cost at most 10,250 additional bytes. We have no evidence here of an end-to-end serving win.

In [repeated switches](../inkling_warp_v12/stack_drift/README.md), the nearest-BF16 source estimate left five wrong FP32 words after 100 changes. Local repair matched its own direct images on every change. A four-byte array costs as much as a BF16 model plus its backup at these sites.

A [two-byte integer code](../inkling_warp_v12/integer_bridge/README.md) recovered the original BF16 bytes after 100 moves on the same four frozen programs. All ten intermediate empty states were integer grids. Recovery information remains inside the weights. A separate index preserving the ordinary integer results used another 197,624 bytes including offsets and had lower error on all 15 combinations. This is an arithmetic result.

The [three fitted paired maps](../inkling_warp_v12/integer_complex/README.md) restored all BF16 source words at two bytes per weight. The scalar writer missed the time budget. A [second layout](../inkling_warp_v12/inactive_heads/README.md) used spare bits in disjoint heads, equalling a 131,396-byte external index on every effective weight and 96 matrix products. This storage result depends on the shared set of unaffected channels. The three programs address one task.

On the 32-operation task the [ordinary LoRA curve](../inkling_warp_v12/slot_calls/RANKS.md) ranged from 26 to 46 complete calls out of 128. Rank 32 gained nine over rank four, below the required twenty. Both lost the same previously correct factual answer. [Four retrieved examples](../inkling_warp_v12/call_parts/TABLES.md) matched the rank-32 count of 35 on 101 requests with an unseen argument value. These results stop this task before a compact fit. They do not establish how often another task will separate the two ranks.

The [initial gradient](../inkling_warp_v12/call_gradients/TABLES.md) was concentrated, yet pure delimiters and stop contributed only 11.6% to its leading four directions per site. The joint energy fraction fell from 91.16% to 81.73% after fitting rank four. Only one of three output projections fell by 15 points. The two predeclared explanations missed their thresholds. [Key projections](../inkling_warp_v12/call_sites/TABLES.md) needed more directions by the median 90% energy count than the other four matrix types. This describes first derivatives on 256 fitting requests. It cannot predict a winning edit.

The [single-buffer test](../inkling_warp_v12/phase_service/README.md) combines previously separate checks. With three projections at two bytes per word, the sibling program passed eight development functions and preserved all 15 original factual successes. The slowest of 100 verified changes took 12.83 ms on six CPU threads. Registration took 136.42 ms separately. The BF16 bytes and the digest over all 822 tensors returned to their original values. Equal-byte unmerged LoRA, real shears and four examples emitted the same 281 tokens. The maps address one task and were selected externally.

The [timed comparison](../inkling_warp_v12/head_service/README.md) tested the alternative that embedding the inverse information in unused heads would reduce total time to answer. Embedded recovery avoided the index's 131,396 bytes. It saved 5% in one round against the index, one against fused LoRA and none against library LoRA. Each comparison required eight. The [corrected recount](../inkling_warp_v12/head_service/CORRECTION.md) holds the baseline reader constant. Faster switching alone cannot overcome the measured cost of the rest of generation under the [fixed-work assumption](../inkling_warp_v12/head_service/ACCOUNTING.md).

A [shared rank-one edit](../inkling_warp_v14/README.md) solved 15 of 16 development functions after direct fitting. The sine and linear lifts each solved one. The public specialist and the rank-one edit shared 14 successes. Four demonstrations reached the ceiling. The [quality decision](../inkling_warp_v14/DECISION.md) leaves the reserve closed.

The [removal test](../inkling_warp_v14/COVERAGE.md) isolated a poor choice of compression target. The specialist's 72 query, key and value updates alone solved none. Removing them preserved all 15 successes. The experts and output head remained together, so the experiment cannot tell which is sufficient. Direct fitting allowed changes at the routers and also changed the loss.
