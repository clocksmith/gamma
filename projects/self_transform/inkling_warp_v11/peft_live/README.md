# Nine public adapters on one Inkling 2 Mini

All nine complete attention-only adapters passed the CPU round trip. Directly merging each published change and merging a signed-byte version gave **18 exact inverse transitions**. All returned to the same row-quantized weights and scales across 176 live projections. The last full-vocabulary output hash matched the initial Q16 hash. This says nothing about recovering the earlier BF16 representation.

**None of the nine unmerged adapters changed the base model's first choice on any of these sixteen questions.** Direct merge and compressed merge each matched the teacher on 144/144 next tokens and 144/144 forced binary decisions. All variants and the base got 15/16 correct on the binary questions. The largest absolute capped logit differences from the unmerged model reached 5.09 for direct merge, 1.85 for unmerged byte factors and 3.59 for merged byte factors. Agreement of the winners is compatible with changes elsewhere in the distribution. The observations are repeated on the same questions and provide no evidence that the adapters' intended skills were preserved or improved.

[Tables and raw case records](TABLES.doc.jsonl) · [Design](PLAN.doc.jsonl) · [Independent spectra](SPECTRA.doc.jsonl) · [Reproduction instructions](REPLAY.doc.jsonl)

## What ran

The model executed all 48 steps. An adapter covering a looped projection was applied on all three uses. The nine files contained 487,990,336 bytes and 940 pairs of matrices counting recurrent sites only once per adapter. We streamed pinned data files into memory without running any code from them. A second implementation computed the 940 squared update norms from small singular value decompositions on another machine. All passed the fixed comparison to the full products. The worst [normalized difference](crosscheck.json) was below 2.5 × 10⁻¹⁵.

The [eleven pinned revisions](../peft_check/README.md) include two with expert updates. Funding and Prime were excluded in full before downloading their factors. Partial attention overlays would represent different models. The common text checkpoint, public scores and neutral question frame are defined in [the protocol](PLAN.doc.jsonl). Some publishers name different upstream checkpoints. This experiment verifies the numeric updates on the common checkpoint only.

## Costs

The smallest byte program was 1,722,472 bytes and the largest was 35,031,888 bytes. Together they would occupy 130,832,440 bytes. The study loaded one at a time. The authoritative union required 1,292,009,472 bytes of codes and 1,047,808 bytes of scales. Temporary float views, decoded factors and bounded matrix tiles still cost memory. The published reference and comparison buffers were used to measure differences. Neither a clean matrix copy nor a saved full change was used to roll back.

Across the nine byte merges, median verified install and undo were 1.358 and 1.328 seconds on six CPU threads. Checking includes all 176 projections. Each adapter was timed once in a fixed sequence. Earlier short timings for individual small updates do not describe these full adapters. The [case measurements](receipts/verdict.json) and [end state](receipts/end.json) keep reversibility, retention, preparation and compute separate.
