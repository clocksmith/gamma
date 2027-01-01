# What changed in Inkling’s predictions?

On these known requests, the seven-bit carry reduced the discrepancy between the installed edit and its intended scores. All **281 generated token IDs** already agreed, with or without the fix. The two edits have different targets. The error ratios below measure fidelity to each program. They cannot establish which program is more useful.

| Edit | RMS error of projection products, skip → recover | RMS error of all next-token scores, skip → recover | Correct whole functions, both cases |
|---|---:|---:|---:|
| Sibling turn, two waves and shift | 0.0001002 → 0.00000009052 | 0.112362 → 0.000004753 | 8/8 |
| Two-bit rank-one adapter | 0.00004564 → 0.000007196 | 0.341783 → 0.244478 | 8/8 |

Read the [frozen comparison](https://github.com/clocksmith/gamma/blob/12601af08187f59ffc96c40e4d69a76c9759b46a/projects/self_transform/inkling_warp_v12/precision/PLAN.md), [tables](TABLES.doc.jsonl), [independent scorer](judge_precision.py) and [all checks](precision-verdict.json). Both programs cost 4,092 bytes. The source weights are the original BF16 words expanded exactly to FP32. The stored remainders come from the [reverse assignment](../residues/PROOF.doc.jsonl). A rejection outside the admitted domain is a refusal, never a success.

## Counts and controls

The sibling program addresses two of three query heads in each group. The original scheme skipped 2,298, 2,247 and 2,381 pairs in layers 11, 17 and 23 respectively. That disabled 13,852 addresses. All were reached with the carry. Only 13,851 changed since one received an identity change. The unpaired adapter previously skipped 10,444 individual words. The carry recovered all of them. On each arm **zero originally eligible words** changed compared with the earlier implementation. The original model answered 15/16 unrelated yes/no probes correctly. Both recovered programs preserved every one of these 15 decisions.

The seven matrix products use exactly the same observed gated inputs from the original model. The logits use the entire recurrent model, allowing changes upstream to affect the inputs to later calls. Replacing skipped pairs gave 1,107 times smaller product RMS for the complex edit and 6.34 times smaller product RMS for the adapter. For the latter, the error from quantizing the outer product on the originally eligible addresses still contributes about 0.00000719. Recovering the smaller words alone cannot remove it.

Coarsening the final displacement to 2⁻¹⁶ on A lowered projection error versus skipping but raised prompt logit error to 0.148661. At 2⁻⁹ it increased projection error roughly 64-fold and reversed the [punctuation preference](../punctuation/README.md). For Q the very coarse control eliminated the whole edit and changed all eight first decisions. These controls preserve the original values before adding a coarsened change. They are numerical interventions. The [split comparison](../split_bits/PLAN.doc.jsonl) separately tests changing the grid inside every lift. The [expert-set intervention](../expert_paths/PLAN.doc.jsonl) was specified after observing A to examine the propagation mechanism.

## Verification and cost

One CPU process compared both edits and eight installations. Inverse instructions recovered every projection, the unchanged 822-tensor digest and all original request, cue and retention logits. The diagnostic observer used separate reference matrices, including 254,803,968 bytes of virtual projections at once, and released those matrices before physical installation. No such matrix supplied an inverse. The 889.8-second test includes diagnostic work. It is not a switch benchmark.

Run `bash verify.sh` here to recompute every table from the saved measurements. The score vectors themselves stay on the evaluation host. The archive includes their hashes, extrema, sums of squares, comparisons and per-function digests. In the same pinned [generation](../generation/README.md) and [inference](../inference/PLAN.doc.jsonl) staging tree, run the [stage script](stage.sh) then `bash precision/start.sh --model` with the provisioned checkpoint and an empty results directory to repeat model execution. No reserved test records were used.
