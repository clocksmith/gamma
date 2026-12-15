# A single Q/K/V adapter on Jupiter

The physical WebGPU test could not resolve a 5% opportunity. On an unchanged model the six paired controls varied by as much as 19.084%. Activating the complete shader with runtime gains set to zero changed block time by a median −4.282%. Removing a cost cannot be justified by that apparent speedup.

The [frozen test](GPU.md) requires the upper end of the interval plus the observed noise floor below 5% to retire this path. That sum is 23.407%. The lower end minus the floor is −32.462%. Neither decision passes. [Full table](GPU-TABLE.md) and [timing records](receipts/gpum01) include every sample.

## What ran

- Jupiter, AMD Radeon through Vulkan RADV Mesa 26.0.3, Node 22.22.1 and webgpu 0.4.0. Three independent processes ran successive groups of 6, 36 and 6 visits to stay within the public services' memory allocation. Peak tracked buffers reached 12,435,729,632 bytes. This figure excludes other allocations made by the driver and host.
- All 12 matched triplets and six repeat pairs passed both public providers' GPU counter checks. A six-thread CPU feature extraction study ran concurrently on the shared-memory host. Quiet counters do not bound all contention.
- One correction covered three distinct inputs. Each corrected replay recorded 1,536 dispatches, one per visit per position. All ran through the coalescing recorder. All 4,896 timestamp intervals were multiples of 65,536 ns. Clock granularity alone cannot explain the repeatability problem. For example, the second base pair differed by +586.613 ms across stages. The fifth differed by −593.428 ms, including −533.725 ms in the recurrent stage.
- The zero-gain and unmodified verification passes matched at stage boundaries and at the final logits. Both reproduced every recorded greedy choice. The active packet changed one of 32 choices on the fixed continuation. It has yet to be evaluated as a GPU specialist on unseen requests. This workload cannot grade language quality.
- The [initial arithmetic probe](receipts/gpuprobe) completed readback and hung on shutdown. The process was stopped (143). After adding explicit device destruction, the [two-token check](receipts/gpucheck1) and the main measurement exited cleanly. Maximum absolute shader error on the constructed inputs was 1.033 × 10⁻⁷ for the active correction and zero for neutral.

## Reproduction

From this folder run `shasum -a 256 -c GPU-RESULT.sha256` and `python3 -B gpu/report.py receipts/gpum01 | cmp - GPU-TABLE.md` to check the saved result. The reporter checks the run order, source model and packet, boundary agreement, dispatch counts, service counters and token replay.

To reproduce on provisioned hardware put a clean archive of Doppler d30bf4ae189ca256f5da8043f554337b4b9cfad6 in a disposable sibling folder named `doppler`. Include src, package.json, tools/bench-inkling-rollback.js and the verification file named in [the protocol](GPU.md). Use its Node dependencies. In that folder run `python3 -B ../inkling_warp_v15/gpu/prepare.py .` once. Retain the relative packet path from [the source manifest](GPU.sha256). With MODEL set to the pinned local weights, RADV selected and the host watchdog active, run `node st15.mjs measure STAGE FRESH_DIRECTORY PID1 PID2` for stages 0, 1 and 2 in order. Use the same initially empty directory for all stages and the two current public engine process IDs. The original guard checked service readiness, free GTT and RAM independently of the study. Private boundary tensors are regenerated during verification.

The score concerns instrumented GPU blocks only. A matched comparison of installed and external versions, switching costs, prefix caching and whole requests remains outstanding.
