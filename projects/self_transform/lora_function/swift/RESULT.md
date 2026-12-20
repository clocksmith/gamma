# Swift takes 19% fewer decode steps, short of the 25% we required

**Neither version met the original teacher screen.** Rank 32 took fewer steps on 195 of 240 questions and rank 4 on 190. Both stayed close to stock's accuracy. The [plan](PLAN.md) asked for at most 75% of stock's decode steps, and they used 81%.

[Locked answers](OUTPUTS.sha256) · [Grades](evidence/grade.json) · [Grader](grade.py)

| 240 questions, thinking level 0.2 | Right | Newly right | Newly wrong | Decode steps | Share of stock |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stock | 238 | | | 38,380 | 100% |
| Swift rank 32, 25.5 MB | 235 | 1 | 4 | 30,926 | 80.6% |
| Swift rank 4, 3.2 MB | 233 | 1 | 6 | 31,055 | 80.9% |

- **The accuracy limit was met.** Net losses are 3 and 5, and the limit is 5. One of the 40 question types, counting trays of bread rolls, holds four of the five wrong answers at rank 32 and four of seven at rank 4.
- **The saving was below the original gate.** Resampling the 40 types gives 76.5% to 85.0% of stock's steps for rank 32 and 76.4% to 85.8% for rank 4. [This range](spread.py) was worked out after grading. A reviewer's separate version agrees to 0.1 points.
- **The small file does nearly what the large one does.** They chose the same answer on 238 of 240 questions and differ by 129 steps.
- **Removal put stock back.** After each adapter, [the worker](teach.py) checked that every original matrix was the same object in memory as before. Stock matched its first 12 locked thoughts and choices before the first adapter and again after the last. It was not replayed between the two, and the weights were not compared byte by byte.

The limit was set before the run and remains part of this historical result. No ablation or fitting followed this screen. [Exact character editing](../char/PLAN.md) is a separate track.

This is a development check. The builder drew the questions, ordinary code answers every one, and stock already gets 238 right. It says nothing about Swift on harder work.


## Follow-up decision

Owner, 2026-12-20: continue Swift; the 25% cutoff is not a stop rule. Preserve
the original plan, answers, and grades. This is a new follow-up, not a rescore,
and no teacher or replacement has qualified on fresh cases.

Start with rank 4. On fresh, separately authored requests, compare stock at
matched settings, stock with simpler shortening controls, and the complete
Swift adapter. Measure paired accuracy, decode steps and wall time. If the
adapter shows a useful tradeoff, localize the changes, then compare a reversible
function with full Swift and an equal-size additive control. Include install
and undo time, stored bytes, unrelated behaviors, and exact restoration.
Report when the saved cost repays the edit instead of using a fixed percentage.
