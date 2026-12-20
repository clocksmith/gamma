# Inkling leaves room for a character adapter

**Plain Inkling, answering at once, got 43 of 240 right. The limit was 216, so the adapter gets its run.** This is stock only. The adapter has not answered yet, and no adapter has qualified as a teacher.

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

**Still to come.** Stock is answering the same questions after a thought. Those answers are needed to judge the adapter against the [rule](PLAN.md). The adapter answers next.

**The old room check agrees.** It opened if thinking missed at least 24, or led answering at once by at least 24. With 43 at once, one of those holds for every possible thinking score. A reviewing agent pointed this out after the first version of this page said the thinking answers were needed to tell.
