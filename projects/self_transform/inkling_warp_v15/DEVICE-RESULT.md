# Both compact CPU specialists kept every success on a physical Doppler peer

**One resident Inkling generated 16 correct functions out of 16 on Jupiter for each of the two compact programs and for four examples in context.** Each output passed all 324 cases for its function with no translation. All 15 previously correct factual answers survived both active programs. After removing each program, every base factual score vector and ordered expert selection reproduced its original digest. This passes the [transfer test](DEVICE.md) on the known Hemlock development set. Self-Transform remains at Rung 2.

[Score and cost table](DEVICE-TABLE.md) · [Device events](receipts/device01/events.jsonl) · [Service checks](receipts/device01/guard) · [Fresh](receipts/device01_fresh.score.json) · [Timed](receipts/device01_timed.score.json) · [Four demonstrations](receipts/device01_shots.score.json)

## What moved across backends

One complete, continuously loaded [paged Doppler graph](PAGED-RESULT.md) ran each request from its ordinary prompt through its own greedy continuation. No outputs were forced. All 48 calls per position remained. The first fresh attention fit, 12,360 B, used all 48 correction positions. The earlier 15,944 B packet used 36, leaving the second core visit untouched and applying the previously selected first and third visit gains. The two programs shared the same on-device correction code.

The fresh program changed the text on **levels** across CPU and GPU. Both versions passed every input. The other 15 texts and all 16 from each remaining arm matched the respective CPU hashes. The unchanged model made the same factual decisions as the CPU, including its one existing error. The four-example condition used ordinary base factual prompts. The test verifies removal of an external correction, cache reset, immutable packet and outer host-bank checks. It does not exercise inverse writes to weights or read back every device parameter.

## Cost boundaries

The timed program used 1,303 input tokens across the requests versus 8,183 for four examples, saving 6,880 prompt tokens. Its 16 requests took 196.874 s versus 202.415 s for fresh and 445.065 s for demonstrations. The last condition included 889 ms of recorded peer engine activity on one request. These are observations in fixed order with cold histories and cold page tags. Each specialist was attached once for its group. The [Reploid scheduler](https://github.com/clocksmith/reploid/blob/1da7c909aa6c11fffca3ef9458381d2af4895bb3/packages/reploid/src/chat/scheduler.js#L106-L123) resets and clears adapters for each request, including cancellation. No wall-clock advantage is qualified. An efficient sidecar can implement exactly the same action and an example prefix can be cached in a runtime permitting that reuse.

The tracked peak of 13,514,575,184 GPU bytes excludes the 8,790,736,896 B outer bank on the host. There was one model, no replica of the full checkpoint. The GPU arena caches temporary expert rows. The process peak in the table is sampled. The cost of loading, separate verification, private tracing and offline grading is distinct from per-query timers.

## Recount

Check DEVICE-RESULT.sha256 and its dependencies. Run `python3 -B gpu/code_report.py device01 pagetrace1`. Before grading, the pinned tokenizer and reader checked output and ID-trace digests for all three arms. Mars ran the pinned grader on completed prediction files. The first collection attempt preceded completion of decoding and produced no scores. The completed files were collected again without repeating inference. No keys reached the worker and no reserve was used.
