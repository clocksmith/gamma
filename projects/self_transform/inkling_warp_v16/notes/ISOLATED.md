# The job can run outside the conversation

**One local Inkling with a separate history per job got both decisions right on 125 of 160 requests.** All 20 repeated requests matched. The original 3,000-token chat, both factual probe answers, their score hashes and the expert bank digest returned intact. The jobs were self-contained. They did not require the model to recover facts from that chat.

[Comparison frozen before scoring](COMPARE.md) · [Two-job check](own-practice.zip) · [Recorded comparison and scoring](own-full.zip) · [Next test with committed replies](../chat/PLAN.md)

## What changed

One job's exact role, header and 16 user-labeled examples went into an independent model history on first use. The scheduler switched among 20 histories on one checkpoint. Each later question used the same two decisions as in the [original comparison](../PLAN.md). The first answer went into the second question. The exercise used no learned score correction. No generated advice was added to the shared chat.

| Compared with | Rival correct | Isolated got right after rival missed | Isolated missed after rival got right | Jobs better / tied / worse |
| --- | ---: | ---: | ---: | ---: |
| Plain Inkling | 101 | 40 | 16 | 12 / 4 / 4 |
| Four retrieved examples | 120 | 14 | 9 | 7 / 6 / 7 |
| All examples after the common chat | 128 | 5 | 8 | 4 / 10 / 6 |
| Same with two small output corrections | 132 | 5 | 12 | 4 / 8 / 8 |

The first decision was correct 134 times and the second 149 times. The isolated path missed 35 complete requests. It gave up three relative to the uncorrected shared path. Both the prefix and the grouping of inputs changed, so the difference does not isolate an effect of chat length. No fresh confirmation or claim about which strategy generalizes.

## What it cost

The private WebGPU run on Jupiter used one resident model and the earlier staged expert layout. It began with the teaching examples already available. The original [collection and learning run](../CACHE.md) spent 1,075.44 seconds on the first 320 interactions including updates. A pace estimate for this separate serving run cannot replace that cost.

| Observed item | Cost |
| --- | ---: |
| Model start / original chat | 47.10 / 92.36 s |
| Job setup, included in first uses | 454.88 s for 14,529 input tokens |
| First request per job, including setup | 25.13 s median, 496.90 s total for 20 |
| Next seven per job | 2.108 s median, 2.433 s p95, 301.03 s total for 140 |
| History load within a request | 24.43 ms median |
| Original 160 / extra 20 repeats | 797.93 / 43.35 s |
| Restore and check original thread | 3.01 s |
| Whole worker with all checks | 993.38 s |
| One chat and 20 job snapshots including token arrays | 3,203,174,884 B |
| Peak tracked device / sampled process RSS | 13.51 / 11.96 GB |

The last original request overlapped provider activity. Its time stays in the totals. Host and device allocations may overlap. The [shared branch](../branch/RESULT.md) held the same examples in 2.98 GB. The [direct expert](../resident/RESULT.md) implementation used more device memory. Neither the cost of a cold start nor a comparison between different expert placements measures the intrinsic cost of an isolated decision.

## Recheck

From the parent study directory with the original [development key](../rebuild_open.py), tokenizer, [cache worker](../PLAN.md) and [branch worker](../branch/PLAN.md), choose empty destinations.

```sh
shasum -a 256 -c -s notes/ISOLATED.sha256
python3 -B notes/serve.py isolated "$CACHE" "$SHARED" "$TOKENIZER" small all
cmp small/transfer.sha256 notes/own01.sha256
cmp all/transfer.sha256 notes/own02.sha256
python3 -B records.py open notes/own-practice.zip test-a
python3 -B records.py open notes/own-full.zip test-b
python3 -B notes/check_serve.py test-a small/inputs.json notes/own01.sha256 check-a.json
python3 -B notes/check_serve.py test-b all/inputs.json notes/own02.sha256 check-b.json --truth "$TRUTH" --queues receipts/queues
cmp check-a.json test-a/audit.json
cmp check-b.json test-b/audit.json
```
