# A two-byte implementation of the fitted complex maps

The [predeclared numerical test](PLAN.doc.jsonl) passed for all three stored programs and all seven combinations. In the new Mac run, **every one of 100 requested changes** agreed with direct installation, including ten oldest removals. The last decode restored the original BF16 bytes at all three sites. The scalar implementation was slow. Even the fastest of the 100 embedded changes in this correctness run took 43.24 ms. The median was 105.97 ms. The elapsed intervals include tree checks, with independent flat hashes taken outside them. The separate six-thread test uses its own clock.

The three 4,092-byte packets were fitted earlier on the **same** Hemlock task. They test different maps and pairings. No new generation, additional training or sealed cases enter this result.

## Six-thread CPU replay

Both orders passed the [strict timing test](../inactive_heads/CPU.doc.jsonl) on Jupiter. The two embedded runs each completed 100 verified changes. Their maxima were 11.12 and 8.90 ms. The runs with the 197,624-byte index had maxima of 12.80 and 10.40 ms. All recovered the original BF16 projections. Across these runs initial registration took 91.33–121.95 ms, outside the switch times. This comparison reads only the projection matrices. The [service replay](../phase_service/PLAN.doc.jsonl) asks what happens inside a resident model.

## Accuracy of the weight changes

| Stack | Changed integer words, embedded | Relative error with embedded recovery | Relative error with side index |
|---|---:|---:|---:|
| A, sibling turn and waves | 14,116,538 | 0.464% | 0.436% |
| B, cross-group turn and waves | 14,114,779 | 0.457% | 0.428% |
| C, real shears | 14,107,019 | 0.603% | 0.555% |
| AB | 14,129,847 | 0.440% | 0.428% |
| AC | 14,133,326 | 0.406% | 0.394% |
| BC | 14,127,956 | 0.472% | 0.457% |
| ABC | 14,137,015 | 0.411% | 0.404% |

The denominator is the norm of the intended change on the [fine grid](../precision/precision_math.py). The numerator includes the initial integer approximation, the embedded fields if present and all subsequent rounding. Changed words compare with the idle grid of the same kind. Reversing the order of A and B changes 12,777,625 embedded words. The ordinary side index is more accurate on all seven. It costs an additional 196,756 bytes plus 868 bytes of offsets.

## Exact inverse

The three BF16 arrays enter the [integer code](../integer_bridge/PROOF.doc.jsonl) at fixed row steps h from 2⁻¹⁸ to 2⁻¹⁵. The seven operation sequences reached signed intermediate values from −25,543 to 25,319 on the reference calculation, which also checks swapped orders. In [phase.h](phase.h), a shear changes one coordinate by an integer determined only by its unchanged partner and fixed parameters. Thus the reverse step recovers the changed coordinate exactly, including in a tie. The same reasoning applies separately to the two periodic displacements. A and B pair different coordinates, so they act on closed sets of four. To remove A from ABC, execute C⁻¹, B⁻¹, A⁻¹, B and C. This recomputes the independently checked BC. It requires five operations on each addressed pair.

[Registration](maps.c) simulates a covering walk of all eight canonical states on a temporary tile and checks inverse recovery before touching any live word. The complete graph of changes factors through prefixes of these same states. Each forward prefix was checked and inverse steps revisit those same intermediates. The writer requires exclusive access, a fixed roster, verified inputs and no use after a failed commit. It checks a SHA-256 tree per matrix and a metadata digest at each boundary. [direct.py](direct.py) uses independent parameter expansion and arithmetical rounding. During the correctness run [writer.py](writer.py) also computes every flat SHA-256 and a separate version of the tree. Wrong packet order, a bad mode, a deliberate overflow, zero crossing and a corrupt digest are covered in [the tests](test_maps.py). A rejected commit is fatal. Hashes cannot restore lost words.

The single weight allocation is 42,467,328 bytes for 21,233,664 positions. The three packets cost 12,276 bytes in total, plus 3,456 for cached sine coefficients and a shared 4,096-byte cycle. Row exponents cost 6,912 bytes. The digest arrays and result cost 7,040 bytes and nine comparison records cost 1,152. The registration ledger uses 2,592 bytes. Explicit scratch includes 200,708 bytes per registration worker and 4,276 for serving structures per worker on the Mac. The offline diagnostic also holds the direct digests and packet validation data. These are payload sizes. They exclude native stack scalars, binary code, Python, reference files and allocator overhead. Neither writer has a complete backup or a pointer to the original checkpoint. The embedded version uses no external recovery index.

## Reproduce

Run `WITH_TENSORS=1 bash verify.sh` for the receipt audit and 2,112 row comparisons per backend. With the pinned checkpoint directory in `MODEL`, run `bash replay.sh` to stream the three BF16 matrices independently into the oracle and the in-place writer. [Receipts](numerical.json) include the per-layer errors, changed-word counts, order effects and complete trajectory commitments. The raw model arrays never enter the repository.
