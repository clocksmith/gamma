North-star link: Test whether corrections let one local Inkling solve the same recurring work better than a larger generic peer, and how much that peer benefits from the same corrections.
Headroom check: At least 140 of the 480 requests require opposite answers on identical evidence. Even perfect project-blind judgments would get at most 340. A larger peer can give distinct answers. On the 160 later requests its maximum is 160, so a gain of eight would be impossible above 152. Measure the available room before any competitive claim.

# Larger peer with the same owner feedback

**Give the larger model the same project choices, including permission to keep its own prompt cache.** This measures a practical competitor. Precision, runtime, prompt token counts and memory layout differ. Do not equate the two execution paths.

Use the local Qwen3.6 35B A3B Q4_0 checkpoint and the same offline Vulkan server as the [earlier peer study](../../inkling_warp_v16/giant/PLAN.md). Keep its engine and model pins, one private Unix socket, single context, native cache option, greedy grammar, no hidden reasoning, resource guards, offload requirement and preflight. Verify the checkpoint again after shutdown. The service and device checks must pass. Keep a record of failures. Do not modify a live service.

* Derive the chat, role, titles, questions, demonstrations, item text and retrieval order from the pinned joint Inkling input. Render Qwen's own delimiters. Omit only the Inkling thinking-control records. No project criteria, answers for later requests or additional tokens from other jobs. Both models have equal access to the 320 feedback labels.
* First check two feedback requests using only earlier examples, six calls apiece. Check the rendered order, counts, grammar, service and hashing. Then for each of 160 later requests run one decision without examples, the ordinary A-then-B joint answer, the set answer, both separate projects and four retrieved demonstrations. The order rotates, then reverses every six requests. Each solo result sees just its own answers. Pair the two separate results to score the solo method. Count both calls and their time. No drops for malformed replies. Any missing field fails the pair.
* Use the same precommitted score for all five competitors, including conflicting cases and individual project results. Report the stronger model for each presentation and the best ordinary result overall. Report preparation, startup, setup, warm and cold prompt work as observed, host memory, GPU allocation, reply, verification and release. The single socket can benefit from cache reuse between competitors. Times come from the observed order. There is no simulated replay of Qwen's answers to the 320 earlier requests and no test of chat editing on this arm. Do not compare totals to a complete learning run as if they covered equivalent operations. A disk hash does not establish in-memory restoration.

## Rebuild

Use the [device input](../BUILD.md) for `together` on the full queue and the same guarded private launch as the [previous Qwen control](../../inkling_warp_v16/giant/PLAN.md). From the parent directory with a fresh private output path, run

```sh
shasum -a 256 -c peer/FREEZE.sha256
python3 -B peer/prompts.py "$INPUT" "$TOKENIZER" "$OUT/inputs.json"
python3 -B peer/package.py "$OUT/inputs.json" "$GUARD" "$OUT/worker"
cmp "$OUT/worker/transfer.sha256" peer/transfer.sha256
python3 -B peer/test.py "$INPUT" "$TOKENIZER" peer/transfer.sha256 "$OUT/inputs.json"
```

Sequence 0 is the short check and sequence 1 the full set. Verify a captured directory using `python3 -B peer/audit.py RUN REPORT --book "$OUT/inputs.json"`, adding `--trial` for sequence 0.
