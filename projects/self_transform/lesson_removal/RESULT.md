# Keeping only mistakes cost 22 correct answers

**On 160 later requests, Inkling's plain reader got 104 right with all 320 lessons and 82 with only the 97 corrections. Removing each lesson separately matched rebuilding from the other 15, and all 320 restorations recovered the original file bytes.**

The [frozen test](PLAN.md) concerns the two advisory files per job in the [plain reader](../inkling_warp_v16/PLAIN.md). Its advice never entered the next model input. That let us change what the reader remembered while keeping the model observations fixed. This was an open CPU replay on 20 familiar jobs. Self-Transform stays at Rung 2.

## Keeping feedback

A correction means the original model missed one or both decisions. A confirmation means both were right. Each method still needed a verified answer on every teaching turn to tell the two apart. A later request counted only if both decisions were correct.

| Lessons kept | Count | File bytes | Correct /160 | Fixed vs. plain | Spoiled vs. plain |
| --- | ---: | ---: | ---: | ---: | ---: |
| None | 0 | 5,760 | 101 | 0 | 0 |
| All | 320 | 1,239,680 | 104 | 12 | 9 |
| Corrections | 97 | 379,792 | 82 | 20 | 39 |
| Confirmations | 223 | 865,648 | 106 | 9 | 4 |

Keeping corrections alone fixed 13 and spoiled 35 relative to keeping everything. It failed the retention test. Keeping confirmations alone fixed ten and spoiled eight relative to keeping everything. The two groups differ in size and content. The comparison cannot isolate the effect of type at a fixed lesson count.

Showing Inkling [four retrieved examples](../inkling_warp_v16/RETRIEVE.md) got 120 right. Showing it [the full example history](../inkling_warp_v16/CACHE.md) got 128. Those methods changed the model input. Their scores remain ahead of all four controls here. This result gives no reason to discard user corrections from an example history.

## Removing one lesson

For each lesson, compare all 16 lessons for that job with the other 15 on the same eight requests. A positive effect means including the lesson increased the number correct. A neutral effect can hide offsetting changes.

| Included lesson | Improved | Tied | Hurt | No answer changed |
| --- | ---: | ---: | ---: | ---: |
| Correction | 10 | 73 | 14 | 68 |
| Confirmation | 4 | 204 | 15 | 191 |
| Total | 14 | 277 | 29 | 259 |

Only 61 lessons changed any later answer. Their 73 changes touched just 24 distinct requests. For example, removing any of ten different lessons fixed the same request, `j01-18`. Counting those as ten available repairs would overstate the gain. Each result is conditional on the other 15 lessons. Joint removal can behave differently. The [report](report.json) lists the affected requests for each influential lesson.

## What was reversible

The [paired edit](lesson.mjs) validates the two files against their expected model, job, role, field, size and digests. It removes the same teaching position on both sides and recomputes the checksums. A temporary ticket carries the two original records, their position and the before and after digests. Restoration checks that the target still matches. The ticket retains the lesson until discarded. Undo here does not establish secure erasure.

The [replay](replay.mjs) checked all 500 observation hashes, the original 40 file digests and the recorded predictions. For each of 320 removals it rebuilt both files from the remaining observations with the [unchanged operator](../inkling_warp_v16/memory.mjs), compared bytes, reversed the edit and checked that the source catalog stayed intact. The tests covered nested removals, malformed inputs and stale tickets. No live chat, weights or serving process changed. Conversation recovery and unrelated abilities in a running assistant remain separate tests.

The [first run](timing.json) took 14.19 seconds including 0.096 seconds of input verification. Across 320 trials, paired removal took 0.117 seconds, restoration 0.117 seconds and rebuilding from the 15 surviving observations 5.77 seconds. Peak process RSS was 199,328 KiB. A ticket holds 3,856 bytes of lesson payload plus metadata. The file counts include empty headers and checksums, excluding temporary tickets, observations and model memory. The original plain worker took 1,535.48 seconds and saved 55,296,000 bytes of observations. These costs do not measure live serving or user review time.

## Reproduction

[Inputs](INPUTS.sha256), both implementations and grading were [frozen](FREEZE.sha256) at `66b211625`. Two Node 22.20.0 runs produced identical [choices](predictions.json) and reports. A separate scorer used Python 3.13.2 and NumPy 2.2.3 to rebuild all 3,200 pairs from the retained observations. The prediction digest and counts matched. All three executions used the same model recording.

Recount from the public choices with the standard library and Node.

```sh
shasum -a 256 -c -s INPUTS.sha256
shasum -a 256 -c -s FREEZE.sha256
shasum -a 256 -c -s RESULT.sha256
node --test test.mjs
python3 -B -S grade.py predictions.json | cmp - report.json
```

Full numerical replay requires the original plain observation folder with `samples.f32` and `catalog/`. Raw states, lesson files and tickets stay outside the repository. With that folder available locally as `PLAIN`, run the following commands.

```sh
work=$(mktemp -d)
node replay.mjs "$PLAIN" "$work/run"
cmp predictions.json "$work/run/predictions.json"
python3 -B independent.py "$PLAIN/samples.f32"
```
