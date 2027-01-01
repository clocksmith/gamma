# Using the reversible projections for full generation

In one resident Inkling 2 Mini process the three learned projections moved to Doppler WeightBuffers. Doppler's normal matrix multiplication consumed the edited values every time layers 11, 17 and 23 ran. All other model operations remained on CPU. We used Mesa llvmpipe software Vulkan. No physical GPU was involved. The [shape comparison](shape.json) and [complete measurement](TABLES.doc.jsonl) answer different questions.

**The edited model wrote the same functions.** Across the base, two LoRAs and two paired edits, all 1,400 token IDs agreed with the [original CPU process](../generation/README.md). The best edit and both LoRAs got all eight functions right. Cross-group pairing got seven, base zero. Both sets of 16 factual next-token comparisons and every yes/no decision matched their corresponding CPU arms. The largest absolute change to a candidate score was 0.00006104. These are reused development requests, with no new evidence of better accuracy than LoRA.

**The buffers survived reuse.** There were 1,575 projection calls. All 17 changes matched the three expected device trees. In particular, taking the first edit out of ABC reproduced the scores and bytes of BC installed directly. The same held for AB to B and BA to A. The final streamed flat hash agreed with the original FP32 representation of the three BF16 matrices. Hashing the other 819 tensors at closing reproduced their initial digest. We tested three edits for one task. This cannot demonstrate multiple independent skills.

**The inverse used no saved matrix.** An independent CPU path registered the eight destinations from the original arrays. After transfer, the host zeroed its anonymous arrays, removed them from both tensor dictionaries and verified expiry of every weak reference. The new numerical authority was the device buffer. Every inverse used just the active program bytes, the current values and the shared support code. The per-site trees verify the output and cannot undo a write. This arrangement assumes exclusive ownership and a healthy process.

**Software execution was slow.** End-to-end changes over the local pipe took 176.94 ms median and 302.07 ms maximum. The whole measured session took 1,285.59 s and exchanged 2.69 GiB through the pipe. The numerical comparison is a deployment check for three specific Doppler projections with a separate host controller and CPU backbone. Neither a native full-Doppler time nor a hardware-GPU speedup follows from it. The low-millisecond [CPU vector clock](../gqa_cpu/README.md) belongs to an independent test without inference.

## Replay

The first [software trial](attempt-1/error.txt) caught an incorrect shape assertion. Once corrected, all 108 full-shape matrix comparisons were within the frozen tolerance of 0.0001 relative error against FP64 products. The largest was 0.000001065 rounded upward. Preflight rejected the overflow in the third projection without altering any destination. The [replay guide](REPLAY.doc.jsonl) records the correction and the pinned environment.

[Original plan](PLAN.doc.jsonl) · [Generation protocol](FUNCTIONS.doc.jsonl) · [Worker](worker.mjs) · [Kernel](gqa12.wgsl) · [Handoff](deployed.py) · [Timeline](hybrid-log.jsonl) · [Recount](judge_hybrid.py) · [Verdict](hybrid-outcome.json)
