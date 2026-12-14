# Does an ordinary float merge already recover the checkpoint?

This is an arithmetic control for the four-skill serving question. It introduces no new training or task evaluation. Do not use this experiment to waive the gates on [complex fits](../slot_calls/PLAN.md). The earlier [half-precision study](../../inkling_warp_v11/native/README.md) found that just 19 to 25 bytes of extra information per site could restore a conventional merge. Here the active buffer is FP32 and the source alphabet is smaller than that buffer permits.

## Before measuring the active weights

Use the same three projected matrices on the CPU, which initially contain exact expansions of the BF16 checkpoint. Never publish those matrices. Compare the following four frozen FP32 rank-four packets with all their nonempty subsets. The letter names designate numerical inputs. They do not claim four distinct working skills.

| ID | Packet | SHA-256 |
|---|---|---|
| H | generation/functions-run/rank4.bin | dc0a9eed82d8fb5c19af5310e4397aaef6465a3a78b2eec08460bbf66d16a8d1 |
| C | workflows/policies-run/A/rank4.bin | d885b2cf453da427e6516d165344490ca755cb53ab9037c60aa026e7841c3b3b |
| V | workflows/policies-run/B/rank4.bin | 4eed473a111e93b0aaa1236e25818c12a17ca9a679a57cfd5764221f0a7db763 |
| D | decisions/decisions-run/rank4.bin | af0455b84aac72cb68788e8362c4f9f4966d4e4d0219f21965bbc42d83d12100 |

These include failed policy fits. Use the prior program digests, no new parameter selection, no material from the ongoing six-rank trial and no reserved prompts. One analysis process, one numerical thread, tiles only. The arithmetic checker can compare source and target tiles but gives none to the inverse.

At each address form each adapter displacement by accumulating rounded FP32 products in component order starting with zero, rounding the running sum after each add. Add the selected adapters in HCVD order with the same arithmetic. Call this FP32 value d. Do not silently substitute a BLAS reduction or an unrounded outer product. A conventional destination y adds d to x and rounds once to FP32. At zero displacement preserve the source bits. The reference is the resulting float matrix. This is a conventional merge under a stated reduction order. Even exact agreement would not imply equality with an unmerged inference branch.

## Comparisons

1. Ordinary subtraction of d from y. Count remaining word discrepancies.
2. Subtract and round to the nearest BF16 source with ties to even. If sufficient on a state, zero recovery storage is already available for that state.
3. Allow the ordinary merge to keep an index within the sorted list of all BF16 sources of magnitude at most one mapping to y. Count the list using adjacent rounding boundaries or ordered binary search including both signs of zero. Regenerate the list on inverse, requiring no addresses. Pack exactly the ceiling of the logarithm to base two of the list size in bits per word. Charge one eight-byte length per matrix on a state requiring this stream. Report the unframed bit count as well. This is an upper bound on the auxiliary storage required by an exact conventional merge, even if very small.
4. Compare a local reversible injection that uses otherwise impossible merged values for the entries that fail method 2. See [proof](PROOF.md). It receives neither an index stream nor source-dependent constants. Compare altered outputs, maximum and RMS errors relative to ordinary FP32, and check the exact inverse on all states. Transitions may decode the current aggregate and install another directly. This requires the original factors of both active sets. It does not promise a single additive removal. Count the sites and states on which a repair is actually needed.
5. Quantify the discrepancy of rounding the total displacement to a fixed multiple of two to the power minus 23, adding it to the original value and rendering once. This isolates resolution. This numerical comparison is not a separate rollback claim for that rendering.

### Decision

Zero failed inversions required. A single counterexample over the admitted domain defeats the method. Check the proof on signed zeros, exact bin boundaries, partner signs, adversarial small and extreme shifts and every starting word. Check corruption and a no-write rejection. Report error on every matrix. If restoring the nearest source alone succeeds on all 15 states, report no added restoration capability on this menu. If the precision repair changes more than one conventional output per million entries on any state, or its RMS discrepancy is not smaller than that of the fixed grid in every state, reject the local fidelity objective. A win here would be for an arithmetic component, never a serving or task superiority result. No repeated-data confidence interval.

## Comparisons that matter for a later serving test

The [original LoRA construction](https://arxiv.org/abs/2106.09685) already permits merging at inference. [dLoRA](https://www.usenix.org/conference/osdi24/presentation/wu-bingyang) chooses between merged and unmerged inference. [V-LoRA](https://arxiv.org/pdf/2411.00915) describes in-place addition and subtraction across layers. [MDM-OC](https://arxiv.org/pdf/2507.20997) studies unmerging through algebraic subtraction of orthogonalized updates and measures task behavior after removal. An exact hash criterion asks a separate numerical question. These precedents make a comparison against a second saved FP32 checkpoint alone insufficient. Nor does a sequential specialist service replace the heterogeneous concurrent batches supported by [S-LoRA](https://arxiv.org/abs/2311.03285).
