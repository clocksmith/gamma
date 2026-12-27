# Tests that we planned and did not run

**2026-12-24. Two designs were too weak to show anything useful, so no model ran.** An independent reviewer read each first version and stopped it. The reviewer also tried to break the case against G2's second version and agreed with it, within the limits given below. Nobody but us has checked G3's second version. This page keeps the reasons, so that nobody plans the same tests again. Numbers marked *simulated* rest on made-up answers. The goals stay [open](GOALS.md).

## G2: take or leave the reply of an outside model
**The plan.** Inkling writes one SQL query at once. A quarter of the requests, the most doubtful, go to a local Qwen model. Inkling reads the reply and chooses whether to use it.

**Why not.** Choosing wins only what always adopting loses. If the helper repairs *a* answers and spoils *b*, always adopting gains *a − b* and a perfect choice gains *a*. Never adopting gains nothing. So the most to win is the smaller of *a* and *b*.

[G1's counts](error_signals/RESULT.md), for databases without a record: a quarter of 1,217 requests is 304. Of these 189 are wrong, but 85 of them fail or return nothing. That shows without a choice, so 104 wrong and 115 right ones are left.

| Helper, as a guess | Repairs | Spoils | Most to win, of 1,217 | On 286 new questions |
| --- | ---: | ---: | ---: | ---: |
| repairs 75%, spoils 6% of all right answers | 78 | 19 | 19 | 5 |
| repairs 60%, spoils 10% | 62 | 32 | 32 | 8 |
| repairs 60%, spoils 20% | 62 | 64 | 62 | 15 |

Doubtful right answers count as spoiled 2.8 times as often as others, as in [readouts](readouts/RESULT.md) and [coda_skip](coda_skip/RESULT.md). Five hours on our computer hold about 286 questions if the helper thinks first. A good helper leaves nothing to choose. A poor one loses to Inkling thinking for itself at the same price. *Simulated*, the plan passes at most 11 times in 100.

**How far this goes.** It covers taking or leaving a reply, on Spider SQL written at once, with the same requests sent out for every side, Qwen3.6 35B A3B or Qwen3.8 27B, and five hours. It does not close G2.

**What is left.** Choosing **whom** to ask has more room. Confidence puts 189 of 349 wrong answers on its list. *Simulated*, a list with 250 would pass 56 times in 100, if the helper repairs 60% and spoils 10% and a thought of Inkling's repairs 30%. So the next test asks Inkling twice, as G1's plan says.

*Added the same evening:* that test isn't run either. [Agreement with a second, stronger model](second_model/RESULT.md) improved the list by 25, not enough for a fair chance in a later test.

## G3: choose which lessons to keep
**First plan.** Lessons are checked answers on the same database, shown in the prompt. Inkling keeps the ones that help it on other checked answers.

**Why not.** All 13 to 24 lessons of a database fit in about 1,000 tokens, which are read once. Keeping all costs about 70 tokens a request, choosing 119 or more. Earlier, keeping everything beat [one lesson for each job](lesson_choice/RESULT.md) and [corrections only](lesson_removal/RESULT.md). The cheap first step alone, keeping all against none, would have passed 19 times in 100 with no gain at all (*simulated*), and a pass would not have touched the goal.

**Second plan.** Twelve clients with long histories, rules for the form of a report, and rules that change on the way.

**Why not.** We mark a rule by running a rewritten query. So a program for that rule exists, and it does the job without lessons. Among lessons, a plain rule is nearly as good as anyone can be: for each setting, keep the newest lesson that still holds. *Simulated*, it shows the right form on 96.5% of later requests, where 98.3% is the most that can be known.

**What would reopen it.** A real job with hundreds of checked answers, whose rules depend on meaning. For example: people in capitals, places as stored. Or lessons kept in the weights and not as text, which no plan here has looked at.

## G4: several adapters on one Inkling, and the SQL LoRA at full cost
**2026-12-26. Two ideas ended on paper, before any model ran.** Both say that a prompt makes Inkling read more, and an adapter doesn't. We priced that with finished runs.

| Price of one token | Read | Written | Read for the price of one written |
| --- | ---: | ---: | ---: |
| Jupiter's processor, 12 questions at once | 0.044 s | 0.131 s | 3 |
| Mercury's graphics chip, one question | 0.023 to 0.032 s | about 0.25 s | about 9 |

**The SQL LoRA.** In [round 2](lora_function/quick/sql/RESULT2.md) it got 109 of 128 right, and a prompt with three looked-up examples 104. Both write about 32 tokens. The prompt reads 151 tokens more for each question, not counting the sentences on the form, which can be kept.

| The LoRA saves, in seconds for each question | Tables read once for each database | Tables read for each question |
| --- | ---: | ---: |
| On the processor | 46% | 22% |
| On the graphics chip | 24 to 31% | 15 to 17% |
| On the graphics chip, with the 3.6 s that every answer needs to start | 22% | 14% |
| The same, against one looked-up example and not three | 8% | 5% |

**Why not.** We had asked for a saving of 25%. It holds on the processor and is a matter of bookkeeping on a graphics chip, where people would use it. Nobody has asked Inkling with one looked-up example. If that is nearly as right, the saving is gone. So round 2's decision stands, and 128 new questions stay unasked.

**Switching between two skills.** The [state-tracking file](lora_function/state/examples/RESULT.md) saves 7% on the graphics chip against solved examples that stay in memory, and 38% if they are read again each time. The examples never change, so a fair rival keeps them. That takes about 214 MB for 1,412 tokens, against half a megabyte for the file, but a disk can hold it. So a run that switches back and forth between these two would mostly measure how the prompt is kept.

**What is left for an adapter.** Not reading, but **a thought it makes needless** or **answers that a prompt can't get**. A thought of 106 tokens costs about 26 seconds there, and eight solved puzzles read afresh about 10. [Odd-one-out](odd_one_out/CHEAP.md) tests exactly that.

*Corrected the same day:* the 25% was our own cutoff, and [the method for G4](SPECIALIZATION.md#replace-one-specialist) says that it is no requirement. Odd-one-out and [verse](verse/lora/RESULT.md) have also missed since. So [the SQL LoRA is asked after all](lora_function/quick/sql/cost/PLAN.md), with one looked-up example among its rivals. *And answered:* [three fixed examples do as well for the same price](lora_function/quick/sql/cost/RESULT.md). Switching stays unrun.

*Limits.* The prices on the graphics chip come from 153 prompts of 61 to 321 tokens on a Mac with 16 GB, where the experts are read from the disk. A larger graphics card reads much faster, which helps prompts. An independent reviewer found two faults in our first count and asked for this price check. It hasn't read this page.

## G1: small, real code changes
**2026-12-27. The first design wasn't run: under its limit on the answer's length, at most 21 of the changes we looked at were usable, where 44 are needed. Going on without that limit left ten. [A smaller test](small_changes/PLAN.md) on them has run, and [it passed](small_changes/RESULT.md), which earns a count of a public source.**

**The plan.** G1 needs work that still leaves many wrong answers after a thought. In the [twelve kinds of work](weak_spots/RESULT.md) searched first, each request settles everything its check looks at, as [their contract](weak_spots/CONTRACT.md) asks. The message of a real commit often leaves things open. So Inkling would get a file as it was, the commit's message and the name of one function, and write that function anew. The commit's own test would mark it. A short test on 12 changes was to come first, and then a full one on 32 others. Together they need 44.

**The count,** in eleven of the owner's other repositories, which we don't name:

| Changes | Count |
| --- | ---: |
| Commits that change one source file and a test | 1,266 |
| And the source file has at most 12 kB | 490 |
| And it existed before | 407 |
| Groups of linked changes among these. One change of each was looked at | 322 |
| And the whole change to the file lies inside one named function, in JavaScript or Python | 96 |
| And the new function has at most 1,000 bytes, our stand-in for fitting the planned limit of 500 tokens for an answer | **21** |

The other 226 groups: in 177 the script found no one named function that holds the whole change, 42 are in another language, and 7 also change a comment outside it.

**Why not.** The 21 are too few before any test has run and before anybody has read whether the message is fair. Both checks could only take more away. The 12 for the short test were also to have file and message of at most 4,000 bytes together. Of 79 such groups, 17 change one function, and 4 of these have at most 1,000 bytes.

**What this doesn't show.** The count says nothing about how well Inkling makes real changes. **That idea was untested when the search ended.** It ended for these repositories and this form: one whole function, a short answer, a test in the same commit. Longer answers would leave more: 41 groups at 2,000 bytes and 56 at 3,000. They also cost more time. **With no limit on the function's size,** 12 of the 17 small groups, and 44 of the 96 in all, would have to pass both checks. We hadn't counted how many do when the search first ended.

**A new decision, the same day: go on without the limit on length.** That limit is a matter of processor time, not of supply, and the processor was idle. So we began the count, still asking Inkling nothing and running no test. Two readers judged whether a request is fair: the commit's message, read with the file as it was, settles what the commit's test asks of the function, and doesn't contain the change. Each read alone and knew neither these rules nor which row a group belongs to.

| Read | Groups | Fair by both readers | Fair by one only |
| --- | ---: | ---: | ---: |
| A uniform draw from the 96 | 20 | 10 | 1 |
| Every small group, with file and message of at most 4,000 bytes | 17 | 6 | 0 |

Two groups are in both rows. On the one group that only one reader called fair, nobody has decided. The rules were fixed before this reading. An earlier reading had begun on a list that favoured larger groups. It was stopped before any verdict was written, and the 96 were then shuffled by themselves. At most 5 fair of the 20 would have ended the search; if 44 of the 96 were fair, that would happen 3 times in 100. With 10 it stays open. The short test in its one-hour form needs 12 small groups and is out, because at most 6 are fair. So what goes on needs longer files than planned, or another design, and its plan has to be made anew. **What followed.** The script's faults were mended, and it screened the 77 groups that the first reading hadn't rejected. It refused at least 27 for their test files alone, and ran the tests of the others with the old and the new function. Ten groups were left that are fair to both readers, that their test tells apart and that fit the reader's window. That is far from the 44 of the first design. A smaller test, for 10 to 12 groups, had been planned before this last count. Its pass earns only a count of a public source. It ran the same day and passed: with a completed thought 4 of the ten passed their commit's tests, against none confirmed at once, with 2 silent misses and 4 replies unknown ([result](small_changes/RESULT.md)).

*Limits.* A script of ours made the last two rows of the table and the reasons. It is now [published](small_changes/marker.py). On made-up repositories a reviewer found faults in it in three rounds. All arose while it ran tests or read a reply, and none in the part that made these counts. They are mended, and the reviewer passes it for a test in which a person also reads the test files and every reply. For all 96 groups where it found one function, every line that the commit changes lies inside that function. Its 177 refusals weren't checked, so it may have missed some. Only one change of each group was looked at; another may qualify where that one doesn't. The two readers are sessions of one language model with the same instructions. They gave the same verdict on 34 of the 35 groups, and in all four readings on 79 of 83.

## G1: a count of fresh public code changes
**2026-12-27. The pass on [ten real code changes](small_changes/RESULT.md) earned a free count of public ones. We don't run it, because the test of 44 requests that it was planned for is far too small for a test of G1.** Nothing was fetched from any public repository, and Inkling was asked nothing.

**The plan.** Look at one fresh change from each of up to 20,000 public repositories, with checks that run none of their code. About 18,000 were to count, and the rest were for development. From 203 changes left, a larger test of 44 requests was to be worth planning.

**Why not.** G1 asks whether internal signals catch more wrong answers than ordinary confidence does. Only silent misses count for that, because an open one shows without any signal. With a thought, 2 of the ten were silent misses. At that rate one costs 5 requests and 52 minutes of processor, so 44 requests give about 9. We summed what a test needs if it reviews a quarter of the finished replies and passes 80% of the time when there is a gain:

| Supposed gain, in AUC | Silent misses | Requests | Hours with a thought |
| --- | ---: | ---: | ---: |
| .75 to .80 | 260 to 480 | 1,300 to 2,400 | 225 to 416 |
| .75 to .85 | 65 to 110 | 325 to 550 | 56 to 95 |
| .75 to .90 | 32 to 48 | 160 to 240 | 28 to 42 |

**These rows are scenarios, not minimums.** *Simulated*, with normal scores for each reply. The first number of each pair supposes that the old and the new score correlate at .85, the second at .50. So with a rise from .75 to .85, 65 and 110 silent misses gave about 80%. At our pace that is 325 and 550 requests, or 56 and 95 hours.

**[The last test](error_signals/RESULT.md) found a gain of .005, from .806 to .811.** That is a tenth of the gain in the first row, and a twentieth of the .10 in the second.

**The planned test of 44 requests gives about 9 silent misses.** With so few, the test would have to ask for three more caught. With a rise to .85 it passes 5.1% or 10.1% of the time, and without any gain 0.5% or 2.3%.

To match the 349 wrong answers of the last test, it would take 1,745 requests and 302 hours.

**Supply looks no better.** Both guesses are illustrations.

- By our private count, 1 in 4.6 of what the count finds might be usable. That mixes rates measured at different steps.
- The reviewer's guess is about 14 usable changes in 18,000 repositories. It supposes that one push in ten changes one source file and a test. The rest is our own yield, ten from 1,266 such commits. The tenth is a guess.

**It isn't cheap either.** The public archive of pushes no longer lists commits, so every repository has to be asked by itself. The plan allowed up to 110,316 requests to GitHub and 12 GB.

**What reopens it.** A supply and a processor budget that are both within reach, at a gain that has been shown. A faster reader alone isn't enough: the plan's last step checked at most 300 changes, which is about 65 usable ones by the first guess. A larger gain alone isn't either: with a rise of .10 in AUC, the second row still asks for 325 to 550 requests.

*Limits.* Only two numbers are measured on this work: 104 minutes for ten requests, and 2 silent misses among them. Everything else in the sums is supposed. [The script](small_changes/need.py) and [every row](small_changes/need.txt) are published. The reviewer's own simulations found 79 to 82% where the table says 80%. The sums are kind: requests are independent, there is one rival, the cutoff comes from made-up scores without a gain, and the time to read signals and to grade is left out. The number needed was searched as if power only rose with it. It dips wherever the cutoff goes up by one: in the reviewer's own run at a correlation of .50, from 85.6% at 119 silent misses to 80.0% at 120. The rate of silent misses comes from ten requests, 2 of the 6 with a finished thought, and could be far off. A paired test of the AUC itself would need fewer, 70 to 215 in the first row, but G1 asks about wrong answers caught.
