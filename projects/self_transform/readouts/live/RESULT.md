# Replaying the three routing policies with both models resident

**All 180 final answers and all 45 actual consultations matched the locked replay.** Each of the three policies handled the same 60 requests in about 204 seconds. Less than a second separated them. This one run establishes that the policies can make those decisions in the required order. It gives no clear speed winner.

[Protocol](PLAN.md) · [Recorded order](evidence/log.jsonl) · [Nine batches](evidence/batches.jsonl) · [Checked totals](evidence/audit.json) · [Main comparison](../RESULT.md)

## What was repeated

The worker received the first three rounds of the evaluation set as part of the original input file, plus the fitted parameters. It had no answer key, previous scores, replies or selected lists. It held one CPU Inkling 2 Mini and one local Qwen3.6 35B A3B Q4_0. The order of the three methods rotated each round. Each method recomputed 20 local answers, recorded the five selected IDs, then called Qwen only for those five through a private socket. All 45 calls completed, with zero cached input tokens. No paid credits or external service were involved.

All 180 local votes and score gaps, prompt hashes, token counts, selections and final votes matched. The fitted pass projections also matched on all 60 FC requests. The largest difference in selection priority was `1.53e-16`. Every returned binary probability and adoption decision matched. These are repeated observations of 60 distinct items, with no additional training or independent accuracy evidence.

| Method | Accepted / called | Changed answers | Tokens / bytes sent | Local s | Calls s | Total batch s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A · Confidence, accept all | 15 / 15 | 10 | 1,062 / 4,391 | 195.244 | 8.944 | 204.438 |
| F0 · Learn from final output | 15 / 15 | 2 | 1,018 / 4,367 | 194.870 | 8.507 | 203.622 |
| FC · Add tuned projections | 13 / 15 | 4 | 1,060 / 4,388 | 194.807 | 8.650 | 203.699 |

The local timer includes prompt construction and computation. Inside that timer, rendering and tokenization took 29.81, 24.71 and 22.43 ms respectively. The FC projections took 111.61 ms inside its local timer. The helper total charges both rejected FC calls in full. Predicting value, ranking and deciding whether to accept used 0.49, 1.72 and 2.50 ms respectively. The batch totals include these costs, permission checks and durable writes before calls. The batches took 67.33 to 68.42 seconds each. Decisions depend on a full round, so dividing by 20 would give throughput only.

## Full run costs

The [worker](evidence/ledger.json) took **700.81 seconds** including a 0.22 s build, 51.51 s checkpoint check and 649.07 s process. The process included 22.59 s of [startup](evidence/receipt.json), 611.77 s of serving, 1.08 s releasing both models and 12.41 s rechecking the helper. Startup included a 9.24 s verification of the helper and 7.04 and 6.30 s to load Qwen and Inkling. Combined sampled resident memory reached 41.147 GB. The sum of the observed process high-water marks was 41.156 GB. Samples can miss short peaks and the process totals can count shared pages twice.

Including the separate [teaching](../TEACHING.md) and [evaluation](../RESULT.md#what-the-computation-cost) workers brings physical worker time to 4,609.12 seconds. It includes 480 original helper calls and 45 more here. Authoring, grading and preparation are accounted separately in the parent study. Network latency, energy and user time were not measured. The two models use different CPU runtimes. The helper is local to the host.

Run `python3 -B verify.py` in the parent directory. The [verifier](verify_live.py) compares each event against the locked records and checks parent timers contain their components. For a new physical run see the [replay guide](../REPLAY.md#rebuilding-private-model-observations).
