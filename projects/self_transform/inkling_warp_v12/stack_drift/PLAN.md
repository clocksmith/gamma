# Does a stack return if we just subtract each change?

The [one-change audit](../float_merge/README.md) found 22 exceptions after subtraction and projection to BF16 on promoted words. It did not say whether a much longer edit history helps or hurts. This is an **arithmetic control**, independent of the rank screen. No refitting, model scoring or access to any reserved inputs.

## Fixed before running

Stream the same three original BF16 projections and use the four unchanged packets, reduction order and source checks from [the float test](../float_merge/PLAN.md). Reuse all [100 switches](../narrow_merge/schedule.json), in order. Include ten returns and six removals of the oldest of three programs. Keep accumulated errors on each return. Never restore from the reference. No discarded transitions. Count the differences from an independent clean direct installation of each mask, at every move. If a control agrees on every one of those states it needs no correction for this history. A single disagreement disqualifies it from an exact-state claim. Check its final original words separately.

Use three live representations. The two-byte versions are native BF16 and a buffer alternating between BF16 when idle and FP16 when active. The four-byte version expands BF16 to FP32, a footprint equal to a BF16 live matrix plus a full BF16 backup. Do not count that as a memory win. Compute factor products and sums in FP32. For any displacement preserve the floating input when that displacement is exactly zero.

For each width compare three update rules.

* **Difference.** Subtract the combined displacement of programs to remove. Add the combined displacement of new programs. Keep the shared programs in place. Round to the destination format once after both FP32 operations.
* **Replace.** Subtract the entire current displacement. Add the new total. Keep that intermediate in FP32. Again round only at the end.
* **Snap.** Subtract the entire current displacement, then project the inferred original to the nearest BF16 word. Install the new total from that inference, regardless of whether inference was correct. This explicitly uses the prior about the starting alphabet. Supply no position or correction bits.

Whenever two-byte storage goes idle the destination format is BF16. In four-byte storage the idle format stays FP32. Report the stronger alternative of rounding the FP32 estimate once to BF16 on each return for the difference and replacement rules, both as a check at readout and as a separate trajectory with the rounding applied. Include a further FP32 trajectory using the [local repair](../float_merge/PROOF.md). It must match its own independently recorded direct output for each mask, along with every original word on return. The [two-byte in-band inverse](../narrow_merge/README.md) already has its own measurements under this schedule.

The evaluator may retain reference **tiles** outside the updating routine to score drift. Reference values never enter an update after initialization. This is a numerical comparison, not a benchmark of live service or an estimate of language quality. Validate the direct targets by full hashes and independently reproduce selected complete histories in NumPy. Report per-mode state matches, exact final and intermediate idle words, worst absolute errors, and how often removing the first program preserves the other two's clean state. Attribute results to these implementations and displacements only. A failure here cannot rule out an unmerged adapter, a separate compact recovery stream or movement that is exact on a different grid.
