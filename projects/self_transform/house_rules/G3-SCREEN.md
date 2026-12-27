North-star link: [G3](../GOALS.md#g3-learning) asks whether choosing which checked answers to keep beats keeping or looking up examples.
Headroom check: at once, 12 fixed solved messages get 13 of 32 right. A thought gets 31, and Inkling's facts with the shop's rules as code get 29.

# G3 screen: is it worth choosing which solved messages Inkling sees?

**A plan of 2026-12-27. Nothing has been run. Step 0 needs no model, and I expect it to end the idea.** It asks how well a small program does that learns from the same checked answers. If that gets 20 of 32 or more, choosing lessons for the prompt isn't worth an hour of computing here.

**What I knew when I wrote this:** the counts on this page, which 1C sent me or which are [published](RESULT.md), and the made-up cases below. No message, answer or mark of the test.

## Why the rulebook is doubtful ground

- **It has the checked answers that G3 asks for, but not the kind of rules.** The generator can mark any number of messages. But the goal wants rules that depend on meaning. Here only reading the message does, and Inkling reads well. After that, nine facts decide, and [our last G3 plan](../NOT_RUN.md#g3-choose-which-lessons-to-keep) ended on just that: a program does the job without lessons.
- **Solved messages have helped little so far.** They repaired 8 and spoiled 2 with the short rules, and repaired 10 and spoiled 6 with the whole rulebook. That is 6 and 4 more right.
- **Better ways exist for a shop with written rules.** To come within 2 of the thought, chosen lessons would have to lift 13 to 29.

## Step 0: the program that learns from the same lessons

[g3_count.py](g3_count.py) draws 300 checked cases from the author's generator and grows three plain decision trees on them, one for each value of the answer. Nobody writes a rule. The trees then decide the 32 test messages from the facts that Inkling [has already written down](RESULT.md). This is repeated with 100 sets of 300, and the mean counts.

**Stop rule: at 20 of 32 or more, the idea ends here.** Chosen lessons would then need 7 more than the 13 of today only to draw level. That is more than showing solved messages at all has gained.

**On made-up cases** ([g3_made_up.py](g3_made_up.py), [output](g3_made_up.txt)), with the rules of the shop, my own guess at how often each fact occurs, and every fact read correctly:

| Checked answers | The program is right | The nearest lesson has the right answer |
| ---: | ---: | ---: |
| 32 | 28% | 23% |
| 100 | 50% | 32% |
| 300 | 75% | 44% |
| 1,200 | 93% | 62% |

75% of 32 is 24. Inkling's misread facts will lower that, and the author's cases may be harder or easier than mine. I set the 20 after seeing this table.

**The comparison favors the program in two ways.** Somebody has to name the nine facts, and its lessons come with the true ones. An Inkling that chooses lessons by their facts needs the same.

The script also prints the program's count after 100 and 1,200 lessons, and how often the nearest lesson has the right answer. These decide nothing.

## Step 1, only if step 0 leaves room

**The new way.** One library of 300 checked messages in the A wordings, drawn by 1C from a new secret seed. For each test message, the trees choose six lessons: for each of the three values, the two nearest ones in the leaf where the message's facts fall. Inkling sees them after the short rules and answers at once.

**In order of price, and each part can end it.** The new way needs at least **3 more right of 32** than every rival, on the same messages.

| Part | Rivals | New answers from Inkling |
| --- | --- | ---: |
| a | The program on the same library. The 12 fixed lessons, 13 of 32. The short rules alone, 7 of 32 | 32 |
| b | Six lessons each: the nearest by facts, the nearest by words, the most recent, one for each kind of answer | 128 |
| c | Six lessons each: corrections only, confirmations only | 64, and 300 to learn which lessons are which |

- **Time.** 1C measured 5 to 11 minutes for 32 answers at once. Part a takes that long, and a and b together 25 to 55 minutes. Part c needs about 11 more such rounds and doesn't fit into the hour, so it gets a slot of its own. 1C's minutes come from prompts that all messages of an arm share. Lessons picked for each message are read for it alone and may take longer. Part a will show how long.
- **Showing all 300** would take about 28,000 tokens, at 93 for each of [my practice lessons](g1_practice.py). It isn't in the screen. A later test has to include it, because showing everything [won last time](../lesson_choice/RESULT.md).
- **Part a is the hard one.** The chosen lessons already hold the program's answer. If Inkling only copies them, it can't be ahead. It has to correct the program by the rules, at once, which is what it has been bad at.

## What an hour can see

Simulated: six level rivals with solved messages, plus the short rules alone ([g3_power.py](g3_power.py), [output](g3_power.txt)). The program is not among them. Prompts agree on which messages are easy: the two with solved messages were both right on 9, where chance gives about 5. So the table has two rows for 32 messages.

| 32 messages, a lead of 3 | No gain | +10 points | +15 | +20 | +30 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Prompts agree only by chance | 3% | 19% | 36% | 56% | 87% |
| Prompts agree as strongly as those two | 2% | 22% | 47% | 72% | 97% |

**So this screen can see a gain of 20 to 30 points and will usually miss one of 10.** With 128 messages a gain of 15 would show at least 86 times in 100, but eight arms would take 3 to 6 hours.

## Is there a nearer step?

- **G1: no.** [A thought leaves one wrong answer](G1-SCREEN.md), and at once the same signals have missed three times.
- **G2: no.** The thought is right wherever the facts and code are, and on 2 more. There is nothing to choose between them.
- **G3: yes, and it is free.** The [LoRA](PLAN.md#step-3-one-lora) holds 1,200 checked answers in its weights. That is the way of keeping lessons that [no plan had looked at](../NOT_RUN.md#g3-choose-which-lessons-to-keep). Step 0 prints what the program learns from as many. Set beside the LoRA's first 32 answers, that compares two ways to use the same amount of feedback. It changes nothing in the LoRA's test. But if the program is as good, then the LoRA isn't the only way to do without somebody who writes the rules as code.

## What I need from 1C

One run of `python3 -B g3_count.py AUTHOR KEY.json ONCE HASHES`, where the key is. It checks the published hashes, needs no model and prints counts only. On Mercury the made-up version took 8 seconds.

## Limits

One invented rulebook, messages from sentence patterns, one kind of tree without tuning. The 300, the 20, the six places and the lead of 3 are judgements, fixed before the count. A stop closes choosing lessons for answers at once on this rulebook. It doesn't close G3.
