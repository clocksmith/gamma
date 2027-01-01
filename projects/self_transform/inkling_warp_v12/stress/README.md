# What breaks at 1/64?

**A real collision exists without the magnitude guard.** Take the BF16 inputs +0 and 2⁻³⁰. Add 1/64 to each before rounding to FP32. Both answers have bits 0x3c800000. The negative version gives 0xbc800000. The actual decoder accepts a shift of +0 to 1/64 while refusing the same shift on 2⁻³⁰. These are separate scalar examples. In a matrix containing both, preflight refuses the entire transaction.

The [preregistered test](https://github.com/clocksmith/gamma/blob/12601af08187f59ffc96c40e4d69a76c9759b46a/projects/self_transform/inkling_warp_v12/stress/PLAN.md) kept the [C implementation](../residues/residue.c) unchanged. See the [tables](TABLES.doc.jsonl), [all counters and hashes](trials.json) and [independent integer calculation](stress.py). There are 26,622 nonzero BF16 words below 2⁻²³ in magnitude and 28,414 below 2⁻¹⁶. The respective totals including the two zeros are 26,624 and 28,416.

## What fits

In an interval with magnitude from 2^(E−1) up to 2^E the FP32 spacing for normal numbers is 2^(E−24). To resolve every consecutive tick of size 2^(−S−F) throughout that interval requires E+S+F ≤ 24. For S=23 and F=7 this gives E ≤ −6. A zero remainder can use the wider center domain because its step is 2⁻²³. Some individual even ticks would fit beyond the guard. The code rejects those too, to keep a uniform sufficient rule.

A 15-bit tag would be necessary to identify all tiny input words if they shared a single center. They do not. The two assignments each use **223 different centers** among those words, and a seven-bit remainder. This has a numerical cost. [Swapping each unmatched BF16 spelling with a spare code](../residues/PROOF.doc.jsonl) can move the center seen by the shear even before a shift. The ordinary 2⁻²³ grid stays intact. We measure propagation separately under [precision](../precision/PLAN.doc.jsonl).

## What survived

For each of the 32,768 original BF16 words strictly inside (−2,2) we used either position in a pair, either sign of each maximum (0.5546875, 0.59375, 0.5390625), and both code assignments. This gives 786,432 cases. These are enumerated conditions, not independent task observations. The varying word can itself exceed a real projection maximum.

* All 786,432 moderate paths stored FP32 after A, AB, ABC, BC by undoing C, B, A and reapplying B, C, then C alone and the empty menu. BC matched direct BC. Every return matched the original **32-bit** words. In 786,430 cases exchanging A and B changed the result. These A, B and C are [stress coefficients](stress.py) repeated on a pair. They are distinct from full trained packets bearing the same labels in other studies.
* The ±2,048 center shifts crossed signs with nonzero remainder 337,944 and 337,920 times. For each fixed instruction, partner and position the accepted pairs had distinct outputs. There were no wrong stores, negative half-tie mismatches, inverse failures or aliases with either signed zero. An independent check probed all 128 remainders near zero, the two fine bounds and both center limits.
* Among 638,976 tiny cases, **638,952 refused** the selected maximum action. The only exception was +0 in each of 24 configurations. The maximum shift alone sufficed to obtain these tiny-input refusals. These extreme instructions are legal byte encodings and are not an estimate of the frequency in trained packets.
* D and E add 70,000 and 68,000 centers. J subtracts 70,000. DEJ can end in range even though DE is outside. Conversely a legal JED can lose the ability to remove J while preserving ED. Each attack caught 675,888 such cases. Reversing the original JED still worked. The [three-site writer](../residues/site_runtime.py) refused 32 whole transactions where only the last site failed, without changing any weight, hash or menu. Out-of-order removal is conditional on traversing valid states.

## What was maximized

For each center, partner and orientation, maximize the absolute final center of the tiny member under a single forward GS12 mode 3 step. Visit every signed-byte turn. For the first member, its own first wave is monotone in gain given its table index, so compare both endpoint gains. The second wave cannot change the first result. For the second member, enumerate all 256 first-wave gains as these determine the second index, then compare both endpoints of the second gain. The row sign and magnitude permit a shift of either sign of 127×32×128, independent of the turn and waves. Move outward and leave the partner translation zero. This is an extremum of the requested center before range checking. It is neither a search over arbitrary-length stacks nor a claim of optimal task performance.

## Reproduction

Run `WITH_TENSORS=1 bash verify.sh` here with a C11 compiler, Python and the numerical environment in [generation](../generation/REPLAY.doc.jsonl). It checks the receipts and repeats the full native exercise with undefined-behavior traps. No private model is needed. The pair bridge treats each pair as an independent request. The writer tests use full width and 32 rows at each site. Copies for expected results and equality testing are never passed to the inverse.

The first build attempted a dynamic sanitizer that could not load on this Mac. The rerun uses trap instrumentation. A test harness error initially split the name “limit” into five packet names and aborted before the writer check. Both issues were corrected before collecting the complete receipt. Neither changed the decoder or experiment.
