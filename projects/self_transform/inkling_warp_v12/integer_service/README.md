# Direct products from the integer array

The [two-byte bridge](../integer_bridge/README.md) tests integer arithmetic, including what ordinary quantization discards. [This experiment](PLAN.doc.jsonl) separately asks whether the changed coordinates alter what Inkling says.

## Numerical qualification

The [direct reader](read_grid.c) sign-extends 16-bit words, converts signed integers to FP32 and applies the row's power-of-two scale inside the matrix product. It never caches a decoded weight matrix. On one Apple CPU thread the largest relative error over [388 products](mac-products.json) was 2.87 × 10⁻⁷ against FP64. Four products exercised signed extremes and all row scales. The other 384 used three original Inkling projections, two codes, 16 subsets including empty and batch lengths 1, 3, 8 and 13. The comparison is with the same decoded weights, so this isolates product error from the error of representing a weight on this grid.

The [second fixture](fixture.json) uses the two-bit rank-one H program and the earlier C, V and D numerical packets. The letters M, P and T in fixture mode denote array slots only. They carry no evidence on the new tasks. An independent NumPy implementation computes destination digests using an independent factor unpacker. The C owner registers those states and checks original restoration. [The read test](test-mac.json) exercised all seven visits with dummy activations. In this fixture the two grids produce different outputs, and the original BF16 product after restoration matches the starting product.

## Conditions for a model result

Only the actual four frozen programs on the [second development panel](../speech_tasks/SECOND.doc.jsonl) can enter this comparison. Run the independent arithmetic check again before loading them. Reusing the earlier numerical packets would invalidate the test. The original native session, conventional integer grid with a separate recovery index, integer grid with embedded recovery and both unmerged products have distinct costs. Count all of them. The [grading code](judge_grid.py) reuses the independent task evaluators and opens development keys only after hashes for all 1,160 responses have been checked. No reserved case belongs to this run.

Run `WITH_TENSORS=1 bash verify.sh` to check these records, the native test on extreme words and the rejection fixtures. The arithmetic reference and the worker use different processes. Model prompts and full completions remain with the authorized replay host. Replaying the model requires the pinned checkpoint, tokenizer and the locked predecessors.
