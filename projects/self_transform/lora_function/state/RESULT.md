# Adapter #3 answers bin questions as well as stock in 54% of the steps, so it is a G4 teacher

**All five checks hold, by the reading [fixed before stage 1 ran](PLAN.md).** With #3 in, Inkling got all 120 fresh bin questions right in 28,147 decode steps. Stock at the same thinking level got 119 in 52,125. It also used fewer steps than both simpler ways to shorten stock's thought, and lost none of the 60 nearby questions. This is the whole adapter, 120 matrices. No compact replacement had been made or tested when this was written. [One has now](fresh/RESULT.md), and it did not pass, so G4 is still open.

[Locked answers](OUTPUTS.sha256), pushed before each grading · [Reading](evidence/stage2-read.json) · [Reader](read.py)

| 120 fresh bin questions, one process | `stock-0.1` | `state-0.1` | `stock-brief` | `stock-0.05` |
| --- | ---: | ---: | ---: | ---: |
| Right | 119 | 120 | 118 | 119 |
| Gained, lost against stock | | 1, 0 | 0, 1 | 1, 1 |
| Decode steps | 52,125 | 28,147 | 47,964 | 49,211 |
| Middle 95% of `state-0.1`'s step gap a question, against this arm | −233.7 to −165.9 | | −192.6 to −137.5 | −202.5 to −148.8 |
| Serving seconds, switching counted | 6,356.9 | 3,637.0 | 6,247.2 | 6,250.7 |
| Thoughts opened, cut off | 120, 3 | 120, 0 | 120, 3 | 120, 1 |
| Right within 765, 766, 768 steps | 116, 116, 116 | 120, 120, 120 | 117, 117, 117 | 118, 118, 118 |
| Right after a cut-off thought | 2 | 0 | 1 | 1 |

| Check | Result | |
| --- | --- | --- |
| 1. Close | 1 gained, none lost | holds |
| 2. Fewer steps | 23,978 fewer, 46.0% | holds |
| 3. Fewer seconds | 2,719.9 fewer, 42.8%, with 1.9 s of switching counted | holds |
| 4. Beats the rivals | fewer steps than both, and both are close to stock | holds |
| 5. Nearby | 60 of 60, none lost, and a thought opened on all 60 | holds |

`state-0.1` got 20 of 20 at every depth. `stock-0.1` missed one at depth 1, `stock-brief` two at depth 1, and `stock-0.05` one at depth 6. `stock-0.1` gave its stage 1 replies on all 120. Installing and removing #3 took 1.9 s in total over the 10 batches.

**Nearby.** The 60 questions were asked after a thought at level 0.2, with the settings of [stock's own run](../ceam/RESULT.md#stock). With #3 in they took 4,757 steps against stock's 5,751. The two ran in separate processes, so their seconds are not compared. The nearby questions were not asked at once, since the plan reads them after a thought only.

**What it does not show.** Whether a small file keeps this saving, other skills beyond those 60 questions, sampling, or thinking level 0.2 on bin questions. Ordinary code answers every bin question exactly, so this is a test of the model's own thought.

**Next.** By the plan, a compact replacement is cut from #3 and tested on another fresh draw, in its own plan, by the [staged screen](../SCREEN.md). [It was](fresh/RESULT.md): the file matched #3 but got one fewer right than stock, so it did not pass. These 120 questions are now open and cannot be used as unseen again. [Swift](../swift/fresh/RESULT.md) was read from the same run and stops.

## Stage 1: stock needs its thought here, so a cost claim has room

**Stage 1 passes, by the reading [fixed before it ran](PLAN.md).** At thinking level 0.1, stock got 119 of 120 of the author's fresh bin questions, against 11 answering at once. Stage 2 needed a gap of 12, and it is 108. The thought costs 52,125 decode steps, about 434 a question. That cost is what adapter #3 claims to cut.

[Reading](evidence/stage1-read.json)

| 120 fresh bin questions | `stock-0`, at once | `stock-0.1` | `stock-0.2` |
| --- | ---: | ---: | ---: |
| Right | 11 | 119 | 117 |
| Right within 765, 766, 768 steps | 11, 11, 11 | 116, 116, 116 | 115, 115, 115 |
| Right after a cut-off thought | 0 | 2 | 2 |
| Thoughts opened, cut off | 0, 0 | 120, 3 | 120, 5 |
| Decode steps | 255 | 52,125 | 55,422 |
| Thought tokens | 0 | 51,525 | 54,822 |

By depth, the number of the 12 steps an answer depends on (20 questions each):

| Depth | 1 | 2 | 4 | 6 | 8 | 10 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `stock-0` | 5 | 0 | 3 | 0 | 1 | 2 |
| `stock-0.1` | 19 | 20 | 20 | 20 | 20 | 20 |
| `stock-0.2` | 20 | 20 | 18 | 20 | 19 | 20 |

**What it means.** At once, stock is close to guessing. After a thought it is right almost every time, at any depth. So accuracy has little room, and a replacement has to win on cost. Level 0.2 is no better than 0.1 here, at 6% more steps. The three arms ran beside other processes, so no seconds are compared. The author reported 49 of 54 for the release at minimal effort on their held-out set, with every miss a reply cut off at 768 tokens. Here 3 of 120 were cut off at the room of 786 to 800, and 2 of those 3 were still right.
