# Software Doppler projections inside the full CPU model

A changed generation is any request where the ordered output token digest differed from CPU. Scoring uses 324 integer pairs for each function. The two factual score columns count changed unrestricted first tokens and changed yes/no answers among 16. The maximum error is over both alternatives on all probes.

| Method | CPU /8 | Hybrid /8 | Changed generations | First tokens | Answers | Max error | Tokens | Prefill s | Decode s | KV and history B |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| Base | 0 | 0 | 0 | 0 | 0 | 0.00002098 | 272 | 27.01 | 34.23 | 565446096 |
| Rank four | 8 | 8 | 0 | 0 | 0 | 0.00002480 | 281 | 26.97 | 34.66 | 565446096 |
| Two-bit rank one | 8 | 8 | 0 | 0 | 0 | 0.00006104 | 281 | 26.88 | 34.05 | 565446096 |
| Sibling turn and waves | 8 | 8 | 0 | 0 | 0 | 0.00001907 | 281 | 26.72 | 33.96 | 565446096 |
| Cross-group turn and waves | 7 | 7 | 0 | 0 | 0 | 0.00001526 | 285 | 26.57 | 36.38 | 565446096 |

## Removing the first program

A is the learned sibling edit, B the cross-group control, C the three real shears. Each row uses a fresh prefill for the eight function requests and 16 factual prompts. Repeated states require identical next-token scores on both sets. Switch time below is the full pipe round trip on software Vulkan. It excludes the two subsequent model calls.

| From | To | Wall ms | Worker ms | Score check |
|:--|:--|--:|--:|:--|
| Base | A | 172.19 | 170.78 | First observation |
| A | AB | 156.47 | 155.18 | First observation |
| AB | B | 236.62 | 235.34 | First observation |
| B | Base | 172.70 | 171.58 | Exact repeat |
| Base | B | 172.71 | 171.41 | Exact repeat |
| B | BA | 168.69 | 167.42 | First observation |
| BA | A | 238.86 | 237.59 | Exact repeat |
| A | Base | 176.94 | 175.80 | Exact repeat |
| Base | BC | 203.65 | 202.17 | First observation |
| BC | ABC | 279.67 | 278.39 | First observation |
| ABC | BC | 302.07 | 300.70 | Exact repeat |
| BC | C | 220.91 | 219.48 | First observation |
| C | Base | 168.97 | 157.23 | Exact repeat |

Counting the additional two installs and two removals for generation, the 17 changes took 176.94 ms median, 279.67 ms p90 and 302.07 ms maximum. All destination trees matched. The server streamed the closing flat hash separately.

## Session costs

The instrumented model made 1575 projection calls for 130375 rows, spending 332.91 s in synchronous projection calls. Wall time for the model session was 1285.59 s. Registration took 2.54 s of the 2.97 s projection handoff, including LoRA upload. Host process peak was 20.173 GiB, excluding the Node worker.

| Allocation or traffic | Bytes |
|:--|--:|
| Authoritative FP32 weights at three sites | 84934656 |
| Host weight backup after handoff | 0 |
| Three program files | 12276 |
| Digest reference values | 768 |
| Command and tree buffers | 769800 |
| Input staging and output readback allocations | 19353600 |
| Unmerged rank-one FP32 factors | 64512 |
| Unmerged rank-four FP32 factors | 258048 |
| Readback per weight transition | 100 |
| Total host to worker | 1687413521 |
| Total worker to host | 1201718309 |

Traffic includes framing. The device status and roots are only part of the worker response. These entries are individual sizes, not an estimate of peak VRAM. The totals exclude internal driver, buffer-pool and allocator overhead. The execution used Mesa software Vulkan throughout.
