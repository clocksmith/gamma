# On new questions the 524 KB file matches #3 but gets one fewer right than stock, so it does not pass

**`k512b4` stops at stage 1, by the reading [fixed before any answer was read](PLAN.md).** It got 118 of 120 right. #3, the LoRA it was cut from, also got 118. Stock got 119, and the plan asks for at least as many as stock. The other stage 1 checks hold. The nearby questions and the simpler settings were not run, since a stop ends the test. No replacement is claimed, and G4 is not met.

**It kept almost all of the saving.** It took 42% fewer decode steps than stock and 37% fewer seconds, with writing in and taking out counted. That is 95.0% of the steps #3 saves.

[Locked answers](OUTPUTS.sha256), pushed before the key was opened · [Reading](evidence/screen-read.json) · [Reader](read.py)

| 120 new bin questions, one process | `stock-0.1` | #3 | `k512b4` |
| --- | ---: | ---: | ---: |
| Right | 119 | 118 | 118 |
| Gained, lost against stock | | 1, 2 | 1, 2 |
| Decode steps | 50,494 | 28,340 | 29,455 |
| Middle 95% of the step gap a question, against stock | | −227.9 to −144.0 | −219.6 to −135.1 |
| Serving seconds, switching counted | 6,371.6 | 3,758.7 | 4,000.9 |
| of which switching | 0 | 1.8 | 55.2 |
| Thoughts opened, cut off | 120, 4 | 120, 0 | 120, 0 |

| Check | Result | |
| --- | --- | --- |
| 1. As right as #3 | 118 against 118 | holds |
| 1. As right as stock | 118 against 119 | **fails by one** |
| 2. Fewer steps than stock | 21,039 fewer, the whole interval below zero | holds |
| 3. Fewer seconds than stock | 2,370.8 fewer | holds |
| 4. #3 still helps here | 1 fewer right, 22,154 fewer steps | holds |
| 5. Beats the rivals | not run | |
| 6. Nearby | not run | |

**The run counts.** `read.py check` held it to the plan before the key was opened. After each batch every matrix the file names held its bits from before, and one hash over all 120 attention matrices matched at the start and the end, so the undo is exact.

**The misses.** Four questions account for all five:

| Question | Stock | #3 | `k512b4` |
| --- | --- | --- | --- |
| set 12, 1 step matters | wrong | right | right |
| set 12, 8 steps matter | right | wrong | wrong |
| set 14, 10 steps matter | right | wrong | right |
| set 19, 10 steps matter | right | right | wrong |

On set 12 with 8 steps, the file and #3 gave the same wrong answer in the same number of steps, so that miss came with #3. The miss on set 19 is the file's own. It thought for 793 tokens there, and #3 for 479.

**Against #3.** The file gained one and lost one. It took 1,115 more steps, from 3.8 to 17.8 a question, so the cost of the cut is small but real. It gave #3's answer on 118 of the 120.

**When the saving repays the edit.** Writing in and taking out took 5.5 s a batch. A question saves 20.2 s before that is counted, so one edit is repaid within the first question.

**By how many of the 12 steps matter,** right answers and decode steps, with 20 questions in each row:

| Steps that matter | Stock | #3 | `k512b4` |
| ---: | ---: | ---: | ---: |
| 1 | 19, 9,194 | 20, 4,817 | 20, 5,047 |
| 2 | 20, 9,010 | 20, 4,754 | 20, 4,864 |
| 4 | 20, 8,731 | 20, 4,681 | 20, 4,796 |
| 6 | 20, 7,686 | 20, 4,706 | 20, 4,787 |
| 8 | 20, 7,948 | 19, 4,629 | 19, 4,823 |
| 10 | 20, 7,925 | 19, 4,753 | 19, 5,138 |

**What it means.** The [goal](../../../README.md#project-goals)'s own test, at least as many right as the LoRA, holds here. The owner's bar also asks for a match with stock, and that is what failed. One answer in 120 does not show that the file is worse than stock, and it does not show that it is as good. On the [last draw](../RESULT.md) #3 got 120 and stock 119, so over both draws they are level at 238 of 240. The plan said before the run that a file as good as stock would often fail this check by chance. The rule stays as it was fixed, and this result is a miss.

**A larger file is not the obvious repair.** The plan sends the file back for a larger cut if it does not match #3. It did match #3, and a perfect copy of #3 would also have failed here.

**What it does not show.** Nearby abilities and the two simpler settings, since stage 2 does not run after a stop. Sampling, other wordings and other skills. The file is #3's own change, coded smaller: it is not a new function, and it needs #3 to be made.

**Next.** These questions are now open and are not used as unseen again. Two tests go on, because each decides whether another blind test is worth running, and with which file:

- [Do solved questions in the prompt already give the skill?](../examples/PLAN.md) Its choice of styles runs on questions that were already open. If stock with examples saves as much, this skill cannot carry G4's first result. **Added later on 2026-12-23:** on those questions examples gave [89% of the file's saving](../examples/RESULT.md).
- [Is this file better than #3 cut the ordinary way to its size?](../even/PLAN.md) It was to run only after a pass. It now runs anyway, as that plan's dated change says. **Added later on 2026-12-23:** [no, they tie](../even/RESULT.md), and the ordinary cut is smaller.

A new blind test needs its own plan and a new draw. It must also say beforehand what "as right as stock" means when both are near 99%, where a strict count is close to a coin toss.
