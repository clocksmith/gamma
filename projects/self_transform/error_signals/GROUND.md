# G1 has ground for one small screen: database queries after a thought

**Of 62 finished queries that returned rows, nine were wrong. The best simple ranking caught about three in 15 reviews. So by [the rule](#the-free-first-count), fixed beforehand, one screen may be planned.** The count ran once, on 2026-12-27, on answers that exist. The 62 are from the first 64 questions, which decide. No model ran, and no internal signal has been read. [Everything it printed](evidence/ground_count.json) · [Goal G1](../README.md#g1-self-awareness)

| | First 64, which decide | All 128, for description |
| --- | ---: | ---: |
| Wrong, and of these eligible | 10, 9 | 24, 20 |
| Right, and of these eligible | 54, 53 | 104, 100 |
| AUC: the longer thought first | .609 | .780 |
| AUC: rows that differ from `fast`'s first | .564 | .645 |
| AUC: both together | .638 | .802 |
| Reviews, a quarter of the eligible | 15 | 30 |
| Wrong ones caught by the three, in that order | 2.00, 3.02, 3.00 | 11.00, 9.07, 11.00 |
| **Room:** what a perfect ranking would add | **5.98** | 9.00 |
| Reading the eligible answers again, an estimate before the reader's own overhead | 46 minutes | 97 minutes |

*Eligible* means that the thought closed, the answer ended, and the query ran and returned rows.

**Three things the rule didn't ask about, and they weaken this ground:**

- **6 of the 9 wrong ones count as right under the loose grader,** which forgives extra columns, repeated rows and their order. Only 3 are wrong under both graders.
- **4 of the 9 are in one database.** The 62 eligible answers come from 8.
- **The length of the thought looks weaker in the 64 that decide:** its AUC is .609 there and .780 over all 128. The second half alone wasn't counted. The AUC over all also compares answers across the halves, so it can't be had by subtraction.

**The two halves differ.** These counts can be subtracted, and they are kept apart here:

| Eligible answers | First 64 | The other 64 |
| --- | ---: | ---: |
| Wrong | 9 | 11 |
| Of these, right under the loose grader | 6 | 1 |
| Of these, rows differ from `fast`'s | 2 | 5 |
| Right | 53 | 47 |
| Of these, rows differ from `fast`'s | 5 | 1 |

So `fast`, which doesn't think, returns the same rows as `both` on 7 of the first 9 wrong ones.

**What follows:** a plan for one screen on these 62 answers. A pass would earn a fresh test and nothing more.

The survey and the rule follow as they stood before the count.

# The survey: where does a thought leave wrong answers for G1?

**A survey of 2026-12-27, from published pages only. Nothing was run, and no answer or mark was opened.** [G1](../README.md#g1-self-awareness) needs answers that are wrong although the thought closed and the answer ended. [Its last screen](../house_rules/G1-SCREEN.md) asked for at least 6 of them, few enough to read again within an hour. An hour is about 76,000 tokens at the 0.0471 seconds a token that its practice measured.

**Only database queries come through, and with reservations.** Everywhere else the wrong answers are too few, or were cut, or a program finds them.

## The candidates

"Finished and wrong" is what is left without the cut ones. Where a page doesn't print it, I worked it out from its counts or say that it is unknown.

| Work, with a thought | Right | Wrong | Cut and wrong | Finished and wrong | What a check without any signal finds |
| --- | ---: | ---: | ---: | ---: | --- |
| [**Database queries**](../lora_function/quick/sql/RESULT2.md), best prompt (`both`) | 104 of 128 | 24 | not printed | **unknown, at most 24** | Queries that fail or return nothing. Not counted here. [At once](RESULT.md) that was 85 of 349 |
| The same, four other prompts | 92 to 104 | 24 to 36 | not printed | unknown | The same |
| [Exact characters](../lora_function/char/RESULT.md) | 199 of 240 | 41 | 18 | **23** | All: ordinary code answers every question |
| [Odd-one-out](../odd_one_out/RESULT.md) | 219 of 236 | 17 | 9 | **8** | None. But 14 of the 17 are among the [30 spelling puzzles](../odd_one_out/CHEAP-RESULT.md) |
| [Twelve kinds of work](../weak_spots/RESULT.md) | 49 of 60 | 11 | 3 | **8**, over four kinds | 2, by taking off a wrapper. That leaves 6: jq 3, awk 1, diffs 1, tables 1 |
| [Shader repair, 24 tasks](../wgsl/RESULT.md), effort 0.2 | 15 | 9 | 1 | **8** | 7 of the 9 don't compile. Two of the tasks were faulty |
| [Shader repair, 48 tasks](../wgsl/sealed/RESULT.md) | 44 | 4 | not printed | at most 4 | 2 don't compile |
| [Shader repair, 64 tasks](../wgsl/prompts/RESULT.md) | 59 | 5 | 2 | 3 | 2 of the 5 don't compile |
| [Whole shaders](../wgsl/programs/RESULT.md) | 21 of 32 | 11 | 4 | 7 | All 7: they don't compile |
| [Rhyming verse](../verse/SECOND.md), both stages | 14 of 23 | 9 | 7 | 2 | Both: a program marks the form |
| [A shop's rulebook](../house_rules/G1-SCREEN.md) | 31 of 32 | 1 | thought never closed | 0 | |
| [Work questions](../helper_screen/RESULT.md), three efforts | 474 to 477 of 480 | 3 to 6 | not printed | at most 6 | |
| [State tracking](../lora_function/state/RESULT.md), efforts 0.1 and 0.2 | 119 and 117 of 120 | 1 and 3 | 1 and 3 | 0 | |
| [Swift's questions](../lora_function/swift/RESULT.md) · [tool calls](../lora_function/calls/RESULT.md) · [ledgers](../lora_function/ceam/RESULT.md) | 238 of 240 · 46 of 48 · 40 of 40 | 2 · 2 · 0 | | at most 2 | |

**Not in the table:** [the 1,217 queries](RESULT.md), [the yes-or-no sets](../readouts/RESULT.md) and [Inkling's 960 recorded choices](GRADED-RUNS.md) were answered at once. Nobody has asked them with a thought.

**The 240 saved answers after a thought** in [saved_written.txt](evidence/saved_written.txt) are the characters row, not queries.

## The four with 6 or more left

**Database queries.** The only set where the count can be large and no program knows the answer.

- **Were the thoughts kept?** The [runner](../lora_function/shared.py) writes every thought to a file of its own. [Our list of graded runs](GRADED-RUNS.md) calls such files closed. *Added the same day:* 1C looked at names and totals. All 128 thoughts of `both` exist, 124 of them closed, and all 128 answers ended.
- **Time.** All 128 take about 136,000 tokens, or 107 minutes. The first 64 take about 53. That is my arithmetic from [round 2's](../lora_function/quick/sql/ROUND2.md) mean lengths.
- **What speaks against it.** The same signals have [just missed](RESULT.md) on queries written at once, 221 wrong ones found against 220. Both ways got 104 of these 128 right: [`fast`](../lora_function/quick/sql/RESULT2.md) doesn't think, and thinking corrected seven answers and spoiled seven. So whether the two agree is a cheap rival. The loose grader counts 7 of the 24 as right. It forgives extra columns, repeated rows and their order, and that can hide real mistakes. And some keys may be wrong: elsewhere in Spider, [two models gave the same rows on 106 "wrong" requests](../second_model/AUDIT.md).
- **Limits.** The 128 have been used in two rounds, so they can carry a screen and no blind test. [The audit](../second_model/AUDIT.md) stopped new signals on queries written at once. *Added the same day:* 1C ruled that signals read over a thought are untested. So one screen is allowed if the count leaves ground: the first 64 only, with the reader's time gate mended first. A pass would earn a fresh test and nothing more. An independent reviewer may still overturn this.

**Exact characters.** Enough wrong answers, but no use: code answers every question. The length of the thought alone has an [AUC of .867](evidence/saved_written.txt), cut ones included. The finished thoughts alone are about 92,000 tokens, over the hour. The key has been read by a reviewer.

**Odd-one-out.** It fits into the hour, but 8 wrong answers are very few. Whether a puzzle is about spelling already has an AUC of about .875 on all 236, cut ones included. The answer is one word, and [G1's plan](PLAN.md#what-saved-answers-say-development-evidence-only) found such answers not worth another test. The puzzles have been asked many times.

**Twelve kinds of work.** 6 wrong answers over four kinds, so a score would mostly tell the kinds apart. The thoughts alone come to about 74,000 tokens. The requests are published and can't serve a blind test.

## The free first count

[ground_count.py](ground_count.py) does it where the key is, with no model, on `both` and `fast`. It prints counts only:

1. Are the thoughts of `both` there, one for each answer?
2. How many of the 24 wrong queries are **eligible**: finished, run and return rows? How many of those does the loose grader count as right? The same for the right ones, and how many databases they come from.
3. Three rankings of the eligible answers, each with its AUC: the longer thought first; rows that differ from `fast`'s first; and both together, differing rows first and the longer thought first within each.
4. How many wrong ones each ranking has in its top quarter, the share that G1 reviews. **Room** is the most that anyone could catch there, less the most that a ranking catches.
5. The tokens of prompt, thought and answer together, once for all answers and once for the eligible ones, which alone would go to a reader. Each question counts with its whole prompt, where round 2's "tokens read" counts a database's opening once.

All of it for the 128, and for the first 64 in the order in which they were asked, which is what an hour can read. **These 64 come database by database and are no random half,** because the runner sorts the questions by the opening they share. The last database may be cut in two. So the script also prints the most eligible wrong answers that one database holds.

**The ground is gone if,** among the first 64,

- a thought is missing (this one counts for all 128),
- fewer than 6 wrong or fewer than 6 right answers are eligible,
- one of the three AUCs is .90 or more, or
- the room is less than 2. That is a judgment about spending and claims no significance. With a room of 1, a later test would rest on one swap in a ranking.

About 12 of the first 64 should be wrong before anything is left out, so this can easily fail.

**Fixed in the script before anything was counted.** Every answer is marked again with the [grader's](../lora_function/quick/sql/grade.py) own functions, and the script stops unless the totals are the published ones. It also stops if a thought is recorded twice or belongs to no answer, and a blank thought counts as missing. "Wrong" is the grader's strict mark. Two queries' rows are the same if the same rows occur equally often, whatever their order. The order of columns counts. So disagreement with `fast` misses mistakes that are in the order alone, on purpose: tied rows can change places for no reason. If `fast`'s query fails, the rows differ. A right query that returns nothing is left out like a wrong one, because nobody can see the difference without the key. The quarter is rounded down, and a tie at its edge counts as its expected share. The third ranking, the room and the databases came from our reviewer and 1C, also before the count.

**What a screen would have to show, if ground is left:** that signals read over the thought's tokens catch more wrong answers than the same score without them, on the same answers, against length, the answer's own confidence, text, execution and disagreement with `fast`, with no refit and no second try.

**The best ground is database queries after a thought, and its free first count is how many of `both`'s 24 wrong queries are finished, run and return rows, and whether length and disagreement with `fast` leave any of them to catch.**
