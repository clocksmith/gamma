North-star link: [G1](../GOALS.md#g1-self-awareness) wants more wrong answers caught at the same review budget than simple confidence catches. This is the first ground with enough wrong answers left after a thought.
Headroom check: 9 of 62 queries are wrong, and simple rankings catch 3.02 of them in 15 reviews, so [5.98 are left](GROUND.md). Step 0 below checks this again against more rivals, for free.

# Plan: do Inkling's signals during a thought find its wrong queries?

**Nothing has been run. Step 0 costs no model time and may end this alone. Step 1 reads 62 old answers once more, in about 46 minutes and the reader's own overhead. It would see only a very strong signal:** if each of the two signals has an AUC of .70, it [passes at most 4 times in 100](#what-the-screen-can-and-cannot-see). So whether step 1 is worth its time is a decision of its own, after step 0.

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
| Repeated rows or an empty value | It forgives repeated rows too |
| More of the tables out of view | 20 of the 24 blocks see only 1,024 tokens. This is the share of the tables' tokens that they can't see when the answer starts |

**The screen ends here, free, if**

1. one of them catches more than 7, because then a lead of 2 is impossible, or
2. **a perfect list would fail.** Suppose the new score catches all 9. Take out one database at a time. If against one of these rivals nothing is left of the lead without some database, no real score could pass either.

## Step 1: read the 62 answers once more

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
| R7 to R12 | Step 0's others: rows differ from `fast`'s, longer answer, parts, columns, repeats or empty values, tables out of view |

| Built from them | How |
| --- | --- |
| R13 | Rows differ, then longer thought |
| I1 | How much less likely the written tokens were after pass 2 than at the end, mean |
| I2 | Lead of the 8th expert over the 9th, the lowest of the 48 visits, mean, reversed |
| **Control** | Sum of 13 ranks: those of R1 to R12, and that of (rank of I1 + rank of I2) over the **answer's** tokens |
| **New** | Rank of the control, plus **twice** the rank of (rank of I1 + rank of I2) over the **thought's** tokens |

So the control is New without the inside of the thought, and keeps everything else, the inside of the answer included. Equal scores share the middle of their ranks, and sums are whole numbers. **Twice, because made-up data said so before any reading:** with weight one the control drowns a real signal, and one with an AUC of .90 passes a fifth to half as often.

**A database's record of errors is no rival here.** On these 62 answers it would be the marks themselves. The rule below deals with single databases instead.

## The rule

**New passes only if all of this holds:**

1. **It catches at least 2 more wrong answers in the 15 reviews than each of R1 to R13 and the control.** A tie at the cut counts as its exact expected share. Rows that differ from `fast`'s catch 166/55, so 5 whole catches fail and 6 can pass.
2. **Without any one database the lead over each of them is still above zero.** The lists and their shares stay as they were. Only that database's part of both is taken out.
3. The reading is valid: Inkling chooses at least .98 of the written tokens again, and no answer is missing.

"Wrong" is the grader's strict mark. **The catches among the 3 that are wrong under both graders are shown apart.** If the gain is only among the other 6, it supports strict grading and nothing more.

**A pass earns a fresh test, and nothing more. A miss ends signals over a thought for G1:** no other signal, weight, budget or half of these answers is tried.

## What the screen can and cannot see

Made-up scores with the counts we know, marked by this rule ([thought_power.py](thought_power.py), [output](thought_power.txt)). Each of the two signals inside the thought has the AUC on the left. The ranges cover other scores with an AUC of .55 or .65, and noise that is shared by a fifth or by half.

| AUC of each signal inside the thought | New catches, of 9 | 2 ahead of its own control | **Passes the whole rule** |
| ---: | ---: | ---: | ---: |
| .50, nothing there | 2.4 to 3.0 | 0% to 3% | **0%** |
| .60 | 3.2 to 4.1 | 2% to 16% | **0% to 1%** |
| .70 | 4.0 to 5.2 | 12% to 40% | **0% to 4%** |
| .80 | 4.9 to 6.4 | 39% to 72% | **5% to 16%** |
| .90 | 5.7 to 7.5 | 73% to 93% | **20% to 42%** |

- **A pass by luck is rare.** With nothing there, none of the four settings reached 1%.
- **A miss says almost nothing about the signals.** Even at .90 each the screen misses more often than it passes. It ends the idea because we decide so after three misses, and not because it shows that nothing is there.
- **Why so blind:** New has to beat the luckiest of 14 others, with 9 wrong answers.
- **All 120 eligible answers would help only a very strong signal.** With 20 wrong ones and 30 reviews, the rule passes 0% to 3% of the time at .70, 2% to 27% at .80 and 15% to 76% at .90. They take 97 minutes.
- **Guessed in this table:** how the answers are spread over the databases, how good the other scores are, and that they are all equally good.

**What a pass would not show.** Two catches more with none lost is what a coin does 1 time in 4. So a pass is no significance, and it says nothing about other work, about repair or about cost.

## Cost

- **Time:** 58,153 tokens at the [measured](../house_rules/G1-SCREEN.md) 0.0471 seconds are 45.7 minutes. A few separators and the question come on top. The reader counts every token before it loads the model and doesn't start if that makes more than 60 minutes. Loading and its own checks are extra.
- **Every prompt is read whole.** Sharing a database's opening would save time. It is allowed only if it gives the same numbers on made-up prompts.
- **Memory:** the practice took 24.8 GB. I ask for a limit of 40.

## Order

1. A review of this page and of step 0's script, then their hashes are published.
2. 1C runs step 0 once. The screen ends, or
3. 1C decides whether step 1 is worth its time, given the table above.
4. If so, the reader and the script for the rule are written, tried on made-up prompts, reviewed and pinned. `RATE` in the reader becomes .0471.
5. 1C starts the reading, publishes the hash of the scores, and only then holds them against the marks.

**Limits.** 6 of the 9 are right under the loose grader, and 4 are in one database. The 64 come database by database and are no random part. Spider is public, so Inkling may have seen the questions. The author of this page knows the counts above, and has opened no question, answer, key or mark.
