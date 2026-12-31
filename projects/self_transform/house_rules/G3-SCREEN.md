North-star link: [G3](../README.md#g3-learning) asks whether choosing which checked answers to keep beats keeping or looking up examples.
Headroom check: at once, 12 fixed solved messages get 13 of 32 right. A thought gets 31, and Inkling's facts with the shop's rules as code get 29.

# G3 screen: stopped at step 0, so no hour is spent on it

**A small program that learned from 300 checked messages gets 23.06 of the 32 test messages right, on average over 100 draws of 300. We had said that at 20 or more we don't spend an hour on choosing lessons here.** So the screen stopped on 2026-12-27, before Inkling was asked anything. This is a decision about spending. It says nothing about whether choosing lessons can work, and [G3](../README.md#g3-learning) stays open.

| Learned from | The program is right, of 32 | The nearest lesson has the right answer |
| ---: | ---: | ---: |
| 100 checked messages, mean of 100 draws | 15.2 | 9.1 |
| **300, mean of 100 draws** | **23.1** | 12.3 |
| 1,200, all of them once | 27 | 16 |

- **What it would take.** Inkling with 12 fixed solved messages gets 13 at once. Step 1 asks for a lead of 3 over the program. As an illustration only: over a program with 23 right, that is 26, twice as many as now. Step 1 would use one library, and its program's score isn't known.
- **The means rest on 32 messages,** however often the lessons are drawn.
- **The LoRA got 9 of 32 after the same 1,200 lessons, but that isn't a fair match.** The program learned from the nine true facts of each lesson, and it decides from Inkling's reading of the test, which had 12 solved messages to go by. The LoRA saw only messages and answers.
- **Checks.** Inkling's facts could be used for all 32 messages. An independent reviewer cleared [the script](g3_count.py) before the one run, and found no test case among the lessons and none twice.

## Don't run step 1 as it stands

The reviewer found three things to mend first:

1. **One library.** The 300 lessons have to be fixed before any score of a library is seen. The program to beat is then the one that learned from those 300, never the mean of 100.
2. **A lesson can vouch for itself.** The 36 are chosen by how many of the 300 find a right neighbor among them, and a kept lesson finds itself. It must not count for its own case.
3. **A pass earns only a fresh test.** These 32 messages have been counted many times by now.

The plan follows as it stood before the count. Apart from its title, nothing in it was changed.

# The plan: is it worth choosing which solved messages Inkling sees?

**A plan of 2026-12-27, changed the same day after an independent review and before the count was known. Nothing has been run.** Step 0 needs no model. It asks how well a small program does that learns from the same checked answers. **At 20 of 32 or more, we decline to spend an hour on this design here.** I expect that. It is a line for spending and says nothing about whether choosing lessons can work.

**What I knew when I wrote this:** the counts on this page, which 1C sent me or which are [published](RESULT.md), and the made-up cases below. No message, answer or mark of the test.

## Why the rulebook is doubtful ground

- **It has the checked answers that G3 asks for, but not the kind of rules.** The generator can mark any number of messages. But the goal wants rules that depend on meaning. Here only reading the message does, and Inkling reads well. After that, nine facts decide, and [our last G3 plan](../NOT_RUN.md#g3-choose-which-lessons-to-keep) ended on just that: a program does the job without lessons.
- **Solved messages have helped little so far.** They repaired 8 and spoiled 2 with the short rules, and repaired 10 and spoiled 6 with the whole rulebook. That is 6 and 4 more right.
- **Better ways exist for a shop with written rules.** To come within 2 of the thought, chosen lessons would have to lift 13 to 29.

## Step 0: the program that learns from the same lessons

[g3_count.py](g3_count.py) takes 300 of the [1,200 checked messages](lessons.py) that the LoRA was trained on. It grows three plain decision trees on their facts and answers, one for each value of the answer. Nobody writes a rule. The trees then decide the 32 test messages from the facts that Inkling [has already written down](RESULT.md). This is repeated with 100 draws of 300, and the mean counts. A hundred draws don't make more messages: **the mean still rests on 32.**

**None of the 128 test messages is among the lessons.** The script repeats the draws of lessons.py, which left them out, and stops unless it gets the very test and lessons that were built.

**Stop rule: at 20 of 32 or more, no hour is spent.** A lead of 3 would still fit, at 23. But chosen lessons would need 7 more than the 13 of today only to draw level with the program, and that is more than showing solved messages at all has gained.

**On made-up cases** ([g3_made_up.py](g3_made_up.py), [output](g3_made_up.txt)), with the rules of the shop, my own guess at how often each fact occurs, and every fact read correctly:

| Checked answers | The program is right | The nearest lesson has the right answer |
| ---: | ---: | ---: |
| 32 | 29% | 25% |
| 100 | 52% | 33% |
| 300 | 76% | 44% |
| 1,200 | 93% | 62% |

76% of 32 is 24. Inkling's misread facts will lower that, and the author's cases may be harder or easier than mine. I set the 20 after seeing a first version of this table, which was within 2 points of this one.

**What the program is, and what it isn't.** It is a fair practical rival, because a shop with these lessons could use it. **It doesn't test choosing lessons against keeping them all or looking them up.** That is G3's question, and only step 1 would ask it. The program also has it easier: somebody has named the nine facts, and its lessons come with the true ones.

## Step 1, only if step 0 leaves room

**Choosing what to keep.** Of the 300 lessons, 36 are kept, before any test message is seen. They are added one at a time: always the lesson that lets the nearest kept one have the right answer for the most of the 300, the earlier one if level.

**Looking up is not the new part.** For each message, Inkling sees the six kept lessons nearest to it by facts, after the short rules, and answers at once. The rivals look up in the same way, unless the table says otherwise. So only the choice of the 36 differs.

**In order of price, and each part can end it.** The chosen lessons need at least **3 more right of 32** than every rival, on the same messages.

| Part | Rivals | New answers from Inkling |
| --- | --- | ---: |
| a | The program, which learned from all 300. The 12 fixed lessons, 13 of 32. The short rules alone, 7 of 32 | 32 |
| b | All 300 kept, the nearest six by facts. All 300 kept, the nearest six by words. The latest 36. 36 spread evenly over the kinds of answer | 128 |
| c | 36 corrections only. 36 confirmations only | 64, and 300 to learn which lessons are which |

- **Time.** 1C measured 5 to 11 minutes for 32 answers at once. Part a takes that long, and a and b together 25 to 55 minutes. Part c needs about 11 more such rounds and doesn't fit into the hour, so it gets a slot of its own. 1C's minutes come from prompts that all messages of an arm share. Lessons looked up for each message are read for it alone and may take longer. Part a will show how long.
- **Showing all 300** would take about 28,000 tokens, at 93 for each of [my practice lessons](g1_practice.py). It isn't in the screen. A later test has to include it, because showing everything [won last time](../lesson_choice/RESULT.md).

## What an hour can see

Simulated: six level rivals with solved messages, plus the short rules alone ([g3_power.py](g3_power.py), [output](g3_power.txt)). The program is not among them, nor the 12 fixed lessons. Prompts agree on which messages are easy: the two with solved messages were both right on 9, where chance gives about 5. So the table has two rows for 32 messages.

| 32 messages, a lead of 3 | No gain | +10 points | +15 | +20 | +30 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Prompts agree only by chance | 3% | 19% | 36% | 56% | 87% |
| Prompts agree as strongly as those two | 2% | 22% | 47% | 72% | 97% |

**So this screen can see a gain of 20 to 30 points and will usually miss one of 10.** With 128 messages a gain of 15 would show at least 86 times in 100, but eight arms would take 3 to 6 hours.

## Is there a nearer step?

- **G1: no.** [A thought leaves one wrong answer](G1-SCREEN.md), and at once the same signals have missed three times.
- **G2: no.** The thought is right wherever the facts and code are, and on 2 more. There is nothing to choose between them.
- **G3: not from these counts.** The script also prints what the program learns from all 1,200 lessons. **That can't be set against the [LoRA](PLAN.md#step-3-one-lora) as equal feedback,** though the lessons are the same. The trees get the nine true facts of each lesson, and Inkling's reading of the test had 12 solved messages to go by. The LoRA saw only messages and answers.

## What I need from 1C

One run of `python3 -B g3_count.py AUTHOR SEED MADE LESSONS ONCE HASHES`, where the key and the secret seed are. It checks the published hashes, needs no model and prints counts only.

## Limits

One invented rulebook, messages from sentence patterns, one kind of tree without tuning. The first version of the script could have let a test case in among the lessons, where Inkling had misread it. 1B found that before anything was counted, and the lessons are now the LoRA's. The 300, the 20, the 36 kept, the six shown and the lead of 3 are judgements, fixed before the count. A stop closes this design on this rulebook, because we won't pay for it. It doesn't show that choosing lessons fails, and it doesn't close G3.
