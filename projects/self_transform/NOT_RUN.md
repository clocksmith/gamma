# Tests that we planned and did not run

**2026-12-24. Two designs were too weak to show anything useful, so no model ran.** An independent reviewer read each first version and stopped it. The reviewer also tried to break the case against G2's second version and agreed with it, within the limits given below. Nobody but us has checked G3's second version. This page keeps the reasons, so that nobody plans the same tests again. Numbers marked *simulated* rest on made-up answers. The goals stay [open](README.md#project-goals).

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

**Single-omission ceiling on existing advisory records, added 2026-12-29.** In [lesson_removal/report.json](lesson_removal/report.json) (SHA-256 `dd81551bd4b364b258e599048cd771e64d9f743d1e1a7b7a93603df4dfaa9fc3`), the 32 single-lesson loss events (16 confirmations, 16 corrections) affect 10 distinct requests (`j01-08`, `j01-18`, `j02-10`, `j03-22`, `j04-05`, `j05-15`, `j07-24`, `j12-19`, `j18-16`, `j19-09`). Even an oracle removing the best single lesson per request reaches at most `104 + 10 = 114` of 160, below 120 for [four retrieved examples](inkling_warp_v16/RETRIEVE.md) and 128 for [the full history](inkling_warp_v16/CACHE.md). **Scope:** one omission per request on that plain advisory reader only; it says nothing about joint removal, prompt edits, or weight edits.

**Solved code changes as lessons, 2026-12-29. Stopped on available evidence. No new scan or model run.** The proposed G3 screen, also relevant to G4, needs 50 checked cases to learn from, 40 from other modules and 40 untouched, with both labels in each set. [The earlier search](small_changes/FROZEN.md) found 96 single-function groups and screened 77 after two readers rejected 19. In 23 groups the test distinguished old from new. Even all 96 would fall short of 130. Passing a new test can establish the requested behavior. It cannot establish that a change introduced no bug. Neither can silence in later history. The other 226 groups remain unassessed for this purpose. **What reopens it.** Enough independent changes with both labels checked against a defined behavior.

**Where could learned lessons still win? An audit on paper, 2026-12-29. No model ran and nothing was fetched.** We asked whether every miss in G3 and G4 has one of two causes: the history fits in the prompt and showing all of it wins, or it is large and a cheap program learns it. **That split doesn't hold for the whole record.** On 160 later development requests, [all saved examples got 128 and adding a private reader got 132](inkling_warp_v16/ledger/RESULT.md). [Switching to written rules when uncertain reached 141](inkling_warp_v16/consult/FALLBACK.md), with the cutoff chosen in hindsight. The SQL adapter [tied three fixed examples at 52 of 64](lora_function/quick/sql/cost/RESULT.md). The compact [Swift replacement](lora_function/swift/fresh/RESULT.md) got all 120 transfer questions right but kept only 27% of the adapter's step saving.

**One kind of job is still plausible, and nothing shows that it works:** an organization's own reporting queries, where familiar conventions (who counts, which date governs) meet in new combinations. The shortest history that suffices must be too long for the prompt. A retriever for each clause, a rule summary, and a classifier for each convention with a query builder must all fall short.

**First test, on paper.** Fix a useful net gain `g` in whole correct queries. Among `N` checked development requests, count those whose individual conventions each recur in independent earlier examples but whose combination never appears there. Fewer than `g` such requests rules out earning that gain from new combinations alone. An affordable template matcher scoring above `N - g` rules out that gain anywhere on this panel. **What reopens it.** Such a set of requests. We found none in our published panels.

**The first test ran the same day on a public set, ATIS. No model ran.** [By our two definitions, even a perfect model would end within three questions of the bar](atis_supply/RESULT.md): a cheap program leaves 22 or 23 new combinations wrong, where 25 are needed. If only answers with rows count, it leaves 21 or 22, or 23 if either definition is enough, and 22 are needed. So we don't buy a model run for new combinations alone. The set isn't used up: that program still misses 123 of 463 questions.

**A second test there did run, and stopped after 12 questions.** [Inkling got 8 right without the examples that a small program had flagged, and 10 with all of them kept](atis_retention/RESULT.md). The next design for G3 should first count what stock Inkling misses among the questions that the change can touch.

**Lessons from past bug fixes, 2026-12-29. Stopped on a count; Inkling was never tested.** The plan was relayed to us: repair real bugs from Git history with short lessons from earlier repairs, choose when to ask for help, and judge doubt by comparing two diagnoses. [Eight of 60 pairs had a "teaches" label for the last earlier qualifying fix in the same file](fix_lessons/RESULT.md). We credited one disputed duplicate too, so 9 counted toward the spending rule, which stopped at 10 or fewer. The filter found 1,123 candidates in a public set. How many are fair and runnable here remains unknown. About 750 answers would take about 130 processor hours if all cost as much as [ten real code changes with a thought](small_changes/RESULT.md) on average, loading and checks included. On 90 tasks, the parts on doubt and on asking for help would see only large gains, and they weren't tested on bug fixes. For doubt we looked at saved SQL answers instead: [asking Inkling whether it is right didn't beat plain confidence in the whole answer](error_signals/YES-NO-RESULT.md).

