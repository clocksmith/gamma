# Tests of G2 and G3 that we planned and did not run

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
