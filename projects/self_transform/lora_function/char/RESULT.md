# The character adapter helps only on the operations it was trained for

**Adapter #4 got 61 of 240 right at once, against 43 for plain Inkling. That is 18 more, and the [frozen rule](PLAN.md) needs 24, so it does not qualify and nothing is taken apart from this run.**

| | Stock | Adapter | Gained | Lost |
| --- | ---: | ---: | ---: | ---: |
| All questions | 43 of 240 | 61 of 240 | 22 | 4 |
| Six operations like those on the adapter's card | 36 of 120 | 55 of 120 | 20 | 1 |
| Six new operations | 7 of 120 | 6 of 120 | 2 | 3 |
| All, with wrapped objects opened | 51 of 240 | 61 of 240 | 18 | 8 |

- **On familiar operations the gain is clear.** 20 gained against 1 lost has a two-sided sign-test probability of 0.00002. Finding a character went from 6 to 13 of 20, counting from 7 to 11, and counting different characters from 2 to 6.
- **On new operations there is no gain.** The card reports 94 of 100 against 48 on untrained kinds of task. Our six new operations did not show that.
- **Part of the gain is format.** Stock began 53 answers as an object, 49 of which the second score can open. The adapter began none that way. With objects opened the lead is 10, not 18.
- **It answers in fewer steps:** 2,742 against 4,936.

The card's 248 of 270 was not reproduced. Our questions are different and harder for stock too: it got 18% here and 48% on the card's. The install follows the author's merge script: the same file, the same scale of 2 and all 144 matrices. Ours stays in float32 and theirs is rounded to bf16. The stock weights came back exactly afterward.

The adapter's answers were [hashed](OUTPUTS.sha256) and pushed in `0691b72f0` before grading. Full tables: [frozen score](evidence/adapter1/grade-direct.json), [second score](evidence/adapter1/content-direct.json).

**Then.** A [fresh test](trained/RESULT.md) on only the six familiar operations missed too: 100 against 82 where 24 more was needed, and a lead of 7 with objects opened. #4 is dropped as the first target.

**Thinking beats both by far.** Plain Inkling after a thought at level 0.2 got 199 of 240: 106 of 120 on the familiar operations and 93 of 120 on the new ones. Against the adapter at once it gained 139 and lost 1. It found, counted and picked correctly on all 20 of each, where the adapter got at most 13. Opening wrapped objects changes nothing here. The cost is 129,507 decode steps against the adapter's 2,742, about 47 times as many, and 21,729 seconds of serving against 1,686, about 13 times. 21 thoughts never closed: after 1,759 to 1,803 thought tokens they filled the 2,048-token window, which holds the prompt and answer space too. All final answers ended, and 3 of those 21 were right. By the plan's other rule the adapter would have to lose at most 5 net to thinking at half its steps; it loses 138. So the skill is already in the model, and the adapter does not get it out without a thought. The answers were [hashed](OUTPUTS.sha256) and pushed before grading. Full tables: [frozen score](evidence/stock1/grade-think.json), [second score](evidence/stock1/content-think.json).

**A reviewer read the key.** At 20:19 UTC on 2026-12-20 a reviewing agent read this draw's private key to count answers on 12 questions. Both at-once runs had already been locked and graded. Stock's thinking pass on the same questions was still running. Model answers cannot change because a reviewer saw the key, and the thinking answers are locked before grading as planned. But grading of this draw is not blind to reviewers from then on. The [fresh test's](trained/PLAN.md) key stays unread by reviewers until both of its runs are locked.

## Before the adapter ran: stock leaves room

**Plain Inkling, answering at once, got 43 of 240 right. The limit was 216, so the adapter gets its run.**

| | Right |
| --- | ---: |
| All questions | 43 of 240 |
| Six operations like those on the adapter's card | 36 of 120 |
| Six new operations | 7 of 120 |
| 5 characters | 22 of 60 |
| 11 characters | 11 of 60 |
| 23 characters | 7 of 60 |
| 47 characters | 3 of 60 |

It took 4,936 decode steps. Four answers were cut off, none of them right. The answers were [hashed](OUTPUTS.sha256) and pushed in `1a6789328` before grading. The full table is in [grade-direct.json](evidence/stock1/grade-direct.json).

**Format, checked after grading.** Stock wrapped 49 answers in an object such as `{"answer": "..."}`, which the frozen grader does not open. [Opening them](content.py) adds 8 right answers and makes 51: 41 on the familiar operations and 10 on the new ones. An adapter could gain those 8 by learning the format alone, so its gain will be reported both ways. The frozen score decides: the adapter needs at least 67. To lead by 24 with both sides' objects opened, it would need 75.

**The old room check agrees.** It opened if thinking missed at least 24, or led answering at once by at least 24. With 43 at once, one of those holds for every possible thinking score. A reviewing agent pointed this out after the first version of this page said the thinking answers were needed to tell.
