# One continuous Inkling model on a shared GPU

**Can one Doppler pipeline reproduce every previously checked logit without replaying model boundaries or evicting the running services?** This is the prerequisite for generating and grading new code on this device. No claim about latency, specialist quality or deployment follows from passing it.

## Placement

The original load required 21,222,362,448 bytes of GPU buffers. Use one logical checkpoint spread over two memory tiers. Doppler keeps all ordinary weights and the expert banks in layers 6 through 17 on the device. Read the other 12 packed expert banks and scales once into 8,790,736,896 host bytes, verifying all 282 BLAKE3 shard hashes. Those banks have no second permanent device allocation. Put selected rows in a 1,082,916,864-byte device arena at their original expert addresses, keeping the original router, indices, scale arithmetic, packed formats and kernels. Host staging, driver copies, untracked memory, temporary row duplicates and disk page cache still cost resources. This design does not put all weights in VRAM.

At each outer layer read the ordered eight expert IDs per token from the real GPU, checking range and uniqueness. The readback completes all prior reads before the next overwrite. The two formats have different row widths. For each field track the owner of each of 256 intervals. Reuse a row only if every constituent interval belongs to the requested layer and expert. Clear all owners between arms. Clear the pipeline state too. No substitution of expert IDs, token ordering, checkpoint values or lower-precision operations. Use the [previous shader and reference](GPU.md). Check logical visit and physical state separately. In sequence order visits 18–41 use state slots 24–47, then visits 42–47 use slots 18–23.

## Frozen acceptance rule

Use two forced weather positions first, then all 32 only after the short check passes. Four runs share one loaded pipeline per check.

| Run | Intervention | Reference |
|---|---|---|
| Base | Reload every selected outer row, no corrections | Original staged base |
| Zero | Permit interval hits, issue zero corrections | Staged zero |
| Active | Permit hits, enable all original Q/K/V corrections | Staged active |
| Reset | Permit hits, detach the correction | Staged base |

Require exact SHA-256 of the vector of full logit hashes **and** greedy token hashes for every row against the published [two-position](receipts/gpucheck1/stage2.jsonl) and [32-position](receipts/gpum01/stage2.jsonl) results. Keep the input trace identical even if active decoding would diverge. Require unaltered host-bank and packet hashes, identical outer expert order on base/zero/reset, all 48 GPU block visits per position and unchanged service eligibility. Abort on an arithmetic or resource failure. The base recheck verifies those logits after detaching an external sidecar. It does not establish bytewise restoration of every device buffer after a weight edit.

## Reproduction

Use a fresh archive of Doppler d30bf4ae189ca256f5da8043f554337b4b9cfad6, including src, package.json, tools/bench-inkling-rollback.js and the pinned timing fixture. Check PAGED.sha256 here. Run `python3 -B gpu/resident.py PATH/doppler` and compare the emitted SHA-256 list with gpu/PAGED.sha256. Supply the same Node 22.22.1 dependencies as in the original GPU test. Place this archive two levels below the ST15 scratch root, beside inkling_warp_v14 and inkling_warp_v15. The shell supplies the same MODEL, Vulkan ICD, two monitored service PIDs, isolated scratch, GPU leases and watchdog as the original run. From PATH/doppler call `node ../../inkling_warp_v15/gpu/page-guard.mjs LABEL MODE PID1 PID2` with MODE probe or trace and a new empty output folder ../../LABEL. Save guard output and status. Compare both with `python3 -B gpu/page_report.py receipts/PROBE receipts/TRACE`.

15 minutes per check, 13 GiB tracked buffers, local guard at 12 GiB free GTT and 32 GiB available system memory. The independent guard also monitors the public provider and checks its offering before and after. No concurrent training or CPU study. Record the two other clients’ GPU times, data transferred and synchronized wall times for resource accounting. The arms run in fixed order and have distinct cache behavior. Any overlap invalidates timing comparisons. All active data are public development fixtures.
