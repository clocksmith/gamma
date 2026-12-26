North-star link: engineering beside the [goals](../GOALS.md), not one of them. It is the step that [the smaller Inkling's plan](PLAN.md#the-trial) names after a pass.
Headroom check: the copy is 4.13 GB smaller, 21.9%. By the plan's count a written token makes the processor or card read at most 46.4% fewer bytes of weights. This test finds out how much time that saves on one graphics card.

# Is the 4-bit Inkling faster on a graphics card?

**Published before either model was timed here.** Triangle 2 has turned the weights that [passed on the processor](RESULT.md) into a model of its own: 14.75 GB, next to the untouched original of 18.88 GB. Both now answer the same eight questions in Chrome on Mars, a Mac with an M3 and 24 GB of memory, in turns.

**What is timed.** Both run with the settings of Reploid's browser tab, which were made for the original. They keep 4 GiB of experts on the card and read the others from the disk when they are needed. So the times are about a computer that doesn't hold the whole model. They say nothing about Jupiter, which can hold it.

**The questions.** They come from [the trial](RESULT.md) and get no thought. Both versions wrote the same 15 to 40 tokens on all of them on the processor, so both have the same work. A hash draws eight of the 32 such questions ([tab.mjs](tab.mjs)). They have 381 to 703 tokens. A second count of right answers isn't needed for this, and isn't made.

**The order.** Six blocks, each with a freshly opened browser and model:

| Block | Model | Questions | Counts |
| --- | --- | --- | --- |
| 1 | copy | one | no |
| 2 | original | 1 to 4 | yes |
| 3 | copy | 1 to 4 | yes |
| 4 | original | one | no |
| 5 | copy | 5 to 8 | yes |
| 6 | original | 5 to 8 | yes |

Each model goes first once. Every counted block follows one of the other model. That doesn't empty the computer's memory of files read earlier, but it treats both alike.

**What is written down** for each question: the time to the first token and to the last, the gigabytes of weights that the page asked for, the most graphics memory held so far in the block, whether the text equals the processor's, and how busy the computer was.

## The rule

| Result | Verdict |
| --- | --- |
| The copy writes the recorded text on 2 fewer questions than the original, or worse | **Stop.** The copy answers differently here, and we find out why |
| The copy is faster on at least 7 of 8 questions and needs at most 90% of the original's total time | **Faster** |
| The original is faster on at least 7 of 8 and needs at most 90% of the copy's total time | **Slower** |
| Anything else | **No difference in speed that shows** |

If both are equally fast and each question is a coin toss, one of them gets 7 of 8 about 1 time in 14. Four questions share each block, so they aren't fully independent, and the real chance may be higher. The gigabytes read don't depend on what else the computer does, so they are reported as the steadier number, but they decide nothing.

**It takes about 40 minutes and 11 GB of graphics memory,** by Triangle 2's first runs. Mars is the owner's own computer, so it starts only when the owner says so. If a block fails, the whole run starts again.

## What is pinned

| What | Which |
| --- | --- |
| The original's manifest | sha256 ddc09c8c476c… |
| The copy's manifest | sha256 749fdb25812d… |
| Doppler | commit [0d4c0c3c9](https://github.com/clocksmith/doppler/commit/0d4c0c3c9), unchanged |
| The tab's settings | sha256 0dd0450f8081… of Reploid's list of models |
| The questions with their recorded answers | sha256 78538829748f… |

## Limits

- One computer, one browser, eight short database questions without a thought, one run.
- The weights come from a small server on the same Mac, not from browser storage as in the real tab.
- Both versions wrote the same text for these questions. Over all 128 the copy's kind of weights wrote about 8% more tokens, which this test leaves out in the copy's favour.
- The copy also needs less graphics memory for the parts that always stay on the card. The fixed 4 GiB for experts leaves that unused, which is to its disadvantage.
- **Added before the first timing:** on this disk the two models share 171 files of weights that are the same in both, 11.4 GB. So a file that one has just read can help the other. Each model has one counted block after a long block of the other and one after a single question, so both get the same chance of that help. A computer that holds only one of them wouldn't have it.
- Other sessions work on this Mac. The turns spread that over both models, and the load is written down.
- The card can round differently from the processor, so a few other texts are no fault. That is why the first row asks for a gap of 2.
