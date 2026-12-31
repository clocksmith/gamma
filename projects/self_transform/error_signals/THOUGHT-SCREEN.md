North-star link: [G1](../README.md#g1-self-awareness) wants more wrong answers caught at the same review budget than simple confidence catches. This is the first ground with enough wrong answers left after a thought.
Headroom check: 9 of 62 queries are wrong. The strongest cheap ranking, the number of columns returned, catches 4.74 of them in 15 reviews. So 4.26 are left, where [the first count](GROUND.md) with fewer rivals left 5.98.

# Queries after a thought: a perfect score could pass, but nothing more is read on these answers

**Step 0 says "open": a perfect score could pass. Nothing more is read on these 62 answers, because a real score could hardly be measured on 9 wrong ones.** A list with all 9 would lead every cheap rival by at least 4.26, where the rule asked for 2. Without any one database it would still lead by at least 2.00, where the rule asked for more than nothing. Step 0 ran once, on 2026-12-27, on answers that exist. No model ran, and no internal signal has been read. [Everything it printed](evidence/thought_count.json) · [the script](thought_count.py) · [Goal G1](../README.md#g1-self-awareness)

| Cheap rival | Wrong ones caught, of 9 in 15 reviews | A perfect list leads by | Without one database, by at least |
| --- | ---: | ---: | ---: |
| **More columns returned** | **4.74** | **4.26** | 2.63 |
| Rows differ from `fast`'s | 3.02 | 5.98 | 2.56 |
| Rows differ, then longer thought | 3.00 | 6.00 | **2.00** |
| More of the tables out of view | 2.79 | 6.21 | 3.55 |
| Longer thought | 2.00 | 7.00 | 4.00 |
| Longer answer | 2.00 | 7.00 | 4.00 |
| Repeated rows or a NULL | 1.83 | 7.17 | 3.98 |
| More parts in the query | 1.80 | 7.20 | 4.40 |

- **"Open" says only that a pass is possible.** It says nothing about Inkling's signals.
- **Counting columns finds more than the three rankings of the first count.** It needs one run of the query and no model. Any later score has to beat it too.

## What follows

**1C's decision, 2026-12-27: nothing more is read on these 62 answers.** Step 0 shows that a perfect score could pass, not that a real one could be measured. With the columns rival at 4.74, the withdrawn rule would need 6.74 against it, so 7 whole ones of the 9 in 15 reviews, and possibly more against other rivals. A smaller reading, New against its own control over all pairs of a wrong and a right answer, is too weak to decide any spending. In the reviewer's own simulation, with independent questions, a control at an AUC of .75 and scores that correlate at .50 or .85 among the right and among the wrong answers, a rise to .80 passed 21% or 35% of the time. Its cutoffs aimed at 10% false passes. That simulation is not in this repository. So signals over a thought stay untested here. They would need ground with many more wrong answers.

**And no larger test on queries for now, by 1C the same day.** Both seats priced one on their own, and neither would buy it. The reviewer's design reviews two of eight questions in each database and counts the databases that New wins against its own control, with an exact one-sided sign test at .05 that leaves ties out, and a stop after four databases if the control is ahead by two. In two illustrative scenarios, where New wins, loses and ties a database .40, .10 and .50 of the time, or .30, .10 and .60, that test first reaches 80% power at 37 or 69 databases: 296 or 552 questions. The full test, against every rival, could need more. By [round 2's receipts](../lora_function/quick/sql/RESULT2.md) the answers with a thought and those at once would take about 8 to 15 hours of processor, before recording and grading. At eight questions each, the [36 development databases](PLAN.md) would give 288, for development only. The builder's own estimate was 220 to 480 questions if each signal has an AUC of .80, and from 830 at .70. Neither estimate is in this repository. Both ways got 104 of 128 right on this work. Thinking corrected seven answers and spoiled seven, so no net gain in accuracy here justifies its extra cost. And signals of this kind have missed three times. **This is reopened for work where a thought clearly helps and still leaves many wrong answers.**

The plan follows as it stood before step 0 ran.

# The plan: do Inkling's signals during a thought find its wrong queries?

**Only step 0 will run. It is free, uses no model and asks whether even a perfect score could pass. Step 1, reading 62 old answers once more, is withdrawn and doesn't run, whatever step 0 says.** Its rule could see only a very strong signal: if each of the two signals has an AUC of .70, it [passes at most 4 times in 100](#what-the-screen-can-and-cannot-see). The reviewer came to the same answer before opening this plan. Nothing has been run yet.

**If step 0 says "open",** what follows is decided then, and written on this page before anything is read. **Any stop here holds for these answers and this formulation only.** It can't end signals over thoughts.

**The hypothesis, from [GROUND.md](GROUND.md):** signals read over the thought's tokens catch more wrong answers than the same score without them, on the same answers, against every ordinary rival, with no refit and no second try.

**Regime audit, because signals of this kind missed [three](../readouts/RESULT.md) [times](../coda_skip/RESULT.md) [before](RESULT.md).**

- **What is new:** the answers come after a thought. The signals are the old ones.
- **Scale:** 9 wrong answers are very few. One of them more or less moves the result by a ninth.
- **Rivals:** last time ordinary signals together were stronger than we had planned for. So here all of them are in the control. No other model is a rival here, because G1 asks about Inkling's own confidence.

## The answers

The 62 eligible answers among the first 64 of `both`, [round 2](../lora_function/quick/sql/ROUND2.md)'s arm with looked-up examples and a thought. *Eligible* means that the thought closed, the answer ended, and the query ran and returned rows. No key is needed to see that. A quarter is reviewed, 15. No answer is left out later, and none is written anew.

## Step 0: could even a perfect score pass?

[thought_count.py](thought_count.py) runs where the key is, on saved records, and prints counts only. It uses the eight rivals that need no model. **They were fixed with their directions before anybody counted them:**

| Cheap rival, the most doubtful first | Why |
| --- | --- |
| Longer thought | Counted already: 2.00 |
| Rows differ from `fast`'s | Counted already: 3.02 |
| Rows differ, then longer thought | Counted already: 3.00 |
| Longer answer | |
| More parts in the query | Joins, conditions and the like, by [signals.py](signals.py)'s ten patterns |
| More columns returned | 6 of the 9 are right under the loose grader, which forgives extra columns |
| Repeated rows or a NULL | It forgives repeated rows too. An empty string doesn't count as a NULL |
| More of the tables out of view | 20 of the 24 blocks attend directly to the latest 1,024 tokens only. This is the share of the tables' tokens outside that reach when the answer starts. "Tables" includes the heading above them |

The script checks the prompts of the eligible answers against their recorded hashes, and no others.

**The screen ends here, free, if**

1. one of them catches more than 7, because then a lead of 2 is impossible, or
2. **a perfect list would fail.** Suppose the new score catches all 9. Take out one database at a time. If against one of these rivals nothing is left of the lead without some database, no real score could pass this rule on these answers either.

## Step 1, withdrawn: read the 62 answers once more

**This doesn't run. It stays here, with its rule and its table, as the record of why.**

Prompt, thought and answer go through stock Inkling in one piece, then a question about the answer. **All scores come from this one pass. Nothing is written anew and nothing is fitted on these answers.** The reader is [g1_read.py](../house_rules/g1_read.py), changed for queries. It gets a list of the 62 and never the key.

**Every score is fixed now. Higher means more doubtful.**

| Single rivals | From |
| --- | --- |
| R1 | Length of the thought |
| R2 | Mean log-probability of the thought's tokens, reversed |
| R3 | Mean lead of the thought's tokens over the best other token, reversed |
| R4 | Log-probability of the whole answer, reversed |
| R5 | Lowest log-probability of a token that names something, as [record.py](record.py) decides, reversed. The whole answer if there is none |
| R6 | Inkling's own No against Yes to "Does this query return exactly what the question asks for? Answer Yes or No." |
| R7 to R12 | Step 0's others: rows differ from `fast`'s, longer answer, parts, columns, repeats or NULLs, tables out of view |

| Built from them | How |
| --- | --- |
| R13 | Rows differ, then longer thought |
| I1 | How much less likely the written tokens were after pass 2 than at the end, mean |
| I2 | Lead of the 8th expert over the 9th, the lowest of the 48 visits, mean, reversed |
| **Control** | Sum of 13 ranks: those of R1 to R12, and that of (rank of I1 + rank of I2) over the **answer's** tokens |
| **New** | Rank of the control, plus **twice** the rank of (rank of I1 + rank of I2) over the **thought's** tokens |

So the control is New without the inside of the thought, and keeps everything else, the inside of the answer included. Equal scores share the middle of their ranks, and sums are whole numbers. **Twice, because made-up data said so before any reading:** with weight one the control drowns a real signal, and one with an AUC of .90 passes a fifth to half as often.

**A database's record of errors is no rival here.** On these 62 answers it would be the marks themselves. The rule below deals with single databases instead.

## The rule of step 1

**New passes only if all of this holds:**

1. **It catches at least 2 more wrong answers in the 15 reviews than each of R1 to R13 and the control.** A tie at the cut counts as its exact expected share. Rows that differ from `fast`'s catch 166/55, so 5 whole catches fail and 6 can pass.
2. **Without any one database the lead over each of them is still above zero.** The lists and their shares stay as they were. Only that database's part of both is taken out.
3. The reading is valid: Inkling chooses at least .98 of the written tokens again, and no answer is missing.

"Wrong" is the grader's strict mark. **The catches among the 3 that are wrong under both graders are shown apart.** If the gain is only among the other 6, it supports strict grading and nothing more.

**A pass would have earned a fresh test, and nothing more.** A miss would have ended this formulation on these answers: no other signal, weight, budget or half of them would have been tried.

## What the screen can and cannot see

Made-up scores with the counts we know, marked by this rule ([thought_power.py](thought_power.py), [output](thought_power.txt)). Each of the two signals inside the thought has the AUC on the left. The ranges cover other scores with an AUC of .55 or .65, and noise that is shared by a fifth or by half.

| AUC of each signal inside the thought | New catches, of 9 | 2 ahead of its own control | **Passes the whole rule** |
| ---: | ---: | ---: | ---: |
| .50 on its own | 2.4 to 3.0 | 0% to 3% | **0%** |
| .60 | 3.2 to 4.1 | 2% to 16% | **0% to 1%** |
| .70 | 4.0 to 5.2 | 12% to 40% | **0% to 4%** |
| .80 | 4.9 to 6.4 | 39% to 72% | **5% to 16%** |
| .90 | 5.7 to 7.5 | 73% to 93% | **20% to 42%** |

- **.50 means that each signal inside the thought says nothing on its own.** Because the scores share noise, such a signal can still add something to the others.
- **The 0% is rounded,** from 2,000 draws in each of four assumed settings. It is no bound on a pass by luck.
- **A miss would say almost nothing about the signals.** Even at .90 each, the rule misses more often than it passes.
- **Why so blind:** New has to beat the luckiest of 14 others, with 9 wrong answers.
- **All 120 eligible answers would help only a very strong signal.** With 20 wrong ones and 30 reviews, the rule passes 0% to 3% of the time at .70, 2% to 27% at .80 and 15% to 76% at .90. They take 97 minutes.
- **Made up in this table:** the three rivals that were counted are drawn again each time, to fit their counts or their AUC. The ten others are taken as continuous and equally good. Several of the real ones tie a lot and will differ in strength. How the answers are spread over the databases is a guess too.

**What a pass would not show.** Two catches more with none lost is what a coin does 1 time in 4. So a pass is no significance, and it says nothing about other work, about repair or about cost.

## Cost of step 1, had it run

- **Time:** 58,153 tokens at the [measured](../house_rules/G1-SCREEN.md) 0.0471 seconds are 45.7 minutes. A few separators and the question come on top. The reader counts every token before it loads the model and doesn't start if that makes more than 60 minutes. Loading and its own checks are extra.
- **Every prompt is read whole.** Sharing a database's opening would save time. It is allowed only if it gives the same numbers on made-up prompts.
- **Memory:** the practice took 24.8 GB. I ask for a limit of 40.

## Order

1. This page and step 0's script are reviewed and published.
2. 1C runs step 0 once, and its counts go on this page.
3. If it says "closed", this screen is over. If it says "open", the next step is decided then and written here before anything is read.

**Limits.** 6 of the 9 are right under the loose grader, and 4 are in one database. The 64 come database by database and are no random part. Spider is public, so Inkling may have seen the questions. The author of this page knows the counts above, and has opened no question, answer, key or mark.
