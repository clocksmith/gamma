# The WGSL LoRA fixes syntax, not logic, and does not qualify

**The chosen LoRA repaired 8 of 24 development tasks without notes and kept 13 of 15 facts. The [frozen rule](PLAN.md) needed 14 of each. It does not become the source specialist.**

[Locked outputs](../OUTPUTS-4.sha256) · [Grades](../evidence/grade-4.json) · [Training log](../evidence/lora-train.jsonl)

| Arm, no thinking | Solved | Compiled | Repaired against stock | Lost against stock |
| --- | ---: | ---: | --- | --- |
| Stock | 6 | 11 | – | – |
| Stock with notes | 10 | 18 | – | – |
| **LoRA** | **8** | 16 | `coord3`, `sign_extend`, `to_linear` | `morton2` |
| LoRA with notes | 11 | 21 | `float_exp`, `in_triangle`, `sign_extend`, `to_linear` | `add_sat`, `half_round`, `wrap_index` |

With the [two faulty tasks corrected](../evidence/regrade-4.txt) the LoRA solves 10 without notes and 12 with them, against 7 and 11 for stock. That changes nothing: both miss 14, and thinking solved 15.

- **Choice of checkpoint.** Update 132 of 133 had the lowest held-out loss, 0.0093 against 0.0766 before training. Update 33 kept 14 facts but had a higher loss. It was not scored.
- **Loss was a poor guide.** Stock already predicted 1,577 of 1,603 held-out tokens and the LoRA 1,599, because most of a repair copies code that was right.
- **Cost.** The adapter file is 9.3 MB. Training took about two hours on CPU. Answers took as many tokens as stock's.

## Why it stopped at syntax

Compiling rose from 11 to 16, solving only from 6 to 8. Eight of the 16 misses compile and give wrong numbers on some inputs. `ceil_div` overflows for large values, `half_round` uses `round`, which sends ties to the even number instead of away from zero, and `second_max` starts both running values at the same element.

The examples did not teach that. Of the 299, 247 are repaired by changing one line, and 212 do not compile as given. The tasks need more: the LoRA itself changed two or more lines in 17 of 24. This fits the results, but no run has tested it.

## Audit before a third WGSL run

The [quality gate](../RESULT.md) missed and now this LoRA has missed, so no third run starts until these are settled.

- **Room.** Thinking solves 15 and the LoRA 8, so there is room on cost. With notes, thinking solves 18, so there is little room on quality.
- **Examples.** A new set needs wrong algorithms and edge cases, not only damaged lines. Inkling's own correct thinking answers on new helpers are one source that needs no outside model.
- **Facts.** Training had no term protecting unrelated answers. A new run needs one.
- **Tasks.** These 24 have been graded in four runs and shaped the examples. The next score needs new ones, from a separate author.