**What choosing among lessons could have won: a second audit on paper, 2026-12-29.** None of these trials established a qualifying win. In two of them, question order and the flagged examples, even picking the better recorded answer each time would have missed the target. We have no further design ready to run.

| Test | Its target | What it got | Best known choice in hindsight |
| --- | --- | --- | --- |
| [One lesson for each job](lesson_choice/RESULT.md) | 3 more than each way of always keeping one, so 91 of 120, and still ahead without any one job | 86; all six shown: 92 | 97 |
| [Corrections only](lesson_removal/RESULT.md), a replay on a plain reader | The 104 of 160 that all lessons get, in fewer bytes | 82 | Not known; 114 when at most one lesson is left out for each request |
| [Mistakes and new answers only](inkling_warp_v16/surprise/RESULT.md) | 128 of 160 later, 371 of all 480, and a quarter less history | 129, 369 and 48.8% less | Not known |
| [A written guide](inkling_warp_v16/notes/RESULT.md) | The 128 of 160 that all examples get | 119 | Not known |
| [Question order](inkling_warp_v16/position/RESULT.md) | 136 of 160 | 126 | 131, choosing the order for each field |
| [Dropping flagged examples](atis_retention/RESULT.md) | 1 ahead on the first 12 | 2 behind: 8 against 10 | A tie at 10 |

The four tests out of 160 use the same later requests, so they aren't four separate jobs. Mistakes remain: 28 of 120 with all six examples shown, and 32 of 160 with the whole history. We don't have a rule that picks the lessons which repair them. A history too long for the prompt is one plausible case, not a condition: in the first row all six examples fit, and the best choice in hindsight still adds 5.

**Before the next design,** ask stock Inkling first, with ordinary retrieval, and reuse those answers as one side of the comparison. How many questions to ask depends on how many the change can reach, on the target, and on the false stop we accept. For long queries like those on ATIS, 12 answers would cost an estimated 32 minutes on Jupiter's processor: the pilot took 0.118 seconds a token and about 7 minutes to start.

**Learning from our own published corrections, 2026-12-30. Stopped because we couldn't establish enough independent cases; Inkling was never asked.** The plan was relayed to us: test G1, G2 and G3 as one loop on recurring work whose answers can be checked. Our reviewers check whether the evidence supports a claim, and this repository records the corrections. Of six kinds of request, four spell out a computation that a script should try first. Two were left: judging a claim, and applying a written rule that needs interpretation.

| Assumed gain over the best rival | Independent cases for 80% power, one goal and one rival |
| --- | ---: |
| 10 points (answers differ on 20%, 75% of those are wins) | 168 |
| 15 points (25%, 80%) | 92 |
| 21 points (30%, 85%) | 55 |

This is a two-sided exact McNemar test at .05 against one fixed rival. Answers differ when one is right and the other wrong.

We count 272 open result pages in 172 folders. A page isn't a separate case: many share the same 16 functions or the same batch. Even screening just one kind (12 cases, plus 12 to confirm), with four examples and 50 lessons, would leave 179 of the 257 pages in our draw. For a gain of 10 points, 94% of them would have to be usable and independent. In the first 20 that we drew, several share a study and at least one makes no claim to judge. No retention rule in the second audit above met its full target, so we have no basis to assume a lead of 15 or 21 points over strong retrieval.

