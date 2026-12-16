# Can generation stay inside the existing expert buffer?

**Use a fixed set of 170 experts for all twelve outer layers after reading the prompt.** On the [six-expert GPU run](NARROW-RESULT.md), these layers still uploaded 285 GB in 16 requests with the first attention fit. In the same device layout all 36 core visits already have their weights on the GPU. A closed set would replace every subsequent outer expert upload with one initial fill. The hard question is how many complete answers would survive.

## One frozen choice of bank

Use the first [fresh attention program](BREADTH-RESULT.md). Process every prompt at full width including the first answer distribution. Only when feeding generated tokens back into Inkling limit each outer layer's choices. The program changes computation explicitly. It is never a transparent placement change.

Count full top-eight choices at all positions supplied with answer tokens, excluding the stop token, in the 16 original training pairs. Gather the positions by teacher forcing on the four consecutive groups of four. Keep the eight most frequent experts per layer and allocate remaining slots in decreasing order of count across the corresponding format. Break ties by layer and then expert. Use 85 slots for layers 0–5 and 18–19 and 85 for 20–23. The [two alternating address sets](SLOTS.md) occupy 255 of 256 units in each field. Check every collision and charge 1,078,686,720 B for a cold fill after each prompt. The full host bank stays resident. A live implementation would need the address map and a route kernel able to read it.

## Can the available experts stand in for the missing ones?

Select by the unchanged biased scores within the bank. Compare the first four and the first eight, using the ordinary unbiased probabilities normalized to sum eight. In two more arms, use the restricted eight and multiply each coefficient by a fitted gain. There are two gains for an expert, one when it was in the original top eight at the **current** input and one when it was promoted. A gate score costs no expert-weight fetch. The resulting weights can be signed and need not sum to eight.

On the original training inputs, each column of Z is an available expert output times its restricted mixture weight. Assign it to the matching gain. Sum columns sharing one gain, stack all positions and regress onto the original layer mixture y. Minimize

    ‖Zg − y‖² + 0.05 trace(ZᵀZ) / len(g) × ‖g − 1‖².

Use an FP64 Gram solve, clip each gain to ±3 and round through FP16. A pooled control shares two gains per layer. The individual program has 340. At runtime, use the rounded gains in FP32. The 192-byte mask plus 8 bytes framing and 32 bytes checksum gives total sizes of 232, 280 and 912 B before the 12,360-byte specialist. A 170-entry map of layer, expert and address would take another 510 bytes in simple byte triples. Installation, address decoding, gathering and memory for model state and training are separate costs.

## Decision

Use the same one-model Jupiter CPU as [the original fits](SMALLFIT.md). Require all factual logits and both batches of initial development scores to match the original packet exactly. Collect every native completion, restore the whole checkpoint and base probes after each arm. The factual checks concern only the unchanged prefill. The CPU evaluates eight restricted experts even in the four-expert control.

Require **16/16** to warrant a physical screen. Prefer four, eight, pooled and individual in that order among passing methods. A reason for individual gains requires two more successes than every other arm. Otherwise retire that explanation. No replacements, retuning or gating on the calibration residual. A complete miss retires this bank. A positive result still needs independent tasks, longer factual answers, optimized ordinary pruning, cached prompts using the same support, address and prefill costs, and end-to-end measurement. The study cannot establish a speed or autonomy advantage.

Check BANK.sha256 and dependencies. Run python3 -Bu bank.py NEW_DIR under the six-thread CPU launcher. Limit to 45 minutes, 52 GiB RSS and four MiB new files. No reserve inputs. Grade only on Mars. Recount with python3 -B bank_report.py bank01. Prior checks covered 32 layouts, 2,688 ordered selections including ties, 1,656 single-byte changes, 15 regressions against dense least squares and four paired synthetic traces through all 48 calls.
