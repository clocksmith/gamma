# Does a 3,072-number table specify membership, mixture or both?

**One pre-sigmoid control unexpectedly solved 11 of 16 functions.** A separately optimized selection table solved none. Separate the roles of the **same** [learned offsets](ROUTER-RESULT.md) on the same 24 recurrent calls before paying for another fit.

At each of these calls, z contains the raw router logits, d the saved intervention and b the model's own selection offsets. Choose eight experts by descending sigmoid(z + A d) + b, using stable ties. Give those experts weights proportional to sigmoid(z + B d) with total eight. Everyone else receives zero. All upstream inputs are produced by the actual intervened graph. After an early change, later calls can see different inputs even with A set to zero. No run replays another run's IDs.

## Comparison

Use the [original independent grader and data separation](SMALLFIT.md). Run the original FP32 edit (A and B one), selection only (A one, B zero) and mixing only (A zero, B one). Require bit-identical selected-ID, factual-logit and generated-token digests on the first run relative to the original control. Measure local selection changes against A zero at the same input. Measure total variation of the normalized weights against B zero with the same ordered list. Pool positions across the probes and the prompts and answers.

A single path is sufficient for the observed behavior if it preserves **each** of the eleven successes and all fifteen factual answers. If each loses at least three original successes, both effects matter in this implementation. Do not attribute causation from a numerical difference alone. Preserving IDs does not protect a cache when the weights change.

## A cheaper candidate

Encode each row in signed int8 using the smallest covering power-of-two step with a signed int16 exponent. Charge the two gain indices, site convention, row data and checksum, 3,160 bytes total. FP32 expansion takes 12,288 bytes. Replicate the unit gains first. Compare with one calibrated choice on the four original validation functions, selected by lowest mean capped token cross entropy, first in published order on ties. The eight gain pairs are fixed in factors.py. Include all costs of selection. If both choices are identical the two executions must match.

Advance only the single validation choice to an independent training-order replication if it reaches at least 12/16 with 15/15 kept. Require two new training orders to clear the same bar with at most two spread across all three for a robust second family. No tuning against development. Do not apply the selection-only protection theorem to this source. Do not change the original M2 or M5 verdict. Any real selector still requires complementary costs, fresh skills, matched rivals and held-out performance.

Run `python3 -Bu blend.py NEW` with BLEND.sha256 and the pinned CPU environment, one model, six threads, 32 minutes, 52 GiB RSS, 2 MiB of new disk. Check restoration after selection and each arm. Grade the completed predictions on Mars only. Reproduce via `python3 -B blend_report.py RUN`. No reserves.
