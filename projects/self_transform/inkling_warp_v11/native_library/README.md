# Three published adapters recoverable from a single array bank

**All seven combinations restored exactly.** We used the 120 binary16 projection arrays touched by the three Inkling 2 Mini adapters in [the source table](TABLES.doc.jsonl). Each installed state retained all 68,616,192 original factor bytes in recoverable form. Starting with ABC and removing A produced exactly the same 120 arrays as installing BC directly. Both paths returned the initial 622,854,144 words and the three numerical programs bit for bit. No clean projection or separate adapter file was retained by the program between active states. Returning to base exports the programs.

## What the nonlinear step changed

The encoding uses a three-valued phase. One coordinate determines whether to conjugate it. The decoder reads the phase of the resulting pair. Encoding may take one ordinal step on one axis while keeping the BF16 cast of the ordinary binary16 merge unchanged. We checked that cast on every weight. The active binary16 numbers themselves differ from the ordinary merge. The operations, inverse and storage layout are in [FORMAT.md](FORMAT.doc.jsonl).

The [counting argument](CAPACITY.doc.jsonl) limits a uniform decoder that only adds per-coordinate residues to one bit per pair. Even if every pair were usable, that would give 38,928,384 bytes. The three programs used 52,441,117 bytes after the original compression search, before 138 bytes of external framing. The conditional code fits with the inverse data and headers included. Its three labels attain the local limit. An equivalent lookup table gets exactly the same symbols.

We relaxed the movement condition and allowed each scalar to move independently. That code also fits. The phase code moved **15.64% to 15.67% fewer individual words** across the seven active states, while the scalar code had **less squared physical disturbance on all seven**. The scalar method sometimes moved both coordinates. In ABC it did so 53,023,709 times. Comparing only movement counts would give a misleading conclusion about fidelity.

## Costs and limits

The 1,245,708,288 resident bytes here refer to the selected projections. Peak process RSS was 2,218,295,296 bytes. Transient work includes decoding the compressed factors, computing the products and auditing the states. Removing A from ABC took 179.84 seconds with the phase method on one CPU thread. Preflight and writing took 95.89 and 78.21 seconds. The phase preflight also ran the separate inverse-index comparison. The scalar transition took 171.98 seconds. Neither is a real-time switch. A separate stream can reproduce the ordinary words without any perturbation, at the cost of storing the factor data and inverse index outside the arrays. No compressed byte count here is a lower bound on the information in known releases.

This is an in-memory numerical implementation. Other layers were absent. It neither measures answer quality nor shows that every combination is useful. The source checkpoint and publications still exist separately. There is no claim of recovering original values lost on initial conversion or of restart after interruption.

[Design before collection](PLAN.doc.jsonl) · [Raw records](measured) · [Independent grader](grade_three.py) · [Reproduction](REPLAY.doc.jsonl) · [Joint parity bounds](../phase_capacity/PROOF.doc.jsonl)
