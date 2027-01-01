# Exact row lengths, a near-optimal turn and a byte-exact inverse

**All 18 installed edits passed.** For nine released Inkling 2 Mini LoRAs at layers 17 and 23 we changed 121,719,282 individual codes in the aggregate. All 41,472 row lengths were unchanged by exact integer comparison. The inverse recovered every byte of both Q16 starting arrays and scales. No row was rejected. The error of each fitted change was at most **0.216% above the lowest error possible under the row-length constraint**. That allowance includes conversion of the actual factor products to 20 fractional bits.

The result concerns fitting the directions of existing, trained updates. It does not measure a task advantage or show that preserving lengths is beneficial. We used matrices already studied, without opening any confirmation prompts.

## A different plane and a finite inverse

Each original row and the intended LoRA displacement define a complex plane. The direction of their sum fixes the best continuous phase. Rounding it independently changed every row length. A length repair alone restored the lengths, yet the tested inverse still missed **307,713 codes on 35,161 rows**. Enforcing the length condition by itself does not supply an inverse.

The new quantizer protects the small entries and uses gaps in the original BF16-derived grid for adjustments elsewhere. It recovers a scale from the edited squared length, which survives in the row itself. A separate decoder uses bisection and independently reconstructed bins. Every accepted change is checked before writing. Neither the old row length nor the fitted angle is saved. The installed integer row need not lie exactly in the ideal continuous plane. The [derivation](MATH.doc.jsonl) and [certificate](CERTIFICATE.doc.jsonl) separate the fit, the energy equality, the inverse and the lower bound.

## What wins under other conditions

* At fixed length the turn's error ranges from **1.98% to 5.36%** of the original adapter update. Giving every row its best arbitrary signed permutation for free still leaves 24.51% to 69.79%. The lower bound for length-preserving integer turns of separate adjacent pairs exceeds 70% at every site.
* Ordinary addition fits the unrestricted target better at **all 18 sites**, and is reversible given the same change. It alters every row length. Direct rounding and repair also give slightly lower error on every site, without passing the tested inverse. They may admit other inverses. This comparison establishes neither a unique quantizer nor a lower bound on undo costs.
* A sequence through A, AB, ABC, BC, C and back to base passed on both projections. Each destination matched an installation from the starting codes. The program recovers the original in a tile before changing the sum of the fields. It does not blindly apply another map to an already transformed row.

Median installation was 0.659 seconds and median undo 0.271 seconds **per matrix** on one CPU thread. This version retains the original factors and uses double precision when computing their products. It keeps no full starting matrix for undo. It is neither a 512-byte representation nor a test of full-model decoding. Undo restores the integer grid. It leaves the initial BF16 conversion outside its scope.

[Prior test](PLAN.doc.jsonl) · [All results, costs and controls](TABLES.doc.jsonl) · [Independent count](grade_sphere.py) · [Reproduction](REPLAY.doc.jsonl)
