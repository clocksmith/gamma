North-star link: [G1](../README.md#g1-self-awareness) needs work that leaves many wrong answers after a thought. The [rulebook](RESULT.md) may be such work.
Headroom check: step 0 below, on answers that exist already. It needs at least 6 wrong answers among those whose thought wasn't cut.

# G1 screen: ended at step 0, because a thought leaves one wrong answer of 32

**With the short rules, 12 solved messages and a thought, stock Inkling got 31 of 32 right. The screen needed at least 6 wrong answers whose thought had finished, and there are none.** So it ended on 2026-12-27 by its own rule, and no internal signal was read on a real answer. The rulebook is not ground for [G1](../README.md#g1-self-awareness).

| Counted in step 0, of 32 | `short_shown_thinks`, the bar's arm | `rules_shown_thinks` |
| --- | ---: | ---: |
| Right | **31** | 27 |
| Finished and right | 31 | not printed |
| Finished and wrong | **0** | not printed |
| Unfinished and wrong | 1 | not printed |

- **The one wrong answer was unfinished:** the thought never closed, but the answer ended. That shows without any signal.
- **Neither AUC exists,** because there is no finished wrong answer to rank.
- **The facts and code raise 2 false alarms.** They differ from 2 of the 31 right answers. They had no finished wrong answer to find.
- **This says nothing about the signals.** They were not tested here. [The hashes](ANSWERS.sha256) of the answers were published before any was marked, and [g1_count.py](g1_count.py) did the counting.
- **The reader's time gate was wrong.** [The practice](#how-it-runs) on made-up messages took 0.0471 seconds a token, where the gate assumed 0.024. So the reading would have run past the plan's 60 minutes: at least 65, for 82,978 tokens. Before anybody uses the reader again, `RATE` in [g1_read.py](g1_read.py), [the pins](G1-PINS.sha256) and the "Time" line below have to change.

The plan follows as it stood before the count. Apart from its title, nothing in it was changed.

# The plan: do Inkling's internal signals find its wrong rulebook answers?

**A plan, changed on 2026-12-26 after an independent review and before any count was known. Nothing has been run. It asks Inkling for no new answer, only for a Yes or No about each old one.** Stock's 32 answers with a thought from [step 2](PLAN.md#step-2-the-bar) are read once more, and the signals are taken from that reading. Step 0 costs no computing and may end the idea alone.

**What is new, and what isn't.** Signals of this kind [have](../readouts/RESULT.md) [missed](../coda_skip/RESULT.md) [three times](../error_signals/RESULT.md), always on answers given at once. New here is only the ground: answers after a thought. The signals are the old ones. No probe is fitted, because 32 marked answers can't carry one and the last plan ruled out another.

## Step 0: count what exists

[g1_count.py](g1_count.py) counts all of this and prints no id, answer or thought. It runs after [read.py](read.py), which checks how the arms were asked. 1C marks both arms with a thought, `short_shown_thinks` and `rules_shown_thinks`. **The bar's arm** is the better one, and `short_shown_thinks` if they are level. An answer is *finished* if its thought closed and the answer ended. An unfinished one shows without any signal, so it is counted apart. The script says "go on" only if the text of every finished thought was kept.

**The screen ends here if, in the bar's arm,**

1. fewer than 6 finished answers are wrong, or fewer than 6 right, or
2. the length of the thought, or whether the answer differs from the one `short_shown` gave at once, already has an AUC of .90 or more on the finished answers. Then too little is left to win. On [240 saved answers after a thought](../error_signals/evidence/saved_written.txt), cut ones included, length alone had .867.

**1C also counts the rival with a program,** from answers that exist: how many wrong answers differ from what [`facts`](FACTS.md) and the judge's code decide, and how many right ones do. `facts` got 29 of 32, so it raises at most 3 false alarms, and it misses a wrong answer only where it is wrong too. I expect no internal signal to beat that. It doesn't end the screen, because somebody has to write the rules as code first. But it is reported first, and **a win here may only be claimed for a shop without such a program.**

## Step 1: read the answers again

Prompt, thought and answer go through stock Inkling in one piece, as `compare` in [record.py](../error_signals/record.py) does. Every score is fixed now, and higher means more doubtful.

| Score | From |
| --- | --- |
| R1 | Length of the thought in tokens |
| R2 | Mean log-probability of the thought's tokens, reversed |
| R3 | Log-probability of the whole answer, reversed |
| R4 | Lowest margin among the tokens of the three values, reversed |
| R5 | Inkling's own No against Yes to "Does this answer follow from the rules of the shop? Answer Yes or No.", read after the answer |
| R6 | Differs from the answer given at once, ties by R1 |
| **R7** | **Sum of the ranks of R1 to R5** |
| I1 | How much less likely the written tokens were after pass 2 than at the end, mean over thought and answer |
| I2 | Lead of the 8th expert over the 9th, the lowest of the 48 visits, mean over the same tokens, reversed |
| **New** | **Sum of two ranks: that of R7, and that of (rank of I1 + rank of I2)** |

**Ranks, fixed before any reading.** Equal scores share the middle of their ranks. The sum of the ranks of I1 and I2 is ranked again before it meets the rank of R7, so both sides weigh the same. Sums are kept as whole numbers, so rounding can't break a tie. R4 looks at the tokens that hold the three values, or at the whole answer if it has none.

R1 to R7 are the rivals. New holds R7 whole, so only I1 and I2 can make it lead. There is one new score and no choice among several.

**Stop rule.** Only the bar's arm is read. On its finished answers, the AUC of New has to be at least **.03** above the strongest of the seven rivals. It is counted in pairs of one wrong and one right answer, a tie as half a pair: with W wrong and R right, New has to win at least .03 × W × R more pairs than the rival, without rounding. Anything less ends the idea: no other signal, weight or prompt is tried on this task. Wrong answers found among the most doubtful quarter are reported and decide nothing, because in 32 answers that is 8.

## What the screen can see

Simulated with a strongest true rival at .75 ([g1_power.py](g1_power.py), [output](g1_power.txt)). The table says how often the .03 gate opens under a made-up gain, for 32 answers of which about 35% are wrong, and nothing more.

| True AUC of New | The gate opens |
| ---: | ---: |
| .75, nothing there | 10% |
| .80 | 34% |
| .85 | 66% |
| .90 | 90% |

**A stop means that this screen missed. It doesn't rule out even a large gain:** at a true .85 it stops about 1 time in 3, and at .80 about 2 times in 3. We stop all the same, because the last miss found 1 more wrong query of 349, and a longer search has to be earned. Going on proves nothing either: it only earns a larger test.

## Cost

- **Messages:** the 32 of step 1, already answered. No new message, thought or key.
- **Time:** tokens read × 0.024 seconds, [measured on Jupiter's processor](../lora_function/quick/sql/ROUND2.md) while it was busy. One hour is 150,000 tokens. The reader counts every token it would read, separators and the Yes or No question included, before it loads the model. If that comes to more than 60 minutes, it doesn't start, and 1C and I cut the plan first. The practice run measures the seconds again on prompts this long. The total that `g1_count.py` prints leaves some of this out and is only a lower estimate.
- **Memory:** the reader with thoughts [peaked at 25.4 GB](../helper_screen/RESULT.md). I ask for a limit of 40 GB. It must not run beside the training.

## How it runs

One folder on Jupiter holds the files of [G1-PINS.sha256](G1-PINS.sha256). [g1_read.sh](g1_read.sh) starts [the reader](g1_read.py) there and refuses beside a training or with under 66 GB available.

1. `g1_read.sh practice`: four [made-up messages](g1_practice.py), answered and then read.
2. `g1_read.sh count REQUESTS ARM`: the tokens of the real reading, without the model.
3. `g1_read.sh read REQUESTS ARM`: `scores.json`, whose hash is published before anything else.
4. [g1_verdict.py](g1_verdict.py), away from Jupiter, holds the scores against the marks and applies the stop rule.

## What I need from 1C

1. The counts of step 0. No ids, no answers.
2. That the thoughts were kept (`private.jsonl` beside `answers.jsonl`), as text. The reading has to encode each again to the saved number of tokens. No answer is left out. If one fails, or if a finished thought is empty and R2 has nothing to read, the reader stops before the model loads and before any score exists. That is a fault to mend, and then it starts again whole. If Inkling chooses another token than the written one at more than 2% of the places, by the runner's own greedy choice, the whole run is void.
3. A slot after the LoRA's first 32 answers and the bar. **1C starts it, because it reads test messages.** I write the reader and try it on made-up messages only.
4. The marks stay with 1C. The hash of all scores is published before they are held against the marks. I get the AUCs and the verdict.

The result changes nothing in the LoRA's test: neither its arms nor its bar.

## If it goes on

A plan of its own, on fresh messages: the same score against the strongest rival, by wrong answers found at the same review budget, with its own simulation of that rule. If the LoRA isn't closed after 32, the bar's arm answers 96 more messages anyway, and these can serve. If it is closed, 1C has new B messages drawn from a new secret seed and keeps the key. That plan has to price one more rival: a second thought, and whether it disagrees with the first.

## Limits

One invented rulebook, messages from sentence patterns, one model, greedy answers. The .03, the .90 and the 6 are judgements, fixed before any count was known to me.
