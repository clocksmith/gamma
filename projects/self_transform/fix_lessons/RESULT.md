North-star link: [G3](../README.md#project-goals) needs lessons that help Inkling with later work it would otherwise get wrong.
Headroom check: this was the headroom check, on public bug fixes, before asking Inkling anything.

# Result: few earlier fixes were labelled as teaching a later one, so Inkling isn't tested on this

**2026-12-29. Two readers judged whether a public bug fix would teach a later one in the same file. Eight of 60 pairs had a "teaches" label for the last earlier qualifying fix. We credited one disputed duplicate too, so 9 counted toward the spending rule, which stopped at 10 or fewer. Inkling was never asked, and no code of the set was run.**

**The idea.** Inkling would repair real bugs from Git history, with short lessons from earlier repairs in its prompt. A test that fails before the repair and passes after it would mark the answer.

## The count

The source is the "filtered" part of [SWE-rebench](https://huggingface.co/datasets/nebius/SWE-rebench) (CC BY 4.0), public Python fixes that come with such tests. [The script](count.py) judges size from the change alone ([its output](count.txt)).

| Fixes | Count |
| --- | ---: |
| In the set | 6,542 |
| Small, in one place of one file | 1,123 |
| And an earlier one of these changed the same file | 211 |

**How many of the 1,123 are fair and can be run here is unknown.** Too few checked changes stopped [an earlier plan for lessons from code changes](../NOT_RUN.md#g3-choose-which-lessons-to-keep). These are also older than Inkling 2 Mini, which may have seen them in training.

## The reading

The host first looked at 20 pairs and saw about 3 that teach. The rule was then fixed, and 60 others were drawn at random from the remaining 191. The readers were the host and a fresh session of a language model that knew neither the limit nor the host's guess. Each locked its labels before they were compared.

- **Teaches:** the earlier fix gives a fact, a convention or a check that the later one needs and its own request doesn't state. In doubt, a pair counted as teaching.
- **Both said so for 3 pairs, and one reader alone for 5.** That makes 8. One more pair was a duplicate to one reader and useless to the other, and the rule credited it. Both labelled the other 51 as teaching nothing.
- **The rule:** we stop when the largest lower-tail probability, over the possible population sizes after removing agreed duplicates, is .05 or less. If a quarter of all pairs taught, 9 or fewer would come up less than 2.12 times in 100. That takes the labels as fixed and the draw as simple and random.

[The labels](labels.tsv) name each pair.

**Why a quarter.** With 191 later fixes and 2% spoiled by the lessons, 80% power against one rival needs about 7.9% repaired (one-sided exact McNemar test at .05). Assume that 60% of the tasks marked as teaching would go unsolved without help, and that a lesson repairs half of those. Then about 26% must teach. All three assumptions are guesses. [The earlier ten code changes](../small_changes/RESULT.md) had four confirmed passes, two silent misses and four unknowns, and they didn't measure that rate. So the quarter decides what we spend. It isn't a proof that lessons can't win.

**A fixed set of lessons reaches even fewer.** Learn from 60 fixes, skip 30 and test on the next 90 by date: in all 944 windows of 180 fixes in a row, by creation date, a median of 6 and at most 15 of the 90 share a file with one of the 60. The dates don't prove that the earlier fix was available by then. In the six largest repositories it is 27 of 60, with only 150 fixes in all.

## What it doesn't show

- Only lessons from the last earlier fix in the same file were judged. General habits of debugging, lessons from other files and several lessons together weren't.
- The readers saw the start of each request and of each change, not the whole file. Both are language models, and they agreed on 54 of the 60 labels.
- Whether Inkling would use a lesson that teaches is untested.

**What reopens it.** Repairs in which one cause comes back often, so that at least a quarter of the later ones need what an earlier one taught.
