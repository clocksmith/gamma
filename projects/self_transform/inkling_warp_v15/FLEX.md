# How much freedom remains when the factual routes must stay fixed?

A single bias change must satisfy many constraints at once. Shortest paths provide a sufficient construction and a separate necessary bound for changing a discrete selection. The target is membership change on unmodified prompt states under the constraints from complete factual paths. There is no learning or model cloning here.

## Calculation

At each of the 24 second- and third-visit slots, hold fixed **all** ordered top-eight selections on the original 16 probe prompts, including the one with a wrong answer. For each of the seven adjacent selected pairs and the eighth expert against each outsider require that the higher i continue to outrank the lower j. For score plus bias r, changing the table by d yields the difference constraint

    d[j] − d[i] ≤ min over protected occurrences of (r[i] − r[j]).

Use the actual sigmoid and bias FP32 values widened to double to compute r and the gap. Bias magnitude and changes are bounded by two, sigmoid by one. Each expert's two FP32 additions have total absolute error at most 2⁻²¹, including subnormal values. Allow 2⁻¹⁹ per pair, more than the sum for two experts and double arithmetic. The stable sorter remains the authority on ties.

For a sufficient set subtract the guard and round down to integer units of 2⁻¹¹. If a protected gap is within the guard, force both endpoints to zero and retain their existing order. Impose ±127 through a constant vertex. The outer relaxation instead adds the guard, rounds up to units of 2⁻²⁸ and allows offsets up to two. This contains every legal table in the chosen range. The upper bound does not apply to larger values.

Use integer all-pairs shortest paths D. For any selected i, the vector d[j] = D[i,j] − D[i,constant] realizes the largest allowed relative increase of **each** other expert over i simultaneously, by the triangle inequality. Replay all 128 such integer vectors against every protected comparison with the original FP32 addition order. Count an unmodified task decision as provably flippable if some outsider beats a selected expert by more than the guard using one of these vectors. Count it as possible under the relaxation if any such pair can even approach a tie within the guard. These are bounds on individual positions with independent choices of a single-slot program. They do not count simultaneous changes or assert anything about unseen states.

For a live check, at each slot choose the source vertex with most guaranteed selected-to-outsider violations on bare prompt states, ties by index. Store its vector in a 3,160-byte int8 packet. Bind all 24 slots together. Require every protected ordered ID, factual logit bit and recovered model bit. Later task activations may change, so no task coverage claim follows for this composite. Independently bracket the exact answers on eight small fixtures by checking 5,000 possible tables.

## Inputs and decision

Use the [same CPU setup](MASK.md). Run on the 16 original development prompts and three variants with one, two or four original training examples. This yields 64 contexts, all from 16 tasks. Count each unique processed prefix node once per batch. Measure eighth-to-ninth and minimum ordered margins on all 48 visits. Also measure whether adding a common 2⁻¹¹ in raw FP32 changes any order. A common shift in exact arithmetic cancels. Do not presume floating addition keeps that invariant.

Only the original bare prompt positions at the 24 editable slots determine the 20% [reachability condition](SMALLFIT.md). A sufficient fraction of at least 20% clears that part alone. An upper bound below 5% retires this mechanism in range. An interval straddling a threshold is inconclusive. A failed quality check stops useful-composition work independently.

Verify FLEX.sha256, SMALLFIT.sha256, ROUTES.sha256, MEDIATION.sha256, MASK.sha256 and CPU.sha256. Use `python3 -Bu flex.py NEW_DIR` within 25 minutes and 52 GiB on the worker. Return the log as receipts/flex01.jsonl and packet as receipts/flex01_witness.bin. Recount via `python3 -B flex_report.py flex01`. No answer keys, reserves or raw hidden states enter the receipt.
