# Cached examples erase the apparent serving lead

**The scheduled specialist saved 0.036% against warm examples and 1.889% against the fresh attention edit.** All three solved 16 of 16 Hemlock functions and kept the 15 previously correct facts on one physical Doppler GPU. Even a free choice of the fastest program in hindsight for each request would save just 1.374% over the best fixed one. Stop both speed claims on this workload. Self-Transform remains at **Rung 2**.

[Warm comparison](WARM-TABLE.md) · [Best possible choices](CHOICE-TABLE.md) · [Setup and reuse](SESSION-COST-TABLE.md) · [Original cold run](DEVICE-RESULT.md)

## What a peer pays

| Program | Snapshot with metadata | Build and save | Mean first scores | 16 requests |
|---|---:|---:|---:|---:|
| First and third visit gains | 7,372,904 B | 1.26 s | 2,437 ms | 185.762 s |
| Fresh attention fit | 7,372,904 B | 1.17 s | 2,416 ms | 189.340 s |
| Four demonstrations | 91,916,064 B | 16.37 s | 2,532 ms | 185.829 s |

The demonstration history costs an extra 84,543,160 bytes and about 15 seconds to create here. The ordinary fresh edit also avoids that larger history. The tracked GPU peak was 13,514,575,184 bytes during model loading, with a separate 8,790,736,896-byte host bank. The three snapshots coexisted. Their sizes cannot be subtracted from the startup peak to infer a device memory saving.

The example arm was about 248 seconds slower than scheduled in the earlier cold 16-request run. Here the difference was 67 milliseconds **for all sixteen**. The two trials had different schedules, cache policies and device conditions. The paired warm comparison controls order within this trial. Its percentile intervals for scheduled savings were −1.453% to +1.464% against examples and +0.247% to +3.816% against fresh. Both upper endpoints are below the required five percent. These intervals describe this panel. No energy or network result follows.

The [program choice test](CHOICE.md) gave the chooser the mean cost on each request before selecting. Choosing from one round and charging the other saved 0.312% or 0.396%. The [serial cost calculation](SESSION-COST.md) gives no batch count with a five percent win for either edit over both alternatives. Charging just the sixteen CPU update times and building the caches gives examples at least a five percent advantage for the first 32 batches. This is a projection with incomplete training and search costs.

## Exact recovery and its limit

A single checkpoint served 96 requests in mirrored orders. Each arm bound its program, restored its own prefix, generated from the remaining tokens, synchronized, detached and cleared the sequence and page tags per request. All 48 repeat pairs reproduced every generated token, logit digest and recorded outer expert sequence. The two monitored peers recorded zero GPU engine time inside the measured requests. One 60.858-second service window pause was outside them.

Each direct split-prefix continuation matched its restored counterpart on the first test suffix. The original unsplit runs differed. All 16 four-example logit traces matched the cold traces. Neither specialist matched a full cold logit trace. All scheduled texts matched. Fresh changed the text of `cloud`, and both versions passed the 324-input grid. The 448-token example prefix is an exact multiple of the 64-token chunk size while the 18-token specialist prefixes are not. This is consistent with rounding under changed boundaries. The experiment did not isolate its cause.

All 64 factual traces matched their full-input references. The outer host bank and packet digests stayed intact. The runner used external bindings and discarded transient state. No in-place mutation, user history, second checkpoint or public service change was involved. Production [cache eligibility](CONTEXT.md) is separate.

## Audit trail

The first [observer failure](WARM-FIX.md) and the [sequence reset failure](WARM-ENTRY.md) cost approximately 217 and 250 seconds of guarded wall time. The [successful check](WARM-CHECK.md) took another 340 seconds. The [guarded comparison](receipts/warm01/guard) took about 1,482 seconds, including setup and audits. None of the check timings enter the 96 requests. The first tokenizer invocation used a relative output path that became invalid after its runtime changed directories. An absolute path decoded the already completed recordings. No generation was repeated. The local [timed](receipts/warm01_timed.score.json), [fresh](receipts/warm01_fresh.score.json) and [example](receipts/warm01_shots.score.json) grades each reproduced byte for byte on Mars.

Verify WARM-RESULT.sha256, [WARM](WARM.md), [the window rule](WARM-WINDOW.md), both guard amendments and the [device events](receipts/warm01/events.jsonl). The [offline recount](verify.sh) reproduces all four tables. Use an absolute path for the private decoder. All outcomes use the known development panel. No reserve was opened.
