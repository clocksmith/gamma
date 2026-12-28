North-star link: the owner asked for one use case: specialize a running Inkling 2, improve held-out tasks, and undo it exactly. Before a skill is chosen for that, this stage asks whether the form earns its place: a small file written into the stored weights, against the same file kept beside them.
Headroom check: **on paper there is almost none.** Keeping the file beside the weights adds 0.2% to the multiplications of the five products it changes. Writing it in took 6.6 seconds for a set of 12 questions that ran about 8 minutes. So writing in should come out about 1% behind here, and a 5% lead isn't expected at any session length.

# Is writing the file in any faster than keeping it beside the weights?

**Run on 2026-12-27: [the result](RESULT.md).** The page, the code and the pins were pushed first, and the text below stands as it was then. The result corrects one sentence of it: the two forms don't make the same change up to rounding. The written-in form skips 205,241 weights that lie off its grid, and the beside form adds its products at every weight.

**What it decides.** Our spending, and what we tell the owner. It is not the owner's verdict. Two paired totals can't show that two forms are equal.

**What it covers.** `r2b4`, on this runner and at this session length. For other small cuts the page gives arithmetic and one timing, as an argument and not as a result.

## The form is tested, and the tally only carries it

- **What the stage asks:** does writing a cut of a LoRA into the weights buy anything we can measure over the same cut beside them? Any cut would do. `r2b4` is used because it exists, is tested and has receipts.
- **What it doesn't ask:** whether the tally is a use for Inkling. It isn't one. Stock is [as right as the file](../even/RESULT.md), 119 of 120 each. The questions come from a few fixed sentences and a program computes the key, so ordinary code can keep such a tally exactly.
- **What follows from it** is fixed in [the rule](#the-rule).

## The two forms

| | Written in | Beside |
| --- | --- | --- |
| File | `r2b4.stlr`, 484,264 bytes | the same file |
| Switch in | unpack, then add the change to 120 stored matrices in whole steps of 2^-23 | unpack, then lay the directions next to the matrices |
| Each product | as in stock | the stock product, plus two small ones |
| Switch out | subtract the same steps | drop the directions |
| Bytes of its own tensors while in use | 966,528, the unpacked codes that the undo needs | 3,858,432, the directions |

- **They make the same change up to rounding.** Writing in rounds to steps of 2^-23 and skips 205,241 weights that don't lie on that grid. So a reply can still differ.
- **The bytes count as no difference in cost.** The file is the same, and both amounts are negligible beside the model.
- **The rival gets no slow path.** Its directions are decoded once, when the file goes in. The side products stand in the engine's own lines, as one matrix product and one `addmm` each. There is no hook and no wrapper.
- **The time of the side products alone is measured apart**: whole, with nothing left but the calls, and with 32 directions a matrix in place of 2.

## The run

One process loads the model once. The questions are the first 25 of the 120 in the [fresh test](../fresh/PLAN.md), which are open. Its prompt, level 0.1 and 12 side by side stay as they were.

1. Stock answers question 25.
2. Each form goes in once, passes the cached reader's check and reads one prompt. This warms both and isn't timed.
3. Set X, questions 1 to 12: written in, then beside.
4. Set Y, questions 13 to 24: beside, then written in.
5. Stock answers question 25 again.

**If the two forms write different tokens on a set,** the second form answers it again at once, before the next set, with the first form's tokens forced. Then both do the same steps. "Different" is decided on the token numbers, since different tokens can decode to the same text. The replay comes at once because the machine drifts: that leaves one block between the two that are compared, and up to three if it waited for the end.

After every use the worker compares every byte of the 120 matrices with the start.

**Seconds** are unpacking the file, switching in, reading the prompts, writing the replies and switching out. The byte checks have their own clock and are left out.

**Memory** is reported apart: the resident memory that each form adds at its highest, counted from just before it goes in and reset each time. The switch and the whole set are given apart.

**A chat that was open before the switch** would have to be read again, or its kept state restored, with either form. Here every chat starts after the switch, so this is not measured.

## The rule

A set's lead is how much less time writing in takes than beside, as a share of beside's time, on equal tokens.

**Below 5% on either set:**

- We stop spending on writing this cut in. The page reports the right answers, cost and seconds of both forms.
- By our reading of the owner's rule a tie goes to the simpler form. So `r2b4` written in is retired, on this runner and at this session length.
- We buy no further run of the written-in form for another small cut, unless its side products take 5% of a step or more.

**At least 5% on both sets:**

- The count below can't explain that, so it probably comes from the runner. We look at the runner first.
- Only if the lead survives that look does the demonstration follow, on another skill: one where bare Inkling is clearly behind the specialized one and no outside program answers. SQL is the nearest in the record, [109 of 128 against 92](../../quick/sql/RESULT.md). But [stock with looked-up examples got 104](../../quick/sql/RESULT2.md), so SQL would still have to beat that.

**Right answers** are reported for every block and count for neither form. If the forms differ by more than one right answer on a set, the page says so and doesn't read that set as a tie in quality.

**Stops.** The worker ends with an error if a byte isn't restored, if stock's repeated answer changes, if a form changes nothing, if a check of the reader fails, or if a replay writes other tokens. A byte that isn't restored, or a changed stock answer, is a result: the undo failed. A process that dies from an outside cause runs again unchanged in a new folder, and the result says so.

## Longer sessions and larger files, as arithmetic

| Directions a matrix | Extra multiplications, as a share of the five products' own |
| ---: | ---: |
| 2, this file | 0.2% |
| 32, the SQL LoRA whole | 3.3% |
| 50 | 5.1% |

- **At rank 2, no session is long enough.** The 6.6 seconds come back after about 54 minutes spent in those five products alone. After that the lead still can't pass 0.2% of their time.
- **At rank 32 it stays below 5% too, by this count.** The five products are only part of a step, so the share of the whole is smaller still.
- **Real overhead can be larger than the count.** A rank-one change beside the weights added [0.635% on another engine](../../../README.md), where the count says 0.1% of these products. At that rate the 6.6 seconds come back after about 17 minutes of model time.
- **So the side products are also timed at rank 32.** If they take 5% of a step or more here, the page says that a file of that size could still matter.

## Price

- **Time:** the same two sets took 494.6 and 458.8 seconds in the [earlier run](../even/RESULT.md), which shared the machine. Four blocks at that pace are 32 minutes. Up to two replays add 16. Loading took about 2.5 minutes before. The checks between blocks are extra and not measured.
- **Machine:** one machine's processor, 6 threads, no graphics chip. It waits for 64 GB of free memory.
- **Nothing is downloaded, trained or bought.**

## Files

[beside.sh](beside.sh) checks [BESIDE.sha256](BESIDE.sha256) and starts [beside.py](beside.py). Every pinned file but those two is the one the earlier run used. [test_beside.py](test_beside.py) runs both forms on the pinned engine's code with made-up weights.

The receipt's hash is pushed before the replies are marked. Then [read.py](read.py) holds the run to this page with `check`, which needs no key: hashes, order, step sums and paired tokens. It prints the leads. `right` counts the right answers.
