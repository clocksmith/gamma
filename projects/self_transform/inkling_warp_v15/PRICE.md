# Can the specialist say which outer experts to fetch?

On the [uninterrupted GPU trace](PAGED-RESULT.md), 32 positions required 14.85 GB of host submissions even with interval reuse. The twelve outer layers account for this entire expert bank. The same eight-expert rule there and in the always-resident core spends different resources. This experiment leaves the 36 core visits untouched. It asks which **four** of the eight experts each outer visit needs, before reading any of their weights. This differs from [assigning a fixed width per visit](WIDTH.md).

## A measurable training signal

Use the [first fresh attention fit](BREADTH-RESULT.md) throughout. For its eight selected experts, let f be the uncorrected probabilities normalized to sum to one, v the individual expert outputs, and y = 8 Σ fᵢ vᵢ. If a set D is dropped, the exact local displacement after renormalization is

    y_kept − y = Σ_D fᵢ (y − 8 vᵢ) / (1 − Σ_D fᵢ).

For each example prefix, project each parenthesized vector onto the gradient of answer loss with respect to y. One reverse traversal supplies the eight projections across all twelve outer layers. No derivative through the discrete ranking is needed. This estimates the immediate cost of the removal, ignoring subsequent rerouting and higher order effects.

In each outer layer and expert, record the mean μ and standard deviation σ of those scalar projections over the original 16 training pairs in their eight original batches. Use all positions of the shared trees. Add twelve observations' worth of weight at mean zero and the layer's pooled second moment. Express both quantities in sixteenths of the pooled RMS, round to nearest even, clip to signed bytes from −127 to 127 and enforce σ at least one. No fitted scale per layer is needed. The 1,536 pairs, eight-byte header and 32-byte digest take 3,112 B, or **15,472 B** including the attention correction. The table alone expands to 12,288 B in FP32 on CPU.

## Fixed alternatives

Every token, including prompt tokens and retention questions, uses the original eight choices in the core and four in each outer layer. Preserve relative order and normalize to total weight eight. Three rules enumerate 70 subsets using only scores, IDs and the optional table. Ties use lexicographic order of the four retained positions.

| Rule | Decision |
|---|---|
| first | Retain the first four in corrected order |
| mass | Retain the four largest original sigmoid scores within the eight |
| flat | Minimize Σ_D fᵢ² divided by the square of retained mass |
| individual | Replace that numerator by Σ_D fᵢ² (μᵢ² + σᵢ²) |
| joint | Use (Σ_D fᵢ μᵢ)² + Σ_D fᵢ² σᵢ², allowing signed effects to cancel |

The last rule models independent residuals. Correlation and distribution shifts could invalidate it. It has to beat a rule using the identical table without cancellation. The three simpler controls need no learned table.

## Decision and reproduction

Require an exact original attention control on all factual logits. First check recovery of the original model and probes after calibration. Require all 15 original facts for an active rule to enter free generation. Count native programs, translator outcomes, and changes compared to the unpruned arm. Each candidate must match all **16/16** and keep all 15 facts for a physical screen. Prefer a simpler passing rule. Require two additional native successes over every eligible control, including individual, before attributing a benefit to modeling joint effects. No such attribution if a rival has missing native grades. If all fail, close this half-width configuration.

The CPU evaluates eight experts even when only four contributions enter the mixture. Report the fraction of retained outer choices outside the original first four, including probes. Do not infer transferred bytes from work counts. Chunked prompts may still need most experts and changes can lose cache hits. Larger tasks, dynamic width controls, the fastest conventional cache and physical timing at equal quality would be needed for any systems claim. A generic pruning win common to ordinary adapters alone cannot show an advantage for self-editing.

Check PRICE.sha256 and dependencies. Use the [study setup](SMALLFIT.md) on six threads, one resident model, under 52 GiB and 35 minutes. Run `python3 -Bu price.py NEW_DIRECTORY`. Grade only completed candidates on Mars. Verify source hashes and saved bytes, then reproduce the table using `python3 -B price_report.py price01`. No reserve access.
