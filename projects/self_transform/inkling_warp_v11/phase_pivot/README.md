# Rebalancing real LoRAs before rounding

We rotated **pairs of rank components** in published Inkling 2 Mini adapters. In exact arithmetic this preserves the full update. The goal was to change which quantized coefficients the trainer could find. The resulting program still installs by addition on a Q16 grid. Across all nine releases, the fitted phase produced less error than every alternative on **three**. Random angles won on four and continuing the original fitting process won on two. None of the seven publisher groups met the prespecified 1% improvement against the best alternative for each release.

[Complete table](TABLES.doc.jsonl) · [Plan](PLAN.doc.jsonl) · [Derivation](MATH.doc.jsonl) · [Verification](REPLAY.doc.jsonl) · [Source limitations](../peft_check/USE.doc.jsonl)

## What survived training

We tested a fourth-moment angle against ordinary updates, extrapolation, random rotations, triangular changes and general changes of basis. The six solvers each fitted 14,616 finite vectors beyond the common starting point. Only 28 of the 1,170 paired visits in the phase solver accepted a nonidentity rotation. The first and second such choices won 21 and seven times respectively. The search compared the actual available coefficient codes after each proposal. Success of an unrounded rotation would not suffice.

The publisher-weighted geometric mean relative matrix errors were **30.15083%** with fitted phases, **30.14469%** with random angles and **30.17057%** with continued optimization. The fitted phases easily beat the four-bit rank-eight approximation at 38.15793%, but ordinary refitting did too. At this rank and budget, the measured benefit of choosing the two directions using their fourth moment was small and inconsistent. No inference about equivalence follows from the near tie.

## What was checked

The runner pinned the nine numerical releases, used the full output projections at layers 8, 14 and 20 and decoded each of the ten 21,760-byte programs per matrix. A separate calculation checked all 7,077,888 changes at every deployment. Every installation repeated exactly and both reversals restored every quantized starting byte, including row scales. The 270 programs are numerical fits on known matrices. This check does not recover prior precision or compare generated answers. One public release is a partial training fixture. None of the programs triggered tools, sent requests or operated agents.
