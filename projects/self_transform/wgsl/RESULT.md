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
