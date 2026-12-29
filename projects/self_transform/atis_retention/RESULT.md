# Does Inkling answer better without the examples that a small program flagged as harmful?

**2026-12-29. No, and the test stopped early by its own rule. On 12 flight questions, Inkling got 10 right when shown the three nearest solved examples, and 8 right when the flagged examples had been dropped first. Dropping them repaired nothing and lost two.** This ends this way of judging examples on this set. It doesn't show that dropping examples never helps.

| 12 questions, each asked both ways | Every example kept | 39 examples dropped |
| --- | ---: | ---: |
| Right | 10 | 8 |
| The query ran, with other rows | 1 | 3 |
| The query failed | 1 | 1 |
| Cut off, empty or stopped | 0 | 0 |

Eight questions were right both ways, two were wrong both ways, and two were right only with every example kept. In 7 of the 12 pairs Inkling wrote the same query both times.

**How an example was judged.** [ATIS](../atis_supply/RESULT.md) holds people's real questions about flights, each with a reference query. For 270 of the training questions, a small program took the three nearest solved examples, put the new question's values into each one's query, and ran it. An example that was tried at least twice and was wrong more often than right was dropped. That marked 39 of 4,347. Dropping them changes the prompt for 33 of 280 development questions, and the 12 were drawn from those 33.

**The rule was public before any answer was marked.** [The plan](PILOT.md) says to stop unless dropping comes out at least one question ahead on the 12. It came out two behind. If dropping would truly gain 14 or more of the 33, a stop here had at most a 3.65% chance. Fourteen is 5% of the 280. To reach 14 overall, dropping would need 16 more repairs than losses on the 21 remaining questions. Sixteen repairs with no losses, 17 with one or 18 with two would reach it exactly. We don't ask those questions.

## What this doesn't show

- **That dropping does harm.** Two losses against no gain, on 12 questions, can easily be chance.
- **That examples can't be judged well.** Ours were judged by whether a program could reuse their query. Inkling may use an example in another way, as a pattern to change. We didn't test that explanation.
- **How stock Inkling does on ATIS.** The 12 come only from questions whose prompt changes.

## What we would do differently

We took the room for a gain from the small program, which misses 97 of the 280. We hadn't measured Inkling itself. With every example kept it missed only 2 of these 12, so at most two could be gained here. The two figures count different questions, 280 against the 12 drawn from the 33 that dropping changes. The next design should first ask stock Inkling, with ordinary retrieval, the questions that the change can touch. If too few of its answers are wrong, it stops there. If not, those answers serve as one side of the comparison, so the check costs nothing extra.

## Cost and checks

- **One hour of charged work, and it held.** 3,441 of 3,600 seconds, without the waiting between steps: 73 to prepare, learn and check the tokens, 3,366 for the run, start-up included, and 2 to mark. The practice requests didn't fit and were dropped, as the plan says. The run used Jupiter's processor, 47.7 GB of memory at its peak, and read 18,852 prompt tokens beside the shared opening. It wrote 5,771 answer tokens.
- **Each prompt was read with a kept opening.** The reader's check covers one prompt. It isn't proof that a full reading would give the same answers. Both sides were read the same way.
- **Which side a request belonged to was hidden** from the runner by a private order. The host marked once, with the frozen script. A second script, written without the first's code, gives the same totals.
- **SHA-256:** answers `dc6144ca65ee87f81893df5c2c93f5ab8cf09fd888b2e06e4711c14999a411e0`, receipt `29811e64a5a320d69ffbd86d5dd292197ae5565395ad7911ce33043394a59a3e`. The questions and the host's summary are locked in [the plan](PILOT.md#7-preflight-and-draw-price-added-after-launch-before-marking). The source lists no licence for ATIS, so no question, query or answer is published.
