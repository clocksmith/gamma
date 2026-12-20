# WGSL repair did not pass the quality gate

**Thinking Inkling with a short page of general WGSL notes repaired 18 of 24 development tasks. Without notes it repaired 15 at thinking level 0.9 and 15 at 0.2. The frozen rule needed at least four uncut misses in the best arm, and there were two. WGSL repair does not go forward as a quality specialty on these tasks.**

[Plan](PLAN.md) · [Locked outputs](OUTPUTS-2.sha256) · [Grades](evidence/grade-2.json) · Self-Transform stays at Rung 2.

| Arm | Solved | Compiled | Misses, uncut | Misses, cut | Thoughts closed | Thinking tokens | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.9 with notes | **18** | 20 | 2 | 4 | 12 | 47,462 | 6,953 |
| 0.9 | 15 | 16 | 0 | 9 | 5 | 60,177 | 7,924 |
| 0.2 | 15 | 17 | 8 | 1 | 22 | 25,713 | 3,914 |

The two arms without notes tie at 15. At level 0.2 the gate's numbers would be met, but it is not the best arm. At 0.9 every miss followed a cut thought. The rule reads the best arm, so the tie does not change the verdict.

The [first run](OUTPUTS-1.sha256), limited to 1,024 positions, solved [9](evidence/grade-1.json).

## Two of the tasks were wrong

Grading exposed two defects in tasks I wrote.

- `pack_rgba`: the inputs held exact .5 ties, which WGSL's `round` and my reference break differently. All three arms gave a valid answer.
- `rotate_left`: the broken code declared `s` as `i32` and the request said to keep the types, but the grader called it with `u32`. Two arms were marked wrong for keeping it.

With both corrected ([script](regrade.mjs), [output](evidence/regrade-2.txt)) the arms solve 20, 16 and 17. This count was made after grading. It points the same way: four misses are left in the best arm, two of them cut.

## What is left

The room is in cost. The cheapest thinking arm spent 1,071 thinking tokens and 163 seconds a request to write about 99 tokens of answer. Misses repeat a few facts the model does not hold: `bitCount` for `countOneBits` in all three arms, and 64-bit types, `cross` on `vec2`, assigning to a swizzle or a parameter without the notes.

These tasks were written by the session that will build the transformation. Nothing here is blind.

## Without a thought

Skipping the thought, Inkling repaired **6 of 24**, and **10 with the notes** ([plan](DIRECT.md), [locked outputs](OUTPUTS-3.sha256), [grades](evidence/grade-3.json)). The limit for trying a fit was 11, so a prepared edit for direct answers is worth building.

| Arm | Solved | Compiled | Thinking tokens | Seconds |
| --- | ---: | ---: | ---: | ---: |
| 0.2, no thought | 6 | 11 | 0 | 465 |
| 0.2, no thought, with notes | 10 | 18 | 0 | 777 |
| 0.2, thinking (above) | 15 | 17 | 25,713 | 3,914 |

With the [two faulty tasks corrected](evidence/regrade-3.txt) the direct arms solve 7 and 11, which is the limit itself. The other jobs on the machine differed between runs, so compare tokens before seconds.

No answer was cut. Of the 18 misses without notes, 13 did not compile. An edit has to beat the notes at their cost and come close to thinking.

## Repair examples for fitting

[`repairs/`](repairs/) holds 299 broken versions of 90 correct helpers ([bank](repairs/bank.mjs), [breaker](repairs/break.mjs), [pairs](repairs/fit.jsonl)). None of the helpers is among the 24 tasks. The same session wrote the helpers and the tasks, and chose the kinds of damage after seeing Inkling's mistakes on the tasks. Scores on these 24 tasks are therefore development scores. A win needs new tasks from a separate author.

## A LoRA trained on them

It [repaired 8 of 24 without a thought and kept 13 of 15 facts](lora/RESULT.md), short of the 14 and 14 it needed. It learned syntax, not logic.

## Is there anything left to learn?

Yes. On [48 new tasks from a separate author](sealed/RESULT.md), mostly logic faults, thinking repaired 44 and answering at once 27.
