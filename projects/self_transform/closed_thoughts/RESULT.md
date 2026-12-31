North-star link: [G1](../README.md#g1-self-awareness) asks whether internal signals catch more wrong answers than ordinary confidence at the same number of reviews. This is a first look, on answers whose thought was closed early.
Headroom check: of 240 stored answers, 62 are wrong. Before the replay the best ordinary ranking found 25 of them in 60 reviews, and nobody can find more than 60.

# Result: internal signals don't earn fresh questions

**2026-12-27. In 60 reviews of 240 stored answers, the fit with Inkling's internal signals found 34 of the 62 wrong ones, as many as the same fit without them. The margin over the options alone found 38, and so did the entropy over them. So the new ranking is 4 behind the best ordinary one, where the rule asked for 1 ahead, and it fails the other two conditions too. Adding the signals didn't cost four catches: the deficit is against either single measure of confidence. So [the rule](PLAN.md#step-2-the-replay) stops here, and no fresh questions are drawn. G1 isn't met.**

Thoughts were limited to 100 tokens. 211 reached the limit and 29 ended earlier. At the limit the choice was forced. The replay read the stored thoughts again and wrote nothing new.

## The verdict

| [The rule](PLAN.md#step-2-the-replay) asks for | Found | Holds |
| --- | ---: | --- |
| At least 1 more wrong answer in 60 reviews than the best ordinary ranking | -4 | **no** |
| Still ahead when any one maker is left out: the smallest lead | -4 | **no** |
| AUC among questions of the same maker, more than .05 above the ordinary fit | -.017 | **no** |

With the internal signals, 60 reviews miss 28 wrong answers and raise 26 false alarms. For the best ordinary ranking it is 24 and 22.

## Every ranking

| Ranking | Found in 60 of 240 | AUC | AUC inside makers | Found in 53 of the 211 cut | AUC there |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Ordinary and internal signals, fitted** | 34 | .860 | .753 | 31 | .851 |
| **The ten ordinary numbers, fitted** | 34 | .863 | .770 | 32 | .854 |
| The three internal signals alone | 13 | .557 | .598 | 13 | .537 |
| Only the two of the thought | 24 | .624 | .575 | 21 | .597 |
| Only the one of the choice | 13 | .451 | .494 | 13 | .464 |
| Longer request | 24.6 | .630 | .555 | 22.8 | .619 |
| Longer thought, up to the limit | 17.3 | .571 | .534 | 15.3 | .500 |
| Cut by the limit | 17.3 | .571 | .534 | 15.3 | .500 |
| Choice changed from 80 to 100 tokens | 25 | .603 | .520 | 22.1 | .588 |
| Changes among 60, 80 and 100 | 21.5 | .599 | .486 | 20.1 | .589 |
| Smaller margin over the options | 38 | .879 | .741 | 32 | .870 |
| Entropy over the options | 38 | .880 | .770 | 36 | .872 |
| Closing token further behind | 17 | .565 | .563 | 16 | .494 |
| Less likely thought | 14 | .504 | .546 | 17 | .543 |
| Asked itself: "Is this answer right?" | 27 | .788 | .695 | 26 | .758 |

The first two rows are fits that never saw a question of the maker they rank. The best ordinary ranking was picked with the marks in hand, which favours it. Only two columns enter the verdict, the first and the AUC inside makers. The columns for the cut answers and the last two internal rows decide nothing.

## What it means

- **No second try on these 240:** no other limit, score or fit.
- **Alone, the three internal signals found 13 of the 62.** Reviews drawn blindly find 15.5 on average. The model's margin and its entropy over the options found 38 each.
- **It doesn't show that there is no gain.** In [our made-up runs](power.txt) this step also stops 66 to 84 times in 100 runs with some gain, 27 to 47 with more gain and 2 to 6 with much gain.
- **It is the fourth miss for signals of this kind.** Two were tests of routing: [readouts](../readouts/RESULT.md) and [coda_skip](../coda_skip/RESULT.md). Two ranked answers by how likely they are wrong: [error_signals](../error_signals/RESULT.md) and this one. The earlier answers were given at once. These came after a thought that was stopped.

## What it doesn't show

- **That this is useful for these questions.** Letting the thought finish got [238 of the 240 right](../lora_function/swift/more/RESULT.md), at 24 seconds a question against about 18. Ordinary code answers all of them.
- **Anything about finished thoughts.** 61 of the 62 wrong answers come from thoughts that reached the limit. A signal may only see that the thinking wasn't done.
- **Which of the three signals matters.** They were judged as one. The rows for the thought alone and the choice alone only describe.
- **Anything about other work.** We wrote the 40 makers, and every answer is one of a few options.
- **That nothing helps at the edge of the reviews.** The third condition looks at all pairs of one maker's questions, and can turn down a gain that sits only there.

## Checks and cost

- **The replay is the stored run:** it gave back the stored choice on 240 of 240, and Inkling chose 100.0% of the thoughts' tokens again. The plan asked for all 240 and 98%.
- **Every hash came before its step.** The plan and scripts were published in commit fc89b936, before the replay. The hash of its numbers, `80bb5ed614d51fc4f5b8e920a3806506ec73ec502d2eb1a6e671318a30299a0d`, was pushed in commit e9a1c9db before the key was used on them.
- **The rankings counted before the replay come out within half an answer:** longer request 24.6, cut by the limit 17.3, choice changed from 80 to 100 tokens 25, changes among 60, 80 and 100 21.5. Step 1 had 25, 17, 25 and 22. The rule shares tied places at the edge evenly.
- **Cost:** 57,210 tokens read in 44 minutes of processor, loading included. The plan said 48.
- The numbers for each question, the thoughts and the key stay private. A reader can check the scripts and hashes, but not the 240.
