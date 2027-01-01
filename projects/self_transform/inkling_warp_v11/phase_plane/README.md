# A different rotation escapes the adjacent-pair limit

The plane matters. Across all nine real public Inkling LoRAs, a compact turn of a whole 3,072-weight row represented the desired change more closely than **the best single Q14 turn of every adjacent pair**, even crediting that older method with free quarter turns. It also beat the four-bit rank-eight approximation on every release. This is a reversal of the previous [finite comparison](../phase_exact/README.md). It does **not** establish an advantage over ordinary addition or in model behavior.

[All measurements](TABLES.doc.jsonl) · [Decision](verdict.json) · [Frozen plan](PLAN.doc.jsonl) · [Construction](MATH.doc.jsonl) · [Reproduce](REPLAY.doc.jsonl)

## What the extra freedom bought

One axis comes from 16 positive maxima of the original grid in each row. The other comes from the [learned phase-coded approximation](../complex_budget/README.md) with its component along that axis removed. The real operation rotates in this plane. It can move mass between adjacent pairs. Three integer shears preserve enough information for exact reversal, with the middle step rounding selected coordinates jointly to keep their sum unchanged. The turn uses no additive translation. Choosing the first position in each group instead of a positive maximum gave more error than leaving the grid unchanged on every release.

The norm of changes in row lengths fell by factors of **11.8 to 93.3** against adding the same direction. This secondary criterion passed on all nine releases. Even normalizing the added result before rounding it back to the lattice had more row-length drift on every release. That last comparison is descriptive. Preserving lengths has no demonstrated decision benefit here.

## Where addition still wins

The compact turn had **higher target error on all nine** than simply adding the same field. Its relative penalty was 0.72–12.55%. It stayed within the prescribed 10% margin on six releases. The three misses were the rank-16 sources numbered 1, 2 and 9. The joint test therefore failed. Using the complete public direction instead of a compressed direction still left 8.42–8.91% relative error. An exact rotation can be a poor fit to a displacement.

The 21,760-byte packet requires a shared 39,232-byte axis description per projection in addition to ordinary scale, table, code and workspace costs. Spending that allowance on a 25,792-byte translation at nine specialists per site reduced error further, again on nine of nine. Median checked installation on one Mac CPU thread was 68.93 ms for the dense turn versus 46.93 ms for the ordinary packet and 47.23 ms for the larger one. Verified undo took 68.82, 46.97 and 47.11 ms respectively. The added reference sources are 2,735 bytes of C and 5,915 bytes of Python, excluding the existing field decoder, compiler and libraries. Neither timings nor sizes describe the whole model.

## What reversed

All **585/585** installations across 117 adapter and site combinations matched the separate array scorer and undid to the initial row-quantized codes and scales. There were no rejected moves. Stacking the AntiLoop and URL programs in opposite orders produced different bytes on every site. Undoing the top program, undoing the lower one and replaying the survivor recovered the standalone survivor each time. All **26/26** paths ended at the initial digest. Reversibility and commutativity are separate properties.

The target is the complete published LoRA merged on the same grid. All matrices are known. The nine releases include three from one publisher. There is no new independent generalization test, accuracy comparison, original FP16 recovery or evidence of automatic editing in these measurements.
