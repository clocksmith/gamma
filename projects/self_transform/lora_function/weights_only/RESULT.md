# Sines copy a LoRA worse than a plain cut with as many numbers

**We found no function of Inkling's stored weights that helps copy five adapters.** This was measured on the weights alone. No model ran and no question was asked, so it shows nothing about skill. G4 stays where the owner left it, and no run follows.

D is an adapter's change to one attention matrix, W the stored matrix. Shares are of the squared change, summed over matrices. [The reading](READING.md) was fixed before any number was seen, for state tracking #3 only. The other four adapters came later and are exploratory.

| Adapter | Matrices | Best f(W), real | Same, W's rows shuffled | Shared linear map, unseen blocks | Left out: two sines | Left out: plain, rank 2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **State tracking #3** | 120 | 2.39% | 2.45% | 0.000% | 37.2% | **28.5%** |
| Swift, rank 4 | 96 | 3.48% | 3.34% | 0.003% | 20.9% | **9.2%** |
| SQL | 120 | 2.67% | 2.63% | 0.003% | 29.1% | **19.0%** |
| Verse | 72 | 2.06% | 2.06% | 0.003% | 30.6% | **20.2%** |
| House rules | 72 | 2.50% | 2.43% | 0.003% | 23.5% | **13.1%** |

1. **A function of one stored weight,** `r_i c_j f(W_ij)`, with six forms of f: two sines, two cosines, tanh and a straight line. Real weights beat shuffled ones by at most about 0.14 points. A sine planted at 2% was found at 2.1%.
2. **One shared linear map of the residual stream,** `D = W G`, which includes small rotations. It was fitted on even blocks and scored on odd ones, at the best of six ridge strengths there. For the real weights that was always the strongest ridge. A planted case, a small turn with 10% of the original change, scored 6.1 to 6.4% and would have missed our own bar of 10%.
3. **A phase code,** `g sin(a_i + b_j)`, two terms with 4-bit phases, against two plain directions with 4-bit numbers. That is the same count of numbers at the same width. No files were written, so their sizes weren't compared. The plain cut is better on 469 of 480 matrices. Two planted sines came back with nothing left out at the precision we print.

**We stopped all three implementations. On #3 none reached the original thresholds after correcting the weighting and revising the phase search.** The thresholds were 3.09% and twice the shuffled share for 1, 10% for 2, and at most 25.6% left out for 3. That is a decision about spending on these, not proof about every sine.

## What the first pass got wrong

Both faults were found in review, and both first results are kept in the JSON files.

- **Scoring, corrected.** The first shared map gave every matrix the same weight, where the reading asks for the summed change. Both ways are near zero.
- **Fitting, revised after the first look, so exploratory.** The first phase fit left out 45.0% of #3's change. It could miss a target that a sine fits exactly, as the reviewer showed with a 4 by 6 example. The revised fit solves that example.

## A small link that does exist

**In the value matrices, an adapter's change isn't unrelated to the stored weights.** Take the strongest output direction of each change, and ask how much of it lies along `W u`, with one u for all blocks. On blocks that u wasn't fitted on, the mean squared cosine is 3.7% for #3, 5.7% for Swift, 2.5% for verse and 1.7% for house rules. Shuffled weights give at most 0.2%, and SQL shows 0.3%. This was looked for after the fact. We haven't shown that it saves any bytes.

## What this doesn't show

- Whether a function trained on the job itself, not copied from an adapter, does better. [One earlier test](../RESULT.md#trained-on-the-task-612-bytes-of-translation-keeps-11-and-15-of-15-a-fold-does-not-beat-it) found no lead for curves.
- What a file keeps of a skill. The share left out has misled us before.
- Every possible function. Inputs weren't weighted by what the layers really read. *Added 2026-12-31:* [stacks of a shift, a turn and two sines](STACKED.md) were fitted since, and lost too.
- Exact undo of these forms. It was shown [for a plain cut and for one sine edit with made-up numbers](ROUNDTRIP.md), in float32.

Code and receipts: [bound.py](bound.py) for 1 and both first fits, [turn.py](turn.py) for 2, [phase2.py](phase2.py) for 3 and the link, with [its output](phase2.txt).
