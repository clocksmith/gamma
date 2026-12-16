# Spend the same expert storage on all 24 layers

**Does an Inkling specialist need all 128 experts in each repeated layer more than it needs diversity in the early layers?** The [outer bank](BANK.md) reserves space for every middle expert on every visit. Its training log showed that the top 64 experts in layer 2 covered 92.4% of generation choices and the same number in layer 18 covered all of them. Instead of choosing 170 extra rows, redistribute the entire existing expert budget. This is a separate explicit model variant. It makes different routing decisions.

## Byte constraint

The current [physical setup](PAGED-RESULT.md) holds twelve four-bit banks of 128 rows and a 1,082,916,864-byte staging arena. The four fields and scales cost 4,478,976 bytes per four-bit row and 8,211,456 per eight-bit row. The total budget is **7,962,624,000 bytes**. With 64 rows in every physical layer we need 7,835,222,016 bytes. Hold that smaller number fixed for each candidate, leaving 127,401,984 bytes unused. The attention file plus 24 bit masks, framing and SHA-256 cost 12,784 bytes. These sums exclude shared model tensors, cache, program expansion, bindings and scratch. This experiment changes indices inside the CPU implementation and checks answers. A device placement has to prove its actual allocations and reload cost independently.

## Which rows to keep?

Use the first successful attention fit and the 16 original training pairs in four consecutive groups of four. Include all positions of the causal tree once, including prompt and answer. Record all 48 visits to the 24 matrices. A row chosen on any of a repeated layer's visits occupies one physical slot. Measure the existing top eight at each position, their uncorrected sigmoid values p and their projected expert outputs v. Attribute to each of those eight its fraction of Σ p²‖v‖² at that position. This is a measure of individual contributions. It omits correlations and cannot predict the result of rerouting by itself.

| Order | Policy |
|---|---|
| uniform | Most frequently chosen 64 per layer |
| visits | Maximize the total number of retained original selections |
| energy | Maximize the sum of retained contribution fractions |
| cover | Reward covering different positions, with diminishing gain on each |

For cover let s be the currently retained fraction at a position. The objective sums log(1 + 8s) over positions and visits. Within each physical layer, greedily order the experts by marginal gain, breaking ties by lower ID. The curve has nonincreasing increments. All variable policies take the first eight per layer, then merge the remaining increments separately by format. Enumerate every exact split of 10,496 units of 746,496 bytes at row prices six and eleven. Maximize the increment sum for the fixed curves with ties favoring more four-bit rows, then earlier layers and earlier ranks. This solves the allocation for the given curves. It does not imply a global optimum for the coverage objective.

## Two different costs

Use the selected set as a hard filter with the existing selection bias, ordering and mixture rule. Every visit still evaluates eight experts on the actual input. Whole applies from the first prompt position, including all factual probes. Tail starts with the first generated token as input, requiring a full prefill, an explicit changeover, and enough data transfer to install the new layout. Tail must match every first score vector for all code batches and probes exactly. Its facts only test the original prefill. Never combine the costs of whole with the answers of tail.

First check 15/15 retained facts. Only passing arms generate the 16 functions. Advance a phase only at 16/16 native, preferring candidates in table order with whole ahead of tail. A specific advantage for cover requires a passing result and two more functions at equal retention over every other arm in the same phase. A disqualified rival cannot be treated as a zero to meet that gap. If no phase qualifies, retire these four allocations. An independent screen would still have to include cached examples with their own equal budget, ordinary pruning and placement, complete memory and switching costs, longer facts and new tasks. No selector, timing claim or rung decision here.

## Recount

Check RESIDENT.sha256 and dependencies. Use the [six-thread Jupiter CPU contract](SMALLFIT.md), single checkpoint, 52 GiB maximum RSS, 45 minutes and 4 MiB of new files. Run python3 -Bu resident_support.py NEW_DIRECTORY. No new test prompts or private keys on the worker. Grade the original development functions on Mars. Recount with python3 -B resident_report.py resident01. Before starting, 90 exact allocations were checked against exhaustive enumeration, 144 coverage sums against direct calculation, every byte in four packets against one-bit changes and all 48 visits of eight paired synthetic traces against the application boundary.
