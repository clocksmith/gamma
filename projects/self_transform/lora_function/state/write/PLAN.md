North-star link: G4 replaces a working LoRA with a compact change written into Inkling's stored weights. [#3 is now a teacher](../RESULT.md). This finds how small a file cut from it can be before it loses #3's answers or its saving, so that only one file goes to a fresh test.
Headroom check: on these 60 questions #3 got 60 right in 14,463 decode steps. Stock got 59 in 25,823, `stock-brief` 58 in 24,255 and `stock-0.05` 60 in 24,167. A file has 9,704 steps of room between #3 and the cheapest rival.

# How small can a file cut from #3 be?

**Frozen 2026-12-22, before any file cut from #3 answered a question.** This is a development test. Its questions are open: the builder has read their key and has seen how stock, the rivals and #3 answered them. It chooses a file and claims nothing.

**Files.** [compact.py](../../compact.py) cut #3's whole change, 120 matrices and 15,471,984 bytes, at four sizes with 4-bit codes. No question was used to make them.

| File | Bytes | Matrices | Directions | Share of the squared change left out | SHA-256 |
| --- | ---: | ---: | ---: | ---: | --- |
| `k512b4` | 524,160 | 114 | 242 | 25.9% | `a59dee0a…` |
| `k1024b4` | 1,047,684 | 120 | 487 | 16.1% | `745348ed…` |
| `k2048b4` | 2,095,840 | 120 | 990 | 7.2% | `4e10f7b6…` |
| `full4` | 3,867,112 | 120 | 1,920 | 2.2% | `abc54cfd…` |

The share left out chooses nothing. Swift's file left out 13.7% and [lost most of its saving on these questions](../../swift/fresh/RESULT.md). `full4` keeps every direction, so if only it holds, the cut costs the skill, and if it fails too, the 4-bit codes or the write-in do.

**Questions.** The first 60 of [stage 2's 120](../PLAN.md): 10 whole sets, asked in the same five batches of 12, with the same prompt, level 0.1, window and answer cap. So each reply pairs with the locked replies of stock, #3 and both rivals.

**The run.** [write.py](write.py) asks the first batch again of stock and of #3. Both must give their locked replies: the same answer, ending, steps and thought. Then each file, smallest first, is written into the stored float32 weights for a batch, answers, and is taken out.

**A file holds only if all of these do:**

1. **Right:** all 60 right. #3 got all 60 right, so this is as right as #3 and at least as right as stock. An answer that differs from #3's locked answer is wrong, so the worker needs no key.
2. **Thinks:** a thought opened on all 60 and none was cut off, as with #3.
3. **Fewer steps:** fewer than stock, `stock-brief` and `stock-0.05`, each with the middle 95% of the mean gap a question below zero, over 10,000 resamples of the 10 sets.

**Stop rules.** A file stops at its first miss of 1 or 2. It also stops once its steps so far, plus one for each question left, reach the cheapest rival's 24,167. **The first file that holds is chosen and ends the run.** Larger files are not asked, since no result of theirs could change the choice. A stopped file's receipt has another name, so its partial answers never look like a finished arm.

**Undo.** After each batch, every matrix the file names must hold its bits from before. After each file, one hash over all 120 attention matrices must match the one taken at the start. Otherwise the run stops and nothing counts.

**Read apart** by [read.py](read.py), with the key and the author's own scorer. It must reach the same choice as the worker, or the run does not count. It also reports each file's share of #3's saving, its step gap to #3 with an interval, and the seconds, with writing in and taking out counted. The seconds decide nothing here, since the arms did not take turns.

**Outcomes.**

- **A file holds:** it goes to a [staged screen](../../SCREEN.md) of stock, #3 and the file on a new private draw, in its own plan. [screen_bins.py](../../screen_bins.py) cannot run #3 beside a file yet, so it and its reader are extended and tested first.
- **None holds:** no draw is spent. The next step is another cut of #3, such as the [fit on recorded inputs](../../swift/fit/PLAN.md).

**Limits.** A file chosen for being the smallest that holds on 60 questions may do worse on new ones, so its share of #3's saving is reported beside the choice. The file is #3's own change, coded smaller: it is not a new function, and it needs #3 to be made.

**Reviewed before the run.** Both reviewers approved the size test on open questions for development only. One asked for smallest first, a stop at the first verified error or when the rivals can no longer be beaten, all three intervals, and no larger files once one holds. The other asked for the first-batch replay, the thought checks, the gap to #3 and `full4` as the last resort.

**Runs.** WRITE.sha256 pins the runner, the worker files, the requests, the locked answers, #3 and the four files. The launcher checks the pins and waits for more than 64,000,000 kB of free memory.