**What would reopen it:** enough independent checked work for a specified comparison. Allowing 78 cases for one kind's screen, confirmation, examples and lessons, the three rows above need 246, 170 or 133 cases. A smaller study needs earlier evidence for the gain and the rate of differing answers that it assumes. We didn't measure whether Inkling finds these questions hard. *Later the same day we [counted public bug trackers](routing_supply/RESULT.md) instead. None met all our rules.*

## G3: taking a lesson's traces out of a conversation
**2026-12-31. Parked. No test of this has run, and none is planned.** The question: after a lesson turns out to be wrong, can Inkling carry on a conversation as if it had never seen it?

**What is shown.** [Taking one example out of a job](lesson_rewind/RESULT.md) gave exactly the state of a fresh rebuild without it, in 20 of 20 trials. Putting it back gave the original state again. The partner job stayed the same each time.

**What isn't.** Replies that Inkling already gave stay in the visible conversation. A reply that leaned on the wrong lesson can still steer later ones. In that study none of the 20 answers changed, so it couldn't show such a trace. Exact removal of the lesson says nothing about this.

**The simple rival.** Rebuild the conversation from its text, without the lesson, and ask every reply again from the first one that came after it. That removes the lesson's direct use and every reply built on it. The person's own later messages stay as they are, and one that quotes a bad reply would still carry it. A cheaper way would have to match this.

**What reopens it.** A real conversation in which a wrong lesson changed a reply and a later answer depends on that reply. It would also need the owner's yes for a run of Inkling.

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

## G1: small code changes that we make up
**2026-12-27. The idea was to write short code changes ourselves, with a program that knows every right answer. We don't run it. A free thought costs more than we allow a first screen, and a pass with a short one would only earn a plan to measure a gain that no test of ours has shown.** Inkling was asked nothing.

**The first plan.** Eight families of changes to one function in a short file, 24 requests, and a free thought. It was forecast at 2.3 to 3.3 hours of processor. A pass would have led to a test of 14 to 180 hours at a supposed gain. [The last test](error_signals/RESULT.md) measured a gain of .005 in AUC.

**The second plan.** Twelve requests, and a thought that the runner closes at a fixed length. It had two budgets and a rule:

- **Time:** 45 minutes for all three launches (with the thought, at once, and second asks), with every limit reached.
- **Price:** 4 minutes or less for each silent miss. Only the launch with the thought is counted, with its loading.
- **Rule:** with the thought at least 4 right, at least 3 silent misses in at least 3 families, and 2 more right than at once.

These are the longest thoughts that fit, in tokens, with a whole file in a request of 400:

| What Inkling writes | Seconds a token written | In 45 minutes | If 3 silent misses have to pay for it | If there are 4 | If there are 5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| The whole function | 0.172 | 207 | 46 | 163 | 279 |
| The same | 0.25 | none | none | 79 | 159 |
| Only the changed expression, at most 32 tokens | 0.172 | 606 | 114 | 231 | 347 |
| The same | 0.25 | 381 | 67 | 147 | 227 |

**So the budgets can be met, with a thought of 64 tokens. The reviewer found both forms:**

| Longest answer | Silent misses needed | Minutes with the thought | For each silent miss | All three launches | For each silent miss, all charged |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 32 tokens, the changed expression alone | 3 | 11.84 | 3.95 | 29.12 | 9.71 |
| 127 tokens | 5 | 16.59 | 3.32 | 43.37 | 8.67 |

**Why we don't run either.**

