North-star link: GOALS needs an adapter with a real, separate ability before any function can replace it. This measures whether plain Inkling leaves anything for a character adapter to add.
Headroom check: room exists if stock answering at once gets 216 or fewer of 240. Above that no adapter could pass the rule below, and this one is dropped.

# Does Inkling need help with exact characters?

[The adapter](https://huggingface.co/Nori103/Inkling-2-Mini-char-lora/tree/5ac915ab59e6f5178cff57cfcd87f6e50cc3d439) is number 4 in the [ranking](../ADAPTER_RANKING.md). Its author reports 248 of 270 right against 129 for stock. We have not reproduced that. Stock is measured first, on new questions.

**Questions.** [make.py](make.py) draws 240: 12 operations, texts of 5, 11, 23 and 47 characters, and five kinds of text. A reviewing agent chose the operations and the grid before seeing any answer. Six operations resemble those on the adapter's card and six do not. The seed is private until the answers are locked. Neither the seed nor the key is given to the worker.

| Arm | Adapter | Thought | Most positions |
| --- | --- | --- | ---: |
| `direct` | none | none, level 0 | 512 |
| `think` | none | level 0.2 | 2,048 |

**Scoring.** [grade.py](grade.py) compares the whole string. An answer with the right content in the wrong format counts as right, and the strict count is reported beside it. Answers are hashed and pushed before grading.

**If there is room**, the adapter answers the same questions at once. It qualifies as a teacher if it gets at least 24 more right than thinking, or if it loses at most 5 net to thinking at half the decode steps or fewer. The six new operations are reported separately. It must also get at least 24 more right than stock answering at once, or nothing is taken apart. [60 questions](neighbors.py) on copying, JSON, sums, code and facts then check for damage, at once and after a thought, so they also show whether the thinking level still works. A function that replaces it would be tested on a new draw.

**Limits.** Ordinary code answers every question, so a win here proves a method and not a use. Thinking runs only at level 0.2. A higher level must join before any claim that the adapter beats thinking.

**Changes before any answer, 2026-12-20.** Two reviewing agents read the first version. The grader would have marked a blank reply right where the correct answer is empty; a blank is now always wrong, and right answers that were cut short are counted apart. The gain over stock at once was not required; now it is. Questions, worker and the rule against thinking did not change.

**Taking it apart**, if it qualifies: keep only blocks 6 to 17, keep only the rest, then remove the output gate, the queries and keys, and the values and output. Whatever seems to carry the skill is also tried alone. Repairs and losses are counted question by question against stock, by operation and length. The share of repairs a replacement must keep is fixed before any function is fitted.

Code is pinned in [FREEZE.sha256](FREEZE.sha256).

## Changes before grading

On 2026-12-20, with stock still answering and no answer read or graded, the headroom check was made to follow from the rule. The first version opened if thinking missed at least 24 of 240 or if answering at once trailed thinking by at least 24. It could close on an adapter that would pass: stock at 210 at once and 217 after a thought leaves room for a gain of 24. The rule for the adapter did not change. The result will say whether the old check would have decided differently.

**Grading in two steps, 2026-12-20.** Stock finished answering at once while the thinking pass was still running, with 36 of 240 answers written. The room check uses only the at-once answers, so those are locked in [OUTPUTS.sha256](OUTPUTS.sha256) and graded first. The thinking pass is already running with fixed code and questions, and nothing from this grade reaches it. Its answers are locked and graded when it ends. Only then can the old check be compared and the adapter be judged.

**A second score, 2026-12-20.** Stock's at-once answers had been graded. The adapter had not started, and no thinking answer had been read. Stock had wrapped 49 answers in JSON objects that the frozen grader does not open, so an adapter could gain by learning the format alone. [content.py](content.py) now scores all three arms a second time:

- An object with exactly one field is replaced by its value. Spaces are kept. Whole numbers count only on the three counting questions. A string written as JSON twice over is opened once more, since no question contains a quote mark.
- Anything else keeps its frozen mark. No reading is chosen by looking at the key.
- Bare lists of single characters are joined in a third score, shown only as a sensitivity check.

The frozen score still decides whether the adapter qualifies. We may say it has the character *skill* only if it passes the same margins under the second score too. If it passes only the frozen one, we report better formatting, with the measured gain in content beside it. Gains, losses and format-only wins are shown question by question, with the six new operations apart. A reviewing agent proposed these rules.

**Taking it apart starts sooner, 2026-12-20.** Before the adapter had answered anything, the owner set [what done means](../../README.md#what-done-means). If the adapter gets at least 24 more right than stock at once, finding the updates that carry the skill starts straight away, and so does fitting. It no longer waits for the comparison with thinking, which still decides whether the adapter or its replacement may be called better than thinking. The two rules for that comparison did not change. The first replacement is done when, written into the stored weights, it gets at least as many right as the adapter on a new draw, keeps nearby abilities and undoes exactly.
