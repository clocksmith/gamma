North-star link: GOALS needs an adapter with a real, separate ability before any function can replace it. This measures whether plain Inkling leaves anything for a character adapter to add.
Headroom check: room exists if thinking misses at least 24 of 240, or if answering at once gets at least 24 fewer than thinking. Otherwise this adapter is dropped.

# Does Inkling need help with exact characters?

[The adapter](https://huggingface.co/Nori103/Inkling-2-Mini-char-lora/tree/5ac915ab59e6f5178cff57cfcd87f6e50cc3d439) is number 4 in the [ranking](../ADAPTER_RANKING.md). Its author reports 248 of 270 right against 129 for stock. We have not reproduced that. Stock is measured first, on new questions.

**Questions.** [make.py](make.py) draws 240: 12 operations, texts of 5, 11, 23 and 47 characters, and five kinds of text. A reviewing agent chose the operations and the grid before seeing any answer. Six operations resemble those on the adapter's card and six do not. The seed is private until the answers are locked. Neither the seed nor the key is given to the worker.

| Arm | Adapter | Thought | Most positions |
| --- | --- | --- | ---: |
| `direct` | none | none, level 0 | 512 |
| `think` | none | level 0.2 | 2,048 |

**Scoring.** [grade.py](grade.py) compares the whole string. An answer with the right content in the wrong format counts as right, and the strict count is reported beside it. Answers are hashed and pushed before grading.

**If there is room**, the adapter answers the same questions at once. It qualifies as a teacher if it gets at least 24 more right than thinking, or if it loses at most 5 net to thinking at half the decode steps or fewer. The six new operations are reported separately. It must also be checked on copying, JSON, code, arithmetic and whether the thinking level still works. A function that replaces it would be tested on a new draw.

**Limits.** Ordinary code answers every question, so a win here proves a method and not a use. Thinking runs only at level 0.2. A higher level must join before any claim that the adapter beats thinking.

Code is pinned in [FREEZE.sha256](FREEZE.sha256).
