# Editing the smallest weights without a backup

A tiny value can disable both halves of a complex edit. At layers 11, 17 and 23, the old fixed grid excluded 10,444 of 21,233,664 original Inkling weights. On the sibling-head edit it consequently skipped 13,852 requested addresses. The new decoder covered all requested addresses and recovered every original FP32 bit in the three projections. This is a numerical result on existing fitted edits. There is no new answer score or timing claim.

The [protocol](PLAN.doc.jsonl) and C code were frozen at [68cc4e36d](https://github.com/clocksmith/gamma/tree/68cc4e36d9f74102285b57666d72992331e91754/projects/self_transform/inkling_warp_v12/residues). See the [measurements](TABLES.doc.jsonl) and the [proof and limitations](PROOF.doc.jsonl). Each error measures the fraction of **intended movement** missed in Euclidean norm across all three matrices. For the complex instruction the target uses its own discrete arithmetic on all pairs. For the LoRA it is the unrounded two-bit-factor outer product.

| Frozen program | Original error | New error | Improvement over finer grid alone |
|---|---:|---:|---:|
| A, turn, two waves and shift | 2.266884% | 0.002516% | 70.2 times |
| Q, two-bit LoRA | 2.233704% | 0.017780% | 10.6 times |

The improvement over the original was 900.9 and 125.6 times respectively. Both clear the predeclared 10 times and 2 times criteria. No fitted coefficient changed. No comparison between A and Q follows from these different targets. This run contains no generated text or evaluation of generalization.

## Implementation and audit

The [C implementation](residue.c) preserves a small fractional part through each integer operation. For very small weights it swaps otherwise unrepresentable BF16 inputs with available FP32 coordinates. Reverse order gives more accurate aggregate updates in all six cases here, though it raises the maximum entry error for A slightly. Increasing order minimizes worst-case encoding error under our fixed constraints. Both assignments accept all 32,768 BF16 words in (−2,2), including both signs of zero. The old decoder accepted 4,607 words in that domain. Simply making the grid finer without the swaps admitted 6,399. These counts of possible source words are independent of their frequency.

The [stream](observed.jsonl) records every attempt. Both new variants satisfied all comparisons with an independent [tiled integer and FP64 reference](expect.py). We installed and reversed the six programs separately under four conventions. The two complete conventions also checked AB, BA, ABC and BC independently and traversed ten live changes each. AB and BA differ. Removing A from ABC reproduces direct BC and both trails finish at the [same starting hash](../inference/full.json). No weight buffer is used for undo. The [auditor](audit_codes.py) also reconciles every original installation with the older generation hashes or additive per-site hashes. The earlier U record counted only skipped nonzero changes. This table counts all requested words in skipped pairs, including zero shifts.

## Costs and scope

The programs themselves occupy 4,092 bytes each, except U at 2,388. The active three-site FP32 storage is 84,934,656 bytes. Compared with keeping only BF16 this costs 42,467,328 additional bytes. Integer operations on FP32 storage here do not imply that an FP16-only runtime can use them unchanged. The representation is shared and fixed before the first install. Using different decoders in one menu would require versioning that choice.

The scalar core uses up to four centers and remainders per group, a shared 2,048-byte sine table and no exception list. The expanded instruction arrays are 22,344 bytes per paired step across all sites and 111,720 for a five-step removal. Expanded Q and U lookup arrays cost 80,640 and 793,344 bytes. Python objects, temporary decoder arrays, initial read buffers and verifier memory are additional. The independent 48-row reference uses temporary NumPy arrays and lookup tables. No peak RSS was measured. The scalar code makes two full passes and hashes the live matrices before and after each transition. No speed from a different representation transfers here.

## Reproduction

Run `bash verify.sh` for the archived audit. With the [study dependencies](../generation/README.md) on a little-endian host and a C11 compiler, run `WITH_TENSORS=1 bash verify.sh` to test every BF16 source word, synthetic matrix reversals and rejected requests in C. No model download is required. With the matching Inkling checkpoint, set `MODEL` to its directory and stream the three projections from an approved CPU host.

```sh
set -o pipefail
python3 -B ../response/handoff.py --send "$MODEL" | bash run.sh --weights >replay.jsonl
cmp observed.jsonl replay.jsonl
```

The pinned reader verifies the original projected bytes. For exact file comparison use the same NumPy reductions, scalar host and Python JSON representation. Compare hashes and counters exactly even on systems where floating reductions differ slightly. Do not replace archived data with the replay.
