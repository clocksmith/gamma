# The switch result is specific to the original sparse CL01 programs

[Gate](GATE.doc.jsonl) · [CPU software run](software.json) · [AMD trial](hardware.json)

The clock includes constructing and validating the per-pair command stream, the upload, device validation and commit, tree hashing, flag and root mapping, and comparison to a precomputed reference. All 100 transitions passed the strict 20 ms maximum with a median of 1.329 ms, nearest-rank p99 of 3.565 ms and worst time of 4.209 ms. Every destination matched its independent CPU root, including A then B then removing A, and A then B then C then removing A. Five operations suffice for that second removal. Register-local intermediate values get range checks. Digests cover the committed state after each transition. No per-operation digest exists inside a fused transition.

One Jupiter run used the real quantized layer-23 projection in isolation with precomputed v8 positive sine packets, one shared immutable row, and precomputed reference digests. The 48-step model and its request stream were absent. The test measures a different configuration from v8. It does not isolate the contribution of warmup, hash choice, hardware load or dispatch. It excludes training, regeneration, model load, warmup, inference and precomputing reference states. It supplies no matched win over resident LoRA. There is no test here of different task rows, dense edits or CL02. A dense stack would require slot-indexed rows, new coefficient storage and an overflow test.

| Allocation | Bytes |
|---|---:|
| Q16 codes, authoritative device matrix | 14,155,776 |
| Scales | 9,216 |
| Shared row | 9,216 |
| Sine table expanded to i32 | 1,024 |
| Three 500-byte input packets | 1,500 |
| Five-operation command capacity | 23,764 |
| GPU hash ping-pong | 265,632 |
| Fourteen 4-byte count parameters | 56 |
| Overflow flag and mapped readback | 4 + 36 |
| Reference root payloads for six states | 192 |

This is a buffer ledger, excluding allocation alignment, runtime overhead, flags on the host, shader code, host command construction and model storage. Warmup uses a 12,288-byte key and a 9,216-byte result. The CPU reference allocates a 28,311,552-byte dequantized input, integer conversion, temporary concatenation and tree. Startup and teardown each read the full matrix and scales. Those buffers are unnecessary for inversion. The hot path maps 36 bytes and retains no weight snapshot for restoration.

## Replay

After ../replay.sh in a scratch directory, install the already provisioned Node webgpu 0.4.0. Copy this directory's source files, excluding the two result JSONs, to a fresh switch/ child of that directory. Copy v8 bundle.wgsl and matmul.wgsl and scratch lift.mjs, row.bin and sin.bin to switch/. From that directory run python3 make.py and sha256sum -c plan.sha256. Use the Vulkan lavapipe ICD with LP_NUM_THREADS=5 and node bench.mjs software first. The actual command used VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.json. For an approved idle hardware window, hardware.sh requires WATCH_GPU_PID for the resident service guard. No new timing is inferred by verifying the receipt.

## Adapter comparison limit

The [original timing table](../../inkling_warp_v8/TABLES.doc.jsonl) reports 21,768 bytes per serialized rank-one adapter and median attach of 0.951 ms without a hash. Detach took 1.202 ms, or 14.67 ms with the old projection readback. The mixed sparse transitions here had a longer median than that attach. Neither timing includes construction. The label workload, digest path, and residency differ. A claim about total service cost requires a paired lifecycle trial with matched verification policy.
