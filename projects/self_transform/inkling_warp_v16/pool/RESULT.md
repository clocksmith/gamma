# Learning a correction across jobs helped twice

**Sharing feedback improved two of 160 requests on balance over private readers. Nine of 20 job removals changed at least one answer for a surviving job.** Keep the jobs independent by default. The small development gain does not establish the stronger claim in [the study intent](../../INTENT.md).

[Plan](PLAN.md) · [All votes](votes.json) · [Scoring](grade.json) · [Removal tests](verify.json) · [Host costs](cost.json)

## What the model learned

The same physical model on Jupiter answered 480 requests. Its first decision remained part of its second question. A host replay adjusted the two recommendations after those original responses. The learner received the first 320 answers from the owner only after predicting each item. The final 160 received no further feedback.

| Source of the correction | Before feedback /320 | Later /160 | All /480 | First later /160 | Second later /160 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Every demonstration without correction | 243 | 128 | 371 | 136 | 151 |
| Separate for each job | 241 | 132 | 373 | 136 | 155 |
| Confidence only, partly shared | 234 | 128 | 362 | 133 | 154 |
| One common correction | 242 | 133 | 375 | 139 | 154 |
| Half shared, half private | 241 | 134 | 375 | 138 | 155 |

Half sharing fixed three and spoiled one of the private readers' later requests. Two jobs improved, 17 tied and one declined. Compared with keeping every demonstration alone it fixed seven and spoiled one. Counting learning as well, a fully shared correction reached exactly the same 375 as half sharing. The common method already deserves consideration wherever sharing is appropriate.

The half-shared result exceeds [plain Inkling](../PLAIN.md) by 33 requests, [application code](../RULES-RESULT.md) by 24, [four retrieved examples](../RETRIEVE.md) by 14 and [Qwen 35B with examples](../giant/RESULT.md) by 18. It trails the [exploratory rules combination](../consult/FALLBACK.md) by seven. That combination used outcomes to compare ten confidence cutoffs. These are familiar development cases and the methods had different costs.

## Removing a job

Across 20 separate removals, ten of 3,040 surviving requests changed a decision. The denominator repeats the same items under different removals. Restoring the job files in order recovered the original inputs to both readers exactly. All 320 final binary scores reappeared identically. A separate computation in reverse order using Cholesky solves agreed on every decision with maximum absolute difference below 1.7e-14. This measures the correction stage. It cannot undo visible text or remove information from a conversation.

## Cost and reconstruction

The [recorded source](../resident/RESULT.md) took 1,009.36 seconds with controls and verification, including original private corrections. It still needs the demonstration histories. The 40 private files take 297,600 bytes in total. The common reader reuses them. Reconstructing the feature data from local observations took 0.57 seconds. All four replay paths together used 1.446 seconds of timed host processing (0.684 on the first 320 decisions and 0.762 on the last 160). The additional check took 1.056 seconds. The parsed vectors used 2,293,760 bytes. Named intermediate arrays peaked at 3,727,424 bytes and the Python replay process at 45,334,528 bytes of RSS on macOS. Neither replay speed nor this accounting represents a deployed latency comparison.

To verify the counts with just the [open development key](../rebuild_open.py), use the parent directory and fresh destinations.

```sh
shasum -a 256 -c -s pool/RESULT.sha256
python3 -B pool/test.py
python3 -B pool/grade.py pool/votes.json "$TRUTH" recount.json
cmp recount.json pool/grade.json
```

Full numerical replication needs the pinned local observations from the original physical run. The private projection step verified the original file checksum at every update. Two separate host runs produced identical full score and vote files. Keep raw vectors and corrections local.

```sh
node pool/observe.mjs "$RUN" "$DIRECT/inputs.json" derived.json
python3 -B pool/predict.py derived.json trace.json costs.json
python3 -B pool/check.py derived.json trace.json check.json
```
