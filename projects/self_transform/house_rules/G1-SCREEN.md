North-star link: [G1](../GOALS.md#g1-self-awareness) needs work that leaves many wrong answers after a thought. The [rulebook](RESULT.md) may be such work.
Headroom check: step 0 below, on answers that exist already. It needs at least 6 wrong answers among those whose thought wasn't cut.

# G1 screen: do Inkling's internal signals find its wrong rulebook answers?

**A plan. Nothing has been run. It asks Inkling for no new answer, only for a Yes or No about each old one.** Stock's 32 answers with a thought from [step 2](PLAN.md#step-2-the-bar) are read once more, and the signals are taken from that reading. Step 0 costs no computing and may end the idea alone.

**What is new, and what isn't.** Signals of this kind [have](../readouts/RESULT.md) [missed](../coda_skip/RESULT.md) [three times](../error_signals/RESULT.md), always on answers given at once. New here is only the ground: answers after a thought. The signals are the old ones. No probe is fitted, because 32 marked answers can't carry one and the last plan ruled out another.

## Step 0: count what exists

[g1_count.py](g1_count.py) counts all of this and prints no id, answer or thought. It runs after [read.py](read.py), which checks how the arms were asked. 1C marks both arms with a thought, `short_shown_thinks` and `rules_shown_thinks`. **The bar's arm** is the better one, and `short_shown_thinks` if they are level. An answer is *finished* if its thought closed and the answer ended. An unfinished one shows without any signal, so it is counted apart.

**The idea is dead if, in the bar's arm,**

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
| **R7** | **Mean of the ranks of R1 to R5** |
| I1 | How much less likely the written tokens were after pass 2 than at the end, mean over thought and answer |
| I2 | Lead of the 8th expert over the 9th, the lowest of the 48 visits, mean over the same tokens, reversed |
| **New** | **Mean of two ranks: that of R7, and that of I1 and I2 together** |

R1 to R7 are the rivals. New holds R7 whole, so only I1 and I2 can make it lead. There is one new score and no choice among several.

**Stop rule.** On the finished answers, the AUC of New has to be at least **.03** above the strongest of the seven rivals. Anything less ends the idea: no other signal, weight or prompt is tried on this task. If both arms are read, their answers are ranked together. Wrong answers found among the most doubtful quarter are reported and decide nothing, because in 32 answers that is 8.

## What the screen can see

Simulated with a strongest true rival at .75 ([g1_power.py](g1_power.py), [output](g1_power.txt)). The share of runs that go on, at 35% wrong:

| True AUC of New | One arm, 32 answers | Both arms, 64 answers |
| ---: | ---: | ---: |
| .75, nothing there | 11% | 10% |
| .80 | 34% | 41% |
| .85 | 65% | 82% |
| .90 | 90% | 98% |

**So it catches only a large gain.** A true gain of .05 is stopped more often than not. The last miss found 1 more wrong query of 349, and a small gain wouldn't pay for a test on hundreds of thoughts. A stop means "no large gain here", not "the states know nothing". Going on proves nothing either: it only earns a larger test.

## Cost

- **Messages:** the 32 of step 1, already answered. No new message, thought or key.
- **Time:** tokens read × 0.024 seconds, [measured on Jupiter's processor](../lora_function/quick/sql/ROUND2.md) while it was busy. One hour is 150,000 tokens. The receipts hold every length, so the time is known before the start. The bar's arm is read first. The other arm is read only if both fit into 60 minutes together. If the bar's arm alone doesn't fit, the screen doesn't start, and 1C and I cut the plan first.
- **Memory:** the reader with thoughts [peaked at 25.4 GB](../helper_screen/RESULT.md). I ask for a limit of 40 GB. It must not run beside the training.

## What I need from 1C

1. The counts of step 0. No ids, no answers.
2. That the thoughts were kept (`private.jsonl` beside `answers.jsonl`), as text. The reading must encode them again to the saved number of tokens, and Inkling must choose the same token at 98% of the places. Otherwise the run is void.
3. A slot after the LoRA's first 32 answers and the bar. **1C starts it, because it reads test messages.** I write the reader and try it on made-up messages only.
4. The marks stay with 1C. The hash of all scores is published before they are held against the marks. I get the AUCs and the verdict.

The result changes nothing in the LoRA's test: neither its arms nor its bar.

## If it goes on

A plan of its own, on fresh messages: the same score against the strongest rival, by wrong answers found at the same review budget. If the LoRA isn't closed after 32, the bar's arm answers 96 more messages anyway, and these can serve. If it is closed, 1C has 96 new B messages drawn from a new secret seed and keeps the key. At 96 a true gain of .10 goes on 93 times in 100.

## Limits

One invented rulebook, messages from sentence patterns, one model, greedy answers. The .03, the .90 and the 6 are judgements, fixed before any count was known to me.
