# Stock Inkling needs its thought on bin questions, so #3's cost claim has room

**Stage 1 passes, by the reading [fixed before it ran](PLAN.md).** At thinking level 0.1, stock got 119 of 120 of the author's fresh bin questions, against 11 answering at once. Stage 2 needed a gap of 12, and it is 108. The thought costs 52,125 decode steps, about 434 a question. That cost is what adapter #3 claims to cut.

[Locked answers](OUTPUTS.sha256), pushed before the key was read · [Reading](evidence/stage1-read.json) · [Reader](read.py)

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

**Next.** Stage 2 runs as frozen, alone on Jupiter: `stock-0.1` again, then the adapter at 0.1 and the two rivals.
