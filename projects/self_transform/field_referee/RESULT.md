# A correct field choice still needs a correct continuation

**Ordinary lookup solved 41 of 64 open calls. Even a perfect referee on the best preselected 16 requests could reach only 44. The cutoff was 45, so we stopped before running the larger model.** This is a development result. Self-Transform stays at Rung 2.

The [plan](PLAN.md) allowed one intervention per request. Inkling chose the action. We changed either its first field name or the choice to end or add a named field after its first value. Inkling then wrote all remaining values and fields. We graded the complete ordered call. No tool executed. The same four retrieved examples and copy grammar applied throughout.

## What could actually change

| Method | Exact calls /64 | Interpretation |
| --- | ---: | --- |
| Inkling with retrieved examples | 37 | Observed generation |
| Same output with [literal lookup](../inkling_warp_v15/LOOKUP.md) | 41 | Four repairs and no new errors |
| Extra per-action rules with lookup | 38 to 40 | Observed alternatives in replay |
| Perfect choice on the strongest frozen lists with lookup | 44 | Upper bound including permission to decline |
| Perfect request, position and choice with lookup | 49 | Retrospective ceiling, unavailable at inference |

Inkling got 58 actions right. Among the 21 incorrect raw calls with the right action, the first disagreement concerned the first field name in 12, the first value alone in three, and the second field or stopping in six. The correct first name was available for ten of the twelve. Choosing it led to six complete repairs. At the next decision, four of six were repairable, including both missing fields and the unnecessary extra field. These counts are for raw generation.

After literal lookup, six errors could be fixed at the first decision and three at the next. One was common to both. Of 23 errors, eight could be fixed somewhere, six already had the wrong action, and nine more survived every single intervention. Limiting the referee to two proposed alternatives left five distinct recoverable errors. The highest whole-span score always selected the same name or end marker as greedy generation.

## Why more compute was unwarranted

Three frozen selections tied at 44 after lookup. The simplest picked the 16 smallest first-token margins. Eight calls were already correct, two had the wrong action and only three could be rescued. Even with perfect decisions and no regressions it fell short. All three rescues were available in the top two.

Adding disagreement between recurrent passes to the confidence rule changed the maximum from 43 to 44 at the first decision, 43 to 42 at the next and 44 to 43 when choosing between positions. It gave no consistent advantage. These signals use projections of internal states and retrospective batch ranks. No online trigger or larger-model quality was measured.

The [separate action records](HISTORY.md) used three or six earlier examples for each of 32 actions. The files totaled 2,432 or 2,624 bytes beyond the retrieval system. All four rules made zero repairs. Each spoiled one to three calls after lookup. Removing and replacing records preserved other actions in the host test. This was a lookup in memory, with no weight changes.

## Evidence and costs

See the [full counts](TABLE.md), [deidentified observations](observations.json), [timing records](costs.json) and [verification procedure](CHECKS.md).

One physical AMD WebGPU worker tested 2,432 first choices and 1,318 subsequent choices. On 31 requests the only legal subsequent choice was to finish. All 128 unchanged selections reproduced the original output tokens, terminal logit row and active history digest. First-choice replays also checked every generated row after the fork. The maximum final projection error was 0.000039 logit, below the 0.10 limit. The 15,670,444,032-byte expert bank matched its starting digest after the run.

| Development worker phase | Seconds |
| --- | ---: |
| Startup through pipeline, including initial bank check | 48.74 |
| Instrumented original calls | 445.71 |
| First-choice branches including restores | 4,009.71 |
| Next-choice branches including restores | 1,746.58 |
| Remaining panel work including snapshots and checks | 69.14 |
| Final work including second bank check | 6.55 |
| Total from unrounded durations | 6,326.43 |

The separate scorer reconstructed the selection lists and reproduced both sets of per-branch grades byte for byte. This is an independent recount of one recording, with no second hardware run.

Peak tracked GPU buffers reached 21,235,000,656 bytes, including up to 122,683,392 bytes for coexisting history snapshots. GPU activity from the existing service was detected in eight panels. The measured exhaustive search includes readbacks and forced continuations. It cannot price live referral, teacher inference, cancellation or model switching. Two failed practice attempts are recorded separately. The first exposed a projection indexing bug. The second was stopped after a test exposed an invalid assertion on stopping. The corrected practice run checked all 77 continuations in 162.25 seconds before development started.

## Regime audit

Use the ordinary lookup as the reference for this task. Do not add a field referee or learn a standing rule from a few repetitions of a field name on this evidence. The remaining question is whether Inkling can predict **when applying a correction will fix the whole result** before it saves a lesson. This screen used familiar development requests in six domains. The 32 actions are not 32 independent jobs. The gap between 41 correct and the retrospective limit of 49 left room to improve selection. Expanding a skill file cannot raise that limit while the same continuations are fixed. No weights were trained, and the screen cannot settle learning, composition or transfer across twenty new jobs. No existing blind reserve was accessed.

From this directory, use [the verification commands](CHECKS.md) and the following two checks.

```sh
shasum -a 256 -c RESULT.sha256
python3 -B table.py observations.json | cmp - TABLE.md
```

The [cost extraction script](costs.py) takes the result directory of each practice attempt in order followed by the development result directory. Times on failed attempts are lower bounds from their first to last logged event. The [private trace digests](RECORDS.sha256) identify the retained source bundles, event logs, frozen selections and original scores without including request text.
