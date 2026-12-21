# A 262 KB file written into the weights keeps 83% of Swift rank 4's saving and chooses as rank 4 did on all 120

**All three files stand in for rank 4, by the reading [fixed before the run](PLAN.md).** The smallest, `k256b4`, is 7.8% of rank 4's 3,367,288 bytes. It goes to the test on fresh questions someone else wrote. This is a development check: the builder has read the key to these 120 questions, so it chooses a file and claims nothing beyond that.

[Locked answers](OUTPUTS.sha256), pushed before the key was read · [Reading](evidence/write1-read.json) · [Reader](read.py) · [Runner](write.py)

| First 120 of the 240 questions, level 0.2 | Stock | Rank 4 | `full8` | `full4` | `k256b4` |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bytes | | 3,367,288 | 1,673,512 | 837,928 | 262,080 |
| Matrices, directions | | 96, 384 | 96, 384 | 96, 384 | 88, 118 |
| Right | 118 | 119 | 119 | 119 | 119 |
| Gained, lost against stock | | 1, 0 | 1, 0 | 1, 0 | 1, 0 |
| Same choice as rank 4 | | 120 | 120 | 120 | 120 |
| Decode steps | 19,069 | 15,645 | 15,728 | 15,835 | 16,235 |
| Share of rank 4's saving | | 100% | 97.6% | 94.5% | 82.8% |
| Middle 95% of the step gap a question, against stock | | −38.3 to −18.5 | −37.5 to −17.9 | −35.8 to −17.9 | −33.4 to −13.7 |
| Thoughts opened, cut off | 120, 0 | 120, 0 | 120, 0 | 120, 0 | 120, 0 |

**The rule, for `k256b4`.** Close: 1 gained and none lost against stock, where a net loss of 3 is allowed. Saves: the whole 95% interval lies below zero. Keeps the saving: 2,834 steps saved, where 2,568 was needed.

**The run counts.** All 120 were answered by each file. On the first batch, stock and rank 4 ran again and gave their locked replies on 12 of 12 each: the same choice, steps and thought. After each of the 30 times a file was taken out, every matrix it names held its bits from before, and at the end one hash over all 96 attention matrices matched the one taken at the start.

**Writing in and taking out.** `k256b4` moves 334,786,540 weights in 88 matrices. 188,456 more lie off the 2⁻²³ grid and keep their stock value. Writing it in and taking it out took 33.6 s over the 10 batches, about 3.4 s a batch. Another process of ours shared Jupiter for part of the run, so no seconds are compared.

**What it means.** Rank 4's change survives being cut to its 118 strongest directions, coded in 4 bits and written into the stored weights in whole float32 steps. The answers did not move at all on these questions. Some of the saving did: `k256b4` took 590 more steps than rank 4. The file is rank 4's own change, coded smaller. It is not a new function, and it needs rank 4 to be made.

**What it does not show.** Questions the builder has not seen, nearby abilities, the rivals and seconds. These belong to the fresh test, in its own plan.
