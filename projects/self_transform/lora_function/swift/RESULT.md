# Swift shortens thinking by 19%, short of the 25% we required

**Neither version qualifies as a teacher, so Swift is set aside.** Both cut Inkling's thinking on most questions and stayed close to stock's accuracy. The [plan](PLAN.md) asked for at most 75% of stock's decode steps, and they used 81%.

[Locked answers](OUTPUTS.sha256) · [Grades](evidence/grade.json) · [Grader](grade.py)

| 240 questions, thinking level 0.2 | Right | Newly right | Newly wrong | Decode steps | Share of stock |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stock | 238 | | | 38,380 | 100% |
| Swift rank 32, 25.5 MB | 235 | 1 | 4 | 30,926 | 80.6% |
| Swift rank 4, 3.2 MB | 233 | 1 | 6 | 31,055 | 80.9% |

- **The accuracy limit was met.** Net losses are 3 and 5, and the limit is 5. One of the 40 question types, counting trays of bread rolls, holds four of the five wrong answers at rank 32 and four of seven at rank 4.
- **The saving is real here, but too small.** Resampling the 40 types gives 77% to 85% of stock's steps for rank 32 and 76% to 86% for rank 4. This range was worked out after grading.
- **The small file does nearly what the large one does.** They chose the same answer on 238 of 240 questions and differ by 129 steps.
- **Removal was exact.** After each adapter came out, stock repeated its first 12 locked thoughts and choices.

The limit was set before the run and stays. No matrices were removed or restored, and nothing was fitted to Swift. The next teacher checked is [exact character editing](../char/PLAN.md).

This is a development check. The builder drew the questions, ordinary code answers every one, and stock already gets 238 right. It says nothing about Swift on harder work.