- **The gain is unproven at the full cost.** A pass would only earn a plan to measure a gain that three tests haven't shown. The budget's 4 minutes also leave out the answers at once, the signals and the grading.
- **A pass would be weak evidence.** If 3 silent misses are enough and the twelve come from four families, the pilot passes 19 and 21 times in 100 in two scenes where the thought helps nothing. It passes 65 times if a thought of 64 tokens does as well as the ten's finished ones, two thirds right and one third silent, and nothing is right at once. If 3 in 10 are right at once, that falls to 56.
- **Most thoughts would probably be broken off.** The host counted earlier ones: of 64 on [a shop's rulebook](house_rules/RESULT.md) none closed within 192 tokens and 2 within 256. Of the ten real changes, none closed within 256. Shorter requests may need less, which nobody has measured. G1 could be tested on thoughts of a fixed length too, but that is another question than the one the ten opened. In [an earlier test](lora_function/swift/more/RESULT.md) on other work, stock Inkling was right 238 times in 240 with a free thought, and 131 and 152 times when it was closed after 60 and 80 tokens.
- **Our families would have to be written anew for the shorter answer.** In 300 draws of each, the true functions of only one of the eight change a stretch of 32 tokens or fewer. The others change 46 to 127. A shorter edit with the same effect may exist.

**What reopens it.** Both of these: a gain of internal signals over ordinary ones that is believable, because it was shown on answers that exist, and a whole cost within reach, with the rival's answers, the signals and the grading. Speed alone doesn't do it: at 4 times the slower speed, a thought of 1,400 tokens still costs 5.0 minutes for each silent miss, if one reply in three is one.

*Limits.* Every minute is a forecast. Reading at 0.053 seconds a token was measured in both runs of the ten. Of the two writing speeds, 0.172 is the slow end of earlier runs with 12 side by side, and 0.25 is from the first run of the ten, with six. The chances are *simulated* scenes with independent replies and no cut answer. Requests of one family are alike, so the real ones are less certain. [The script](small_changes/pilot.py) and [every row](small_changes/pilot.txt) are published. The first plan's families and checker aren't. The reviewer found three kinds of fault in the first plan's scripts, and they weren't mended: a boxed number passed as a plain one, some misses that show were counted as silent, and swapped files of the two ways could turn a stop into a pass.

## G1: facts from memory
**2026-12-27. Untested, because of its cost against the gain we expect. No question was fetched and no model ran.** [The audit](error_signals/AUDIT.md#facts-from-memory-untested) has the numbers.

**The plan.** 400 public trivia questions, answered at once. A probe on Inkling's states joins a fit of all ordinary numbers, whole subjects are held out, and the extra wrong answers found in 100 reviews decide.

**Why not.** In a published study, a probe added to one confidence number changed the AUC by -.006, +.017 and +.030 on three refined sets of short answers. We expect no more than .03 over our stronger rival. *Simulated*, an hour's screen opens 6 to 19 times in 100 at a gain of .02 and 27 to 45 times at .04. So a stop would have been likely even if the gain is real.

**What reopens it.** A costed design that can resolve gains this small, or marked answers with saved states that already exist. The idea isn't refuted. A later read-only feasibility check ([Gate 0A](error_signals/GATE0A.md)) re-verified both this trivia candidate and finished-thought coding / MBPP against GPU parity (`LIMIT = 0.05`, uncleared), review-budget sensitivity, and full-lifecycle costs, keeping the spending stop in place.

**2026-12-29. STOP on the costed multi-budget redesign. No model ran and nothing was fetched.** [The synthetic fit check](error_signals/facts_fit.py) ([output](error_signals/evidence/facts_fit.txt)) replaces the single 25% review share with the average of catches over four shares fixed beforehand (10, 20, 30 and 40%, with no observed loss at 25%). A pass would not by itself prove a win at 25%.

**Why it still stops: two scenarios, and nobody has measured which is nearer to Inkling.** With an ideal `+.030` AUC gain over a known ordinary score (0.75 AUC, 35% wrong), the outcome depends on how much of the error signal the 64 kept directions hold:

- **If the 64 kept directions hold all of the signal:** fitted on 1,500 answers (30 subjects), the realized gain is `+.0188`, and the full confirmation rule (exact paired subject sign-flip test at `p <= .05`, leave-one-subject-out stability, pooled lead over ordinary and four weaker rivals, and no loss at 25%) passes **68.3%** of the time on 1,600 unseen answers and **92.1%** on 3,200. At 1,600 the two equal-performance controls passed **4.2%** and **4.5%**, and unfitted ideal scores passed **84.7%**. The sign-flip test assumes independent, symmetric subject differences when there is no gain.
- **If the signal lies in no favoured direction:** choosing 64 directions by PCA variance on two 2,304-wide states (as [signals.py](error_signals/signals.py) does) keeps **1.64%** of the signal energy, and the rule passes **1.05%** of the time on 1,600 answers and **0.95%** on 3,200 (**2.0%** and **3.5%** even with the true projected direction).
- **The one-hour pilot (360 answers, 12 subjects) cannot settle where Inkling lies:** even when the 64 directions hold all of the signal, `+.030` shrinks to `+.0081` and passes **43.3%** of the time, against **28.1%** when two fitted scores are equally good (**9.3%** at zero signal).

These are scenarios and not bounds on Inkling. Paying for the full run would be a bet on that unknown. This does not show the test is impossible or that knowing the direction beforehand is necessary.

**Prices for fixed counts** (not minimums; three disjoint splits at [Gate 0A](error_signals/GATE0A.md)'s 55 steps a request): **6.61**, **8.53**, and **12.37** processor hours for 2,660, 3,460, and 5,060 answers (360 pilot + 1,500 fit + 800, 1,600, or 3,200 confirmation), or **11.43** hours for 1,500 fit and 3,200 confirmation without the pilot.

*Limits.* Made-up Gaussian scores with a known ordinary score, fixed shrinkage tuned for `+.030`, and 64 whitened coordinates holding all signal in one direction before the PCA check; kinder than raw model states, and neither alias noise nor runtime is simulated.

**What reopens it (updated 2026-12-29).** A costed design able to resolve small gains, or existing marked answers with saved states. For this PCA design, independent evidence about how much error signal survives projection would inform that estimate.

## G1: does an answer hold when the weights shift a little?

**2026-12-31. Dropped before any model ran. An hour is too short to tell a useful gain from luck.** This was a new signal: all our earlier ones came from one unchanged model. The idea itself isn't refuted.

**The plan.** Inkling reads the 1,217 saved and marked SQL answers again, a few times, each time with small random shifts of its weights. A wrong answer might lose more of its log-probability than a right one. The rivals are the best ordinary fit, and as many extra readings with the examples in another order and the weights untouched. In [a published study](https://arxiv.org/abs/2502.03799), noise inside the model raised the AUROC by 0.02 to 6.65 points. It sampled ten answers per question, on other tasks and against simpler rivals.

**The price.** By the times of [the old run](error_signals/RESULT.md#cost), we project 95 to 119 minutes on the processor for one reading of all answers. Two shifts and two readings for the rival make over six hours. An hour covers about five of the 36 databases, before loading.

**What a test could see.** *Calculated from a made-up model, not observed.* The lead is the number of extra wrong answers found, against one fixed rival with as many reviews. Each database gives two swaps between the two review lists. Without a gain, a swap counts +1 or -1 with probability 13/72 each, else 0. With a true lead of G over all 36 databases, each swap is a sure +1 with probability G/72, and otherwise behaves as before. The first figure takes the two swaps of a database as independent, the second takes them as always equal:

| Databases | Lead that counts as a pass | Passes without any gain | Passes if the true lead is 15 over all 36 |
| ---: | ---: | ---: | ---: |
| 5 | 2 | 21 or 35% | 61 or 65% |
| 5 | 5 | 1 or 3% | 13 or 17% |
| 36 | 8 | 7 or 17% | 91 or 84% |
| 36 | 13 | 1 or 4% | 67 or 60% |

[The last G1 test on these answers](error_signals/RESULT.md) gained 1. We had expected a small gain here too, so six hours weren't worth it either.

**A cheaper form fails on the price as well.** The length of the gradient of the answer's log-probability gives the spread for very small, even shifts in one reading and one step backwards. With the shared text held fixed, we project 2.5 to 3.3 hours for all answers, plus the rival's readings. It also misses the mean change and any switch of experts. And it would still see only a large gain.

**What reopens it.** A reader that is much faster, or a reason to expect a lead of 15 or more. The 1,216 fresh questions stay closed.

## G1: superseded values in real code
**2026-12-27. Stopped on supply by a free count. No model ran.**

**The plan.** Code in which a later write replaces an earlier value. Inkling may name the old value with confidence, and an internal signal might show it.

**Why not.** The reviewer asked for 180 different families of code, fixed before the count. The Python files of a public set, [CodeSense](https://arxiv.org/abs/2506.00750), hold 308 tasks on functions, 21 of them with one signed integer as the answer. They also hold 1,861 tasks on blocks, 217 with such an answer, from 151 functions. That is at most 172 bodies before any finer filter.

**What reopens it.** Nothing is searched for. A set that is known to hold enough such code would.

## G4: the repair kits, answers from looked-up passages and a training run
**2026-12-27. Closed after the screen, as a decision on spending. Neither ran.** [The page for the arms](kits/ARMS.md) has the numbers.

**The plan.** [The screen](kits/SCREEN.md) would have dropped the made-up catalog at 30 of 32. Stock Inkling as reader, with a program behind it, got 29, so the frozen rule said to go on. Next came two arms in which Inkling answers from looked-up passages, at once and with a thought. After them an adapter could have been trained on the catalog's solved cases.

**Why not the arms.** They can only raise the bar for an adapter. No result of theirs shows that an adapter is accurate enough, serves more cheaply, or gets enough requests to repay its training.

**Why not the training.** An adapter would save about 4 seconds a request, or about 1 against a shorter answer form that nobody has tried. In a scenario with 11,010 rows at 3.2 seconds, one pass takes 9.79 hours and is repaid after 8,808 or 35,232 requests.

**What this doesn't show.** The stop at 30 was missed. The decision came after the marks, and it says nothing for or against an adapter.

**What reopens it.** A reason to expect that many requests, and a sign that an adapter can recall about 3,000 kit numbers nearly without a miss.

## G4: the full classifier on Inkling's states
**2026-12-27. Untested, as a decision on spending.** It is the last try of [the screen on customer messages](intents/SCREEN.md).

**The plan.** A linear classifier on stock Inkling's states, fitted on all 9,640 solved messages. A reduced fit on the first 1,968 comes before it.

**Why not.** At 30 of 32 or more the reduced fit would stop the idea by itself. Below that, no mark of the full classifier would change what we buy next. It needs eight more runs, about 3.5 hours. After it would come training, at least 8.6 hours for one pass, and we wouldn't fund that: in the planning scenario an adapter gets 93.75% right, and the next entry's rival is published at 93.36%.

**What it leaves open.** How good the full classifier is. By the screen's plan, nothing advances to training without it.

## G4: a classifier on fixed sentence encoders
**2026-12-27. Untested, because it needs a download.** Downloading a model is the owner's to allow.

**The plan.** Two small published encoders turn each customer message into numbers and stay as they are. An ordinary classifier is fitted on those.

**Why it matters.** In [the set's paper](https://arxiv.org/abs/2003.04807), table 3, this gets 93.36% of the official test, and a BERT trained on all examples 93.66%. So it is a cheap rival that an adapter would have to beat, and we haven't tried it.

**What reopens it.** A plan to train on these messages, and the owner's yes to the download.

## G4: reversible changes against LoRAs on the messages already read
**2026-12-27. Not run, for two reasons.** It was proposed in [the fourth audit](lora_function/AUDIT-4.md).

**The plan.** [An earlier study](inkling_warp_v11/route/README.md)'s two reversible changes of the output rows, against its LoRAs of equal size, on the 2,000 states that the reduced fit has read. It needs no new reading.

**Why not.**

- **No outcome changes the next step under the written rule.** A change of the output rows can only tie a classifier on the same states. The study's own plan says: "Without a material advantage against the strongest matched alternative, the most this establishes is a scoped low-rank comparison."
- **It would spoil a sealed panel.** That study drew [its transfer panel](inkling_warp_v11/route/PUBLIC.md) from the same training file as our states. Running its method on those messages would open the panel for that method.

**What reopens it.** Nothing. If the owner counts such a skill for G4, the sealed panel itself is the next test.

## G4: a dictionary program for rhyming verse
**2026-12-27. Not run, because no result could change the next step.** It was the first screen for the nearest candidate in [the fourth audit](lora_function/AUDIT-4.md#the-nearest-candidate).

**The plan.** On [the 24 published orders](verse/RESULT.md), stock Inkling lists words on the subject. A program with the pronouncing dictionary offers rhyming sets. Stock then writes four drafts, and the marker picks one. At 14 or more right, which is what a thought got of 23, verse would end for G4. At 13 or fewer, one adapter that keeps a short worked thought would get a plan.

**The price.** About 26 minutes if the four drafts share one reading of the prompt, and 56 if each reads it again. Loading takes 2.5 more. These are estimates, for 620 tokens read and 280 written an order.

**Why not.** Under the rules in force no adapter could follow, whatever the program got. [The second audit](lora_function/AUDIT-2.md) sent the goal to the owner and not to another LoRA. The owner then allowed new kinds of change for knowledge too large to fit in a prompt. An order for a poem fits, and stock already knows the sounds.

**What a count without a model says.** With two examples in the prompt, [114 of 125 lines](verse/lora/RESULT.md) had the right length. Suppose that the program's end words always rhyme, that stock always uses them, that nothing else goes wrong and that lines fail independently. Then one draft gets about 15 of 24 right, and the best of four about 23. This is a generous scenario and not a forecast.

**Whether the dictionary can supply the rhymes.** A second count without a model says yes for 23 of the 24 orders. A second reader hasn't repeated it. An order passes if two of its own words, in different sounds, each rhyme with at least 4 other common words, where common means one lowercase token in Inkling's tokenizer, 10,181 words. With half as many words 19 pass, and with a wider list of 32,468 all 24. The demanded word itself has 4 or more rhymes in 15 orders. This doesn't show that the rhymes suit the subject, or that stock can write good lines to them.

**What reopens it.** The owner allows an adapter that shortens the thought on verse. The 128 blind orders stay closed.

## G4: one hour on a graphics chip for shader repair
**2026-12-28. Not run: nothing shows that it fits in an hour, and four things that it needs aren't ready here.** It was asked for through a relay that we couldn't confirm at its source. No limit of the owner's changed with it.

**The plan as relayed.** One screen of an hour on a graphics chip, on real held-out shader writing or repair. A compact specialization that can be switched in and out runs against stock Inkling with a thought and with examples, at an equal budget. The score is independently verified working shaders for each second of the chip. Training, installation, removal and every run are counted. If it fails, this line of work is parked with a scoped result.

**Why no fit within an hour is shown.** On [64 repairs](wgsl/prompts/RESULT.md) stock got 45 at once, 52 with three looked-up repairs and 59 with a free thought. The prices are those of [the small graphics chip above](#g4-several-adapters-on-one-inkling-and-the-sql-lora-at-full-cost): 0.0275 s for a token read, 0.25 s for one written and 3.6 s to start an answer. They are an extrapolation, not a measurement on the chip that would be used.

| Way | Right of 64 | Seconds each | Right in 1,000 s |
| --- | ---: | ---: | ---: |
| Stock at once | 45 | 39.1 | 18.0 |
| Stock with three looked-up repairs | 52 | 60.9 | 13.4 |
| Stock with a free thought | 59 | 231.9 | 4.0 |
| A hypothetical adapter with every repair right at once, at stock's length | 64 | 39.1 | 25.6 |

- **That hypothetical adapter leads stock at once by 42%, before its training is counted.**
- **If training took half an hour, it would repay after 109 requests** for that adapter, and after 148 for one as right as the free thought. How long training takes on a graphics chip isn't known.
- **One hour doesn't hold that.** With two arms each has 30 minutes, which is about 46 requests for stock at once. The hypothetical adapter matches it only if its training took under about 534 seconds, before any overhead.
- **The one shader adapter we have** took about two hours to train on a processor.

**What it needs, and none is ready here.**

- **A graphics chip that is cleared.** [Our own page](lora_function/QUICK.md) says that no graded round runs on the graphics chip yet. Its check of whole answers failed one rule on 2026-12-24 and is still open.
- **A trainer for a graphics chip.** Every adapter here was trained on a processor. [The reader for a graphics chip](lora_function/device.py) has a slow path that carries gradients, and no trainer uses it.
- **New real tasks.** The sealed shader tasks [stay closed](wgsl/prompts/PLAN.md). The [whole shaders](wgsl/programs/PLAN.md) and the [weak-spots requests](weak_spots/PLAN.md) are published and can't serve a blind test later. A count by commit title found 46 shader fixes in code of our own. They are leads and not tasks: none was opened.
- **A candidate.** With two faulty tasks corrected, [the one shader adapter](wgsl/lora/RESULT.md) repaired 10 of 24 without notes and 12 with them, against 7 and 11 for stock. Every arm missed the 14 that its rule asked for, and thinking solved 15.

**What would change this.** Three choices that stay with the owner: the chip, whether training may be shared over a stated number of requests, and the source of the tasks. If the source is our own fixes, the first step would be a count without a model of how many of the 46 a program can check.
