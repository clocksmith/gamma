# ST14 | What does the paired weight contribute?

This development diagnostic compares conditional responses on real teacher activations. A score near 1 indicates little improvement over the zero update. A lower score may still lead to worse generation. The held-out validation cases select among optimization checkpoints, so they cannot certify accuracy.

## Training

Use all 24 keys, queries and values, one family at a time. No router deltas exist in the Hemlock adapter. Record six distinct output positions per example at every visit. Minimize the average over layers of squared response error divided by the squared energy of the actual teacher response. Sample a different one of six positions per example per pass in cyclic order. Use 18 passes, groups of four shuffled layers, shared parameter seed 1407 and Adam. Each layer receives a learned scalar in units set by the training response norm. Compare checkpoints at passes 6, 12 and 18 by validation response error per family. Keep all observations. Fixed schedule and identical samples across methods. A failed comparison cannot qualify a release.

## Alternatives

* Wave uses actual partners in adjacent columns. Compare a fixed independent permutation of partner rows and columns, a permutation of individual partner entries, a Gaussian surrogate with site-matched mean and standard deviation, and a clipped linear shear. Each permutation relinks the first shear and uses its inverse for the second. These last three synthetic partner controls are local mechanisms only. No claim that they are live reversible packets.
* Compare shared raw rows and columns with sharing columns only (constant row vector), and compare row indices sorted by norm of 32 frozen input columns with a raw-index model freezing those same columns. Immutable anchors avoid deriving an inverse from rows changed by the edit. Norm order tests one alignment rule, not semantic equivalence.
* Refit rank-one int8 translation, rank-four two-bit LoRA, and VeRA with independent seeded random bases per site. Each uses the same coefficient budget and scalar opportunities. Quantize through training. Real, wave and shift use the Q38 scalar and the pinned operator for the live comparison. Log the difference between smooth and deployed metrics where applicable. VeRA uses unmerged matrices in live serving and pays for them.

The fixed packet includes an 8-byte version prefix, 14,464 bytes of coefficients, 96 packed 15-byte records and a 32-byte digest. Each record contains an 8-byte signed scale, 1-byte period selector, 4-byte sigma and 2-byte stride. The architecture fixes the mapping. A version-specific deterministic generator fixes VeRA bases. Explicitly report unused router capacity. Charge all 15,944 bytes, and report native extra memory separately.

The 96-site switching exercise uses independent nonzero generated edits, no task labels or scores. Require whole-buffer agreement after refusal of nonfinite data and overflow on site 95. Compare direct BC with ten ABC to BC peels in 100 measured changes, after four setup transitions. Measure transition time and transition plus full readback SHA-256 separately. Preflight before writes under exclusive access. A process crash or concurrent third-party writer is outside this guarantee.

A reserve was created separately. Only its author has handled its contents. Commitments for the 64 prompts, answer grid and author source follow.

    33e1a1811d53d4f66004aada0eae90867e02d0150a7b4f99d832bce08938a018  prompts.json
    4a561ad7f644ebe6d0d08d624e5572efba73ba9b2b107bdc0b2d0a970087be2f  keys.json
    eb1e99fbf9560cc819ff70cc2eebc3602260bf7bcd9276b8ef25c3a6edbebd91  author.py
