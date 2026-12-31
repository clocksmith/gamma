North-star link: engineering beside the [goals](../README.md#project-goals), not one of them. It is the better test that [the first timing](TAB.md#what-happened) asks for.
Headroom check: in practice on four other questions, the copy read 45% less from the disk and needed 28% less time. The rule asks for 10%.

# With the same memory, is the 4-bit Inkling faster?

**Yes. It needed 25% less time and was faster on all eight questions.** [What happened](#what-happened) stands at the bottom. Everything between here and there is the plan as it was [published before the run](https://github.com/clocksmith/gamma/blob/52b7f5095/projects/self_transform/compact/FAIR.md).

Inkling's experts don't all fit into the graphics memory that a browser tab gets. The tab keeps some of them there, in the expert store, and reads the others from the disk when it needs them. That reading takes most of the time.

Outside the expert store, the [4-bit copy](RESULT.md) needs 2.84 GB less graphics memory (2.71 against 5.55 GB). In [the first timing](TAB.md) both versions had a store of the same size. The copy's spare room filled up with used work buffers, which Doppler keeps until the limit is near. Here both get the same limit for graphics memory, and the copy uses its spare room for more experts.

**What is timed.** Both versions answer the same eight questions in Chrome on Mercury, a Mac mini with an M6 chip and 16 GB of memory. Nothing else is started on it during the run.

| Setting | Original | Copy |
| --- | --- | --- |
| Limit for all graphics memory (10 GiB is 10.74 GB; short peaks can pass it slightly) | 10 GiB | 10 GiB |
| Expert store | 4 GiB | 5.5 GiB |
| Graphics memory just after opening | 9.84 GB | 8.61 GB |
| Experts that fit into the store | 841 | 1,318 |
| Everything else | as in Reploid's browser tab | the same |

**The questions** are the eight of the first timing, drawn by a hash ([tab.mjs as it was then](https://github.com/clocksmith/gamma/blob/52b7f5095/projects/self_transform/compact/tab.mjs)). On the processor both versions wrote the same 15 to 40 tokens on each. They get no thought.

**The order.** Every question comes twice for each version, in two rounds. Each block opens a fresh browser and model.

| Block | Version | Questions | Round |
| --- | --- | --- | --- |
| 0 | copy | one other | doesn't count |
| 1 | original | 1 to 4 | 1 |
| 2 | copy | 1 to 4 | 1 |
| 3 | copy | 5 to 8 | 1 |
| 4 | original | 5 to 8 | 1 |
| 5 | copy | 1 to 4 | 2 |
| 6 | original | 1 to 4 | 2 |
| 7 | original | 5 to 8 | 2 |
| 8 | copy | 5 to 8 | 2 |

For each half of the questions, each version goes first once.

## The rule

A question's time is the sum of its two runs. The rows are read from the top, and the first that fits decides.

| Result | Verdict |
| --- | --- |
| Either version writes the recorded text on fewer than 13 of its 16 answers | **Stop.** We find out why |
| Outside the throwaway block, any question or opening gets more than 0.01 GB of weights from the server instead of the browser's storage | **Not a fair run** |
| The copy's highest graphics memory is more than 2% above the original's | **Not a fair run** |
| The copy is faster on at least 7 of 8 questions, needs at most 90% of the original's total time, and needs less time in both rounds | **Faster** |
| The original is faster on at least 7 of 8, needs at most 90% of the copy's total time, and needs less time in both rounds | **Slower** |
| Anything else | **No difference in speed that shows** |

If both are equally fast and each question is a coin toss, one of them gets 7 of 8 about 1 time in 14. Questions in one block aren't fully independent, so the real chance may be higher. The shares of both rounds are reported beside the verdict.

**The first question of a block** starts with a nearly empty expert store. Because every block opens the model anew, that happens on questions 1 and 5, for both versions. Opening a model is reported but doesn't count.

The gigabytes read are reported too. They don't depend on what else the computer does, but they decide nothing.

**If a block fails,** the whole run starts again once. If it fails a second time, there is no verdict and the cause is looked for.

## What changed since the first timing

- **The size of the copy's store,** as above.
- **The weights come from the browser's storage,** as in the real tab. Before, a small server on the same computer sent them.
- **Doppler 0.2.18.** Its store drops experts in a better order, so both versions read less than before.
- **A failed request** is sent again at most twice and counted. We still don't know why one failed in the first timing. Now only the opening of a model needs any.
- **The computer.** Mercury is idle and has a fan. Mars was neither idle nor cooled.

## Practice before the plan was fixed

Three practice runs used questions that aren't among the eight. Nothing in them counts. They fixed three faults:

1. **A small server on the same computer sent the weights.** It kept one processor core almost fully busy, which punishes the version that reads more. Now the weights come from the browser's storage. The original's time for the first question fell from 108 to 33 seconds, partly because other work on the computer had ended by then.
2. **The copy's store was too large.** With 6.5 GiB its graphics memory peaked at 10.78 GB, the original's at 9.84.
3. **Two questions were too few to see the peak.** Used work buffers add up over a block, so with 5.75 GiB the copy still peaked 3% higher after two questions.

The third practice used the settings of this plan:

| Question | Original | Copy | Original read | Copy read |
| --- | ---: | ---: | ---: | ---: |
| 769 tokens | 34.7 s | 25.4 s | 49.3 GB | 27.3 GB |
| 972 tokens | 40.2 s | 29.1 s | 49.4 GB | 26.1 GB |
| 347 tokens | 21.3 s | 15.4 s | 30.4 GB | 17.1 GB |
| 381 tokens | 19.4 s | 13.7 s | 26.6 GB | 15.7 GB |

The peaks were 10.78 GB for the original and 10.75 GB for the copy. Both wrote the recorded text on all four.

## What is pinned

| What | Which |
| --- | --- |
| The original's manifest | sha256 ddc09c8c476c… |
| The copy's manifest | sha256 749fdb25812d… |
| Doppler | [0.2.18 on npm](https://www.npmjs.com/package/dopplerx/v/0.2.18), sha256 0ce95a5f2b77… |
| The tab's settings | sha256 0dd0450f8081… of Reploid's list of models |
| The questions with their recorded answers | sha256 78538829748f… |
| Chrome | 158.0.8127.108 |

## Limits

- One computer, one browser, eight short database questions without a thought.
- The page is a bare test page and not Reploid's chat. The questions go in as tokens.
- We already knew from practice that the copy was faster on four other questions. This run finds out whether that holds on the eight that were drawn beforehand.
- Both versions wrote the same text for these questions. Over all 128 the copy's kind of weights wrote about 8% more tokens, which this test leaves out in the copy's favour.
- The times are about a computer that doesn't hold the whole model. They say nothing about Jupiter, which can hold it.
- The card can round differently from the processor, so a few other texts are no fault.

## What happened

The run of 2026-12-25 took 17 minutes, and no block failed. By the rule the verdict is **faster**.

| Over all 16 answers | Original | Copy |
| --- | ---: | ---: |
| Total time | 351.5 s | 262.8 s |
| Time to the first token, median | 13.4 s | 10.3 s |
| Tokens a second after the first, median | 3.4 | 4.8 |
| Read from the disk | 511.5 GB | 301.4 GB |
| Highest graphics memory | 10.78 GB | 10.80 GB |
| Same text as on the processor | 16 of 16 | 14 of 16 |

| Question | Tokens in it | Original, both runs | Copy, both runs | Copy's share of the time |
| --- | ---: | ---: | ---: | ---: |
| 1 | 703 | 30.4 and 28.5 s | 22.4 and 22.3 s | 76% |
| 2 | 381 | 17.0 and 16.0 s | 12.1 and 12.1 s | 73% |
| 3 | 431 | 18.5 and 18.5 s | 13.7 and 13.6 s | 74% |
| 4 | 455 | 20.2 and 20.0 s | 14.4 and 14.5 s | 72% |
| 5 | 440 | 17.9 and 17.8 s | 14.8 and 14.8 s | 83% |
| 6 | 603 | 25.2 and 25.2 s | 18.9 and 18.9 s | 75% |
| 7 | 444 | 19.4 and 18.6 s | 13.9 and 13.9 s | 73% |
| 8 | 701 | 29.6 and 28.7 s | 21.4 and 21.2 s | 73% |

**The two other texts** are the copy's two answers to question 3. Both times it added `ASC` to a sort. That is the default order, so the query means the same.

**Mercury wasn't quite idle.** Every 10 seconds we wrote down how much of its 12 processor cores other programs used:

| Blocks | Other programs |
| --- | --- |
| 1, the original in round 1 | about 2.4 cores throughout, most of it a Siri service |
| 4, the original in round 1 | 2.6 cores for about 20 seconds, during questions 7 and 8 |
| 2, 3, 5 and 8, the copy | single readings of 0.9 to 2 cores, otherwise mostly below half a core |
| 6 and 7, the original in round 2 | never more than 0.6 cores |

So round 1 may flatter the copy. In round 2 the disturbance was on the copy's side, if anything. The copy needed 74% of the original's time in round 1 and 76% in round 2.

**What it means.** On a computer that can't hold the whole model, the copy answers these questions faster in the same graphics memory. Most of that probably comes from the larger store, which the copy's smaller other parts make room for. The experts themselves are smaller only in the last four layers. With stores of the same size, in the first timing, the copy read just 9 to 10% less. Here it read 41% less.

**What it doesn't show.** All eight questions were chosen because both versions write equally long answers. Over all 128 questions the copy's kind of weights wrote about 8% more tokens. If the time grew in step, about 19% less time would be left instead of 25%. Whether the copy answers as well as the original is a question of its own: so far there is [one check on 128 database questions](RESULT.md), on the processor, with 106 right against 107. *Added on 2026-12-26: [128 new questions in Chrome](quality/RESULT.md) left it open, with 99 right against 106.*

The record of the run has sha256 7415b136cc31…. The answers stay private because of the questions' licence.
