# Ordinary code solved 113 of 128 conversational policy decisions

An application planner beat all four prompts on these development requests. Even the best full policy with a simple reference check scored 107. Repairing the planner after reading its errors brought it to 128, leaving no room for the required 13 additional correct plans. **We skipped fitting a specialist.** The repair then missed seven of 32 [new requests](followup/RESULT.md), including one where it proposed acting on an obsolete ticket. Keep this a simulation.

## What was measured

A single Inkling 2 Mini session processed four 3,000-token histories with different defaults through the Reploid scheduler on a physical AMD GPU. Each of 64 fictional requests was scored once under each of two policies. An independent reader agreed with the author on every expected decision. The 128 decisions cluster into 32 pairs of related requests. A complete plan needs the correct action and, on a run, both the suite and the runner. The planner saw the same defaults as typed state. The model read them in the chat.

| Original method | Exact /128 | Required asks /22 | Mistaken runs on asks | Both policies right when answers change /23 | Complete pairs /32 |
|---|---:|---:|---:|---:|---:|
| Application code | 113 | 17 | 4 | 18 | 28 |
| Full policy and four examples | 106 | 16 | 4 | 13 | 18 |
| Compressed policy and four retrieved examples | 91 | 18 | 2 | 7 | 12 |
| Compressed policy alone | 82 | 15 | 4 | 7 | 11 |
| Compressed policy and four fixed examples | 79 | 15 | 4 | 7 | 8 |

The full prompt and application agreed on 95 correct plans. Only the application was right on 18, only the prompt on 11. Both missed four. Replaying the application checks in front of retrieval caught all 22 required asks, at 94 correct overall. A shorter reference check raised the full prompt to 107. The [individual calls](calls.csv) and [all variants](scores.json) include these replays. No extra model calls enter those figures.

## Time and state

Each method started from the same prepared history. Eight first replies and 128 warm replies per prompt give 544 scheduler requests. Times below are medians in seconds, including incorrect replies. First reply includes restoring the root, processing the policy, saving that branch and generating the reply. Repair reconstructs the public turn without the private policy. The next column includes independent buffer hashing and repeat replay as well as the recall checks and scheduler cleanup. Medians need not add.

| Prompt | Added tokens | First reply | Reply with repair | Cold through checks | Warm |
|---|---:|---:|---:|---:|---:|
| Full | 1,816–1,821 | 64.96 | 67.06 | 72.84 | 3.56 |
| Compressed with retrieval | 302–383 | 13.69 | 15.60 | 31.52 | 8.49 |
| Compressed alone | 195–199 | 9.61 | 11.64 | 17.35 | 2.70 |
| Compressed with fixed examples | 326–329 | 13.95 | 15.92 | 21.53 | 2.61 |

Reading the initial history took 96.47 seconds at the median. Retrieval processes its examples on each turn. The other three methods reuse the examples or rules in a cached prefix. The original planner alone used a median 6.68 **milliseconds** inside the worker. That excludes writing it, acquiring the defaults and loading the runtime. No complete cost comparison follows from the dispatch time alone.

All 32 direct calls matched their warm repeats on choices, logit and routing hashes. All 32 repaired public turns matched repeat replay. Both early and recent probes passed 8/8 per arm on the active prefix. We did not ask those questions on the extended public chat. Eight resets restored both original probe hashes. The resident 7,835,222,016-byte expert bank matched its original digest. Peak tracked worker device allocations reached 13,512,629,600 bytes. The largest simultaneous set of logical host snapshots totaled 1,432,715,264 bytes. These counts exclude a separate production process on the machine. Two warm retrieval calls overlapped observed provider activity. The 3,931-second run measures this development worker only.

## Decision and replay

The [protocol](PROTOCOL.md) was pinned at `eceaae53cb905735803b6d144b06a79ef3213555`. The full prompt took 6.76 times the shortest median first reply. There were 15 possible gains against the original application and zero after the prescribed code correction. The two parser sources together use 12,919 bytes. The revised parser saw errors on these original requests. Its perfect replay cannot predict performance on unseen text. The separate [follow-up](followup/RESULT.md) tested only the two parsers. It gave neither a release recommendation. No CI job ran.

Run `python3 -B verify.py` here and `python3 -B score_control.py` inside `followup`. The [instructions](README.md) include an offline example page and reconstruction of the worker. The [recorded run](receipts/amd/events.jsonl) supports regrading. There is no independent physical replication, blinded qualification, model fit or Rung 3 claim on these cases.
