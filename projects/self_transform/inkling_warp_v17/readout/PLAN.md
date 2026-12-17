North-star link: Can Inkling use one neutral reading and an independently learned decision for each project without storing or rebuilding any project history? Compare the same read with standard adapters and a joint history, with 40 roles and up to 16 corrections per role.
Headroom check: A forced common decision misses at least 140 of 480 requests. Each later arm can reach at most 160. A five-point gain (eight pairs) fits only if the best competitor is at 152 or lower. This diagnostic will record the actual baseline. An earlier binary task used different decisions and cannot establish headroom on this one.

# Keep the shared reading independent of the projects

**If two projects use the exact same input, their preferences can live in two independently removable decisions after one model call.** Measure the quality lost by keeping all corrections outside Inkling's attention. The neutral prompt still describes two projects named A and B. It does not encode either project's labels. Disable an absent project by omitting its decision file. This preserves the exact public framing. A user who asks a differently worded question after removal could get a different answer.

## Why this comparison

The previous jobs asked unrelated questions in sequence. Earlier [order tests](../../inkling_warp_v16/position/RESULT.md) gained nothing by swapping them. Here two judgments refer to one question and one text. Both required choices exist in a single four-way distribution. The [practice jobs](../practice/RESULT.md) showed that removing one project from a joint context required replay of the survivor. A decision made after a neutral read can remove a project without another prefill. A plain classifier and a sparse ordinary output adapter have the same opportunity.

Use only the [frozen histories](../PLAN.md). Score the original uncorrected decisions from every method. For the independent read, use the no-feedback run. For a stronger adapter competitor, allow the full shared set history and the retrieved history as well. Never interpolate a second token following a different first token from the one observed. Use the solo binary history for two separate binary output adapters. Exclude the two-token joint answer from these corrections because a changed first answer would need another forward pass.

## Numerical prerequisites

Use the final norm and six BF16 rows, in grammar order, from the original local checkpoint. Never transfer a checkpoint. Use the final recorded readout before normalization, reconstruct RMS normalization, apply its learned scale, project to the permitted output rows and apply the same tanh cap of 30. Stop the relevant arm before fitting if a raw decision differs or the largest absolute error on the allowed scores reaches 0.0002. Count repeats and removals in this audit. Before locking the practice extraction an incorrect hand ordering of B and Both failed. The fixed extraction checks token IDs against the actual grammar. The real worker always used the frozen grammar. None of these replays is a measurement of deployed device latency.

## Information and validation

Keep all 160 later labels and observations out of every fit. Use only chronological earlier predictions, observations and authorized labels. Save each proposed learner and its digest before processing the later requests. Record elapsed work on one CPU thread. Count the original prefill, owner feedback, extra bytes, confirmation and reply costs, recovery and any additional observation traffic. Hold to the same 60-second ceiling per family, including original confirmation work and any additional fitting for that method. Check unchanged base observations and restored predictions when dropping a project. Report the complete joint score, conflicting decisions and both role scores. A learner that cannot match the strongest simpler method on both overall and conflicting items fails quality. Do not choose which role to report after scoring.

This is a development comparison. Cheap per-role classifiers are suitable for decisions with fixed answers. No general text generation, in-place editing or unique mechanistic advantage follows from one classifier. The [larger model](../peer/PLAN.md), ordinary application code and independent confirmation remain essential.
