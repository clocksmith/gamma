# Exact agreement with a smaller recovery index

**The additional weight error from embedding the inverse disappeared on this menu.** Every effective weight agreed bitwise with the version using a separate recovery index at every visited state. On one Apple CPU thread, the two readers also agreed bitwise on 96 projection products. The largest relative product error against FP64 was 2.64 × 10⁻⁷. Both stores passed all 100 changes, including ten oldest removals, and recovered all 21,233,664 original BF16 words. These are matrix results on real Inkling weights. There is no language inference in this experiment.

## What changed

All three frozen maps act on the first two heads of each triplet at layers 11, 17 and 23. The other head must still participate in inference. We kept its values in BF16. Bit 14 of each source word is zero on the admitted domain. The writer uses that bit to store the ordinal information for the *edited* heads. The reader removes it before the inactive coefficient enters a product. See the [domain and proof](PROOF.doc.jsonl) and [three functions in C](heads.c). Both representations have the same integer centers on every edited coordinate.

| Representation | External recovery bytes including offsets | Joint error over the seven nonempty stacks |
|---|---:|---:|
| Earlier integer grid, recovery in low bits | 0 | 0.406–0.603% |
| Earlier integer grid, separate index | 197,624 | 0.394–0.555% |
| Active integers, passive BF16, separate index | 131,396 | 0.393–0.551% |
| Active integers, passive BF16, embedded | 0 | 0.393–0.551% |

Each row uses a 42,467,328-byte weight allocation. The percentages are error norms divided by the norm of the intended move using the previous fine-grid definition. For the two mixed representations this is a controlled comparison of the storage location alone. Both require the original signed program order and packets, a reader for the representation, 6,912 bytes of scale exponents and working memory. The [ledger](numerical.json) counts packet, coefficient, digest, scratch and index data separately.

The 216 tiles each have 32,768 available bits. The worst one needed 7,649. The complete stream used 1,043,501 bits, of which 397,649 were ones. Those 397,649 BF16 words changed physically while the values exposed for inference were identical. The practical side stream occupies 130,528 bytes before 868 bytes of offsets. Within the exact assumptions of the [conditional count](PROOF.doc.jsonl), a single ideal-length fixed field for all ambiguous cells would require 878,039 bits, or 109,755 whole bytes before framing.

## Six-thread CPU replay

On Jupiter [both orders passed](CPU.doc.jsonl) the strict 100-change test with all 96 paired products identical. The worst masked call was 12.21 ms against 10.72 ms for the index. Neither method consistently finished first. Direct product ratios ranged from 0.988 to 1.045 across the four batch sizes and two orders. In the second order the masked reader was slower at every size. These measurements include more verification bytes for the index, so the [full-model comparison](../head_service/AMENDMENT.doc.jsonl) equalizes that work. Run `python3 -B tables_cpu.py | cmp - CPU.md` to regenerate the report from the two checked summaries.

## Scope

The saving against this conventional implementation is **0.31%** of the three matrices. It assumes fixed 16-bit addressing and matched row scales. An unrestricted packer can compact the unused bit planes themselves. The measured comparison does not exclude it. Using redundancy in BF16 exponents for lossless storage and decoding values inside a product both have prior art, including [Fan et al., ZipServ](https://doi.org/10.1145/3779212.3790250). The test here uses a known invariant of the program menu to carry the information needed for exact undo in other heads. A dense adapter that touches those carriers is outside this test.

On the first attempted check, the masked stream completed. Preflight rejected the separate index because a length test expected whole bytes even while its temporary counter still held exact bits. Fixtures reproduced the error for each of the seven nonzero remainders. [The corrected check](heads.c) accepts the exact length in preflight and its rounded byte count at exit, with required zero padding. Both streams were rerun from their original inputs. There is no change to the sealed [reference](expected.json), arithmetic or threshold.

## Reproduction

Run `WITH_TENSORS=1 bash verify.sh` for the audit and local tests, including the saturation, partial-byte and damaged-suffix cases. With the model installed as for [the previous writer](../integer_complex/README.md), `bash replay.sh` independently regenerates the reference and the C results. The original byte stream is consumed separately by each process. The 32-row FP64 reference workspace is outside the measured product kernel. [Timing protocol](CLOCK.doc.jsonl). The six-thread run is a separate test.
