# Learning to call less often still lost to staying local

**The local fallback got 141 of 160 requests right. Carrying a learned consultation strategy across jobs got 140 with six simulated calls. None of the six returned a correct answer that the local fallback had missed.** The strategy declined two replies and spoiled one correct answer. It missed the [frozen screen](PLAN.md). Retire this strategy on these cases. Self-Transform stays at Rung 2.

This CPU study used recorded Inkling and Qwen answers on the same 20 open jobs as the [local pilot](../local_selection/RESULT.md). Only the decision policy ran anew. No model or mesh call was made. Each job had 16 confirmed examples. The simulation presented the eight later requests in four successive groups of five jobs, allowing one consultation per batch of five requests. After each adoption decision the simulated owner verified that call, including rejected replies. That extra feedback was unavailable in the original recording.

## Asking and accepting had different effects

| How to choose a request | How to use the reply | Calls | Declined | Possible repairs | Repaired | Spoiled | Correct /160 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Stay local | Use Inkling with local rules | 0 | 0 | 0 | 0 | 0 | 141 |
| Lowest confidence | Always accept | 32 | 0 | 1 | 1 | 16 | 126 |
| Lowest confidence | Learn to accept | 32 | 28 | 1 | 0 | 1 | 140 |
| Calibrated risk | Always accept | 32 | 0 | 1 | 1 | 16 | 126 |
| Calibrated risk | Learn to accept | 32 | 28 | 1 | 0 | 1 | 140 |
| Recurrent disagreement | Always accept | 32 | 0 | 2 | 2 | 7 | 136 |
| Recurrent disagreement | Learn to accept | 32 | 18 | 2 | 1 | 1 | 141 |
| Frozen strategy | Always accept | 28 | 0 | 1 | 1 | 16 | 126 |
| Reset between groups | Learn to accept | 8 | 1 | 0 | 0 | 4 | 137 |
| Carry across groups | Learn to accept | 6 | 2 | 0 | 0 | 1 | 140 |

A repair requires the whole two-part reply to become correct. Even with perfect adoption, the confidence router could gain only one request on its list. Of 19 local misses across the full panel, Qwen with the same examples could repair six. The carry policy reached none of those six. Better post-call judgment alone cannot fix that failure.

## Did the strategy transfer?

| Strategy | Correct in groups 2-4 /120 | Calls in groups 1, 2, 3, 4 | Total input tokens | Recorded request seconds |
| --- | ---: | --- | ---: | ---: |
| Local | 107 | 0, 0, 0, 0 | 0 | 0 |
| Frozen | 95 | 7, 8, 5, 8 | 105,352 | 26.89 |
| Reset | 104 | 4, 2, 1, 1 | 30,006 | 7.59 |
| Carry | 107 | 4, 1, 0, 1 | 22,506 | 5.75 |

Carry avoided three losses relative to reset in the last three groups. It also used two calls there to tie local accuracy. It learned to avoid some costly mistakes without gaining a correct answer over staying local. Group difficulty varied. Local scores were 34, 32, 37 and 38 of 40. Fewer calls here cannot establish increasing independence at matched difficulty or recursive improvement.

Each call also requires one owner review in this simulation. The seconds sum the selected requests from [Qwen's original run](../inkling_warp_v16/giant/RESULT.md). Cache order, switching, mesh latency, disclosure, credit charges and review time were not measured for a live combined system. The 32-call routes consumed 120,342 to 120,356 input tokens and 30.70 to 30.82 recorded seconds. The local reference itself requires [rule preparation](../inkling_warp_v16/RULES-RESULT.md) (1,145.67 seconds). No total cost advantage follows.

## Which signal actually warned about errors?

At the same 55-request review budget, original confidence caught 28 of 32 Inkling errors, the fitted risk score caught 27 and pass disagreement caught 10. After applying the local rules those same lists caught 15, 14 and 6 of 19 remaining errors. These rankings use the whole batch. The consultation policies above only saw their current batch and the outcomes of their own earlier calls.

The [projection](project.py) used the recorded states at visits 18, 30 and 42. It verified 500 row hashes, reproduced all 1,000 final binary choices including repeats and measured a maximum final logit discrepancy of 0.0000314 against a 0.002 limit. The earlier projections are diagnostics. They do not establish what an independently trained decision head could do.

## Which history worked with the same local rule?

| History | Inkling | With rules | Repairs | Losses | Stored history | Recorded worker |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [All feedback](../inkling_warp_v16/resident/RESULT.md) | 128 | 141 | 17 | 4 | 2.98 GB | 1,009.36 s |
| [Errors and new answers](../inkling_warp_v16/surprise/RESULT.md) | 129 | 133 | 14 | 10 | 1.53 GB | 893.74 s |
| [Retrieve four](../inkling_warp_v16/RETRIEVE.md) | 120 | 133 | 18 | 5 | 0.54 GB | 4,036.89 s |

Selective history led by one before fallback and trailed by eight after it. Evaluate storage decisions together with the downstream policy. The earlier workers used different layouts, particularly retrieval. The costs describe those recordings. Removing a job's contributions from the strategy reproduced a rebuild on the surviving logged calls exactly. That check holds later choices fixed. It does not prove live conversation recovery or remove the influence of earlier calls on later selection.

## Reproduction

The [plan and inputs](INPUTS.sha256) were pinned at `4bb315a36`. A separate scorer reconstructed the projections and reproduced all nine policies' totals, group counts and warning counts from the original records. The [report](report.json) contains per-job differences, calls and costs. [Traces](traces.json) preserve the available local choices and every consultation. The host used Python 3.13.2 and NumPy 2.2.3. Two CPU runs took 64 and 67 ms for the combined replay including input checks. The [derived disagreements](disagreement.json) suffice for public replay.

```sh
shasum -a 256 -c -s INPUTS.sha256
shasum -a 256 -c -s RESULT.sha256
python3 -B -m unittest -v test_replay
work=$(mktemp -d)
python3 -B replay.py "$work/run"
cmp report.json "$work/run/report.json"
cmp traces.json "$work/run/traces.json"
```

With the retained open cache recording and provisioned two-row head, run
`python3 -B project.py "$SAMPLES" "$HEAD_ROWS" "$work/disagreement.json"` and compare against the published JSON. Model parameters and raw states are excluded. The original pass extraction and the projection are separate from live serving. No blind reserve was used.
