# A 524 KB file cut from #3 gets the same 60 right and keeps 97.5% of its saving

**The smallest file holds, by the rules [fixed before the run](PLAN.md), so `k512b4` goes to a fresh test.** It is 524,160 bytes, 3.4% of #3's 15,471,984. The three larger files were not asked, since none could change the choice. This is a development test on questions that were already open. It chooses a file and claims nothing.

[Answers](OUTPUTS.sha256) · [Reading](evidence/write1-read.json) · [Reader](read.py) · [Runner](write.py)

| 60 open bin questions, level 0.1 | `stock-0.1` | #3 | `k512b4` | `stock-brief` | `stock-0.05` |
| --- | ---: | ---: | ---: | ---: | ---: |
| Right | 59 | 60 | 60 | 58 | 60 |
| Decode steps | 25,823 | 14,463 | 14,745 | 24,255 | 24,167 |
| `k512b4`'s step gap to this arm | −11,078 | +282 | | −9,510 | −9,422 |
| Middle 95% of that gap a question | −228.4 to −144.9 | +0.7 to +9.4 | | −199.0 to −121.4 | −190.2 to −126.7 |

Every column but `k512b4` holds stage 2's locked replies to the same questions.

**The rules, for `k512b4`.** All 60 right. A thought opened on all 60 and none was cut off. Fewer steps than stock and both rivals, each with the whole interval below zero.

**Against #3.** The file gained and lost nothing. It took 282 more steps, and the interval lies just above zero, so the cost of the cut is small but real.

**The run counts.** Stock and #3 were asked the first batch again and gave their locked replies on 12 of 12 each. After each batch every matrix the file names held its bits from before, and one hash over all 120 attention matrices matched the one taken at the start. The separate reader, with the key and the author's scorer, reached the worker's choice.

**Writing in and taking out.** The file moves 434,158,538 weights in 114 matrices. 202,451 more lie off the 2⁻²³ grid and keep their stock value. Writing it in and taking it out took 26.4 s over the five batches, about 5.3 s a batch. No seconds are compared, since the arms did not take turns.

**What it means.** The file leaves out 25.9% of #3's squared change, yet almost none of the saving went with it. Swift's file left out 13.7% and lost most of its saving on these questions. So the share left out in the weights does not say what a file keeps.

**What it does not show.** Unseen questions, seconds against stock, and nearby abilities. No smaller file was tried, so this is not the smallest that could hold. The file is #3's own change, coded smaller: it is not a new function, and it needs #3 to be made.

**Next.** The [fresh test](../fresh/PLAN.md), on a new private draw. [It stopped at stage 1](../fresh/RESULT.md): as right as #3, one behind stock.
