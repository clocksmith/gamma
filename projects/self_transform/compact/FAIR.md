North-star link: engineering beside the [goals](../GOALS.md), not one of them. It is the better test that [the first timing](TAB.md#what-happened) asks for.
Headroom check: in practice on four other questions, the copy read 45% less from the disk and needed 28% less time. The rule asks for 10%.

# With the same memory, is the 4-bit Inkling faster?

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

**The questions** are the eight of the first timing, drawn by a hash ([tab.mjs](tab.mjs)). On the processor both versions wrote the same 15 to 40 tokens on each. They get no thought.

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
