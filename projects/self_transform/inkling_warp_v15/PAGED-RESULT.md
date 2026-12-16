# One continuous GPU run reproduced the staged logits

**With the outer expert banks held in host memory, the 48-block Doppler run reproduced every previously recorded logit digest for both forced traces.** This removes the intermediate replay boundaries. It makes a full generation test possible on the shared device. Nothing here establishes correct generated programs or a latency advantage.

[Numbers](PAGED-TABLE.md) · [Procedure frozen first](PAGED.md) · [Two positions](receipts/pageprobe1/events.jsonl) · [32 positions](receipts/pagetrace1/events.jsonl)

## Cost of fitting this peer

Jupiter ran AMD RADV through Node WebGPU. Each test used one checkpoint and one continuous pipeline for four conditions. The recurrent expert banks and ordinary weights stayed on the device. The worker checked every one of the 282 model shards. The identical outer bank hash before and after covers 8,790,736,896 host bytes. The temporary GPU arena used 1,082,916,864 bytes, included in the peak **13,514,623,712** tracked device bytes. The node process footprint, driver allocations, upload copies and shared system memory have different accounting boundaries. Comparing the tracked peak alone to the unmodified 21,222,362,448-byte allocation would omit the host bank.

On the longer input the baseline reloaded every outer selection, sending 20.087 GB through the queue. The zero and reset conditions each reproduced its exact ordered choices while sending 14.994 GB, a reduction of 5.094 GB through interval reuse. The active correction changed the preferred token at one position and reproduced the earlier active scores at all 32. Do not infer elapsed savings from those fixed-order rows. Paging times include waiting for earlier GPU work. The 32 forced positions include a 13-token prefill and 31 more single-token steps per condition, with 1,536 block invocations. A different greedy choice never changed the prescribed next input.

## Checks

The intervention was an external rank-one correction. The final unbound state reproduced the full base logits. This demonstrates removal on the measured paths. No GPU weight was edited in place. The host bank and the file containing the correction also recovered their original hashes. The process exited after explicit resource teardown. Each service check found the provider ready and offering. No activity from the two monitored GPU clients was recorded in these inference intervals.

Check PAGED-RESULT.sha256 and dependencies. Run `python3 -B gpu/page_report.py receipts/pageprobe1 receipts/pagetrace1`. The offline recount compares hashes and counters. Repeating the physical check requires the captured device procedure. No reserve data.
