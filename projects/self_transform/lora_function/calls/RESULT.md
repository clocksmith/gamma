# Result: stock Inkling can call Reploid's tools once it is shown how

**Stop.** With a one-line list, three solved examples and a short thought, stock Inkling gets 46 of 48 requests right. Its thoughts average 10 tokens a request. [The rule](PLAN.md#the-rule), fixed beforehand, calls that cheap and leaves at most 2 requests for a trained edit to win. No LoRA will be trained on this.

| Arm | Tool list | Examples | Thinks | Right of 48 | Steps | Seconds |
| --- | --- | --- | --- | ---: | ---: | ---: |
| `bare` | none | no | no | 1 | 2,935 | 437 |
| `three` | none | yes | no | 8 | 2,717 | 323 |
| `short` | one line a tool | no | no | 7 | 2,273 | 311 |
| `short3` | one line a tool | yes | no | 38 | 2,721 | 406 |
| `full3` | every argument explained | yes | no | 42 | 2,700 | 497 |
| `think` | one line a tool | yes | yes, briefly | **46** | 3,374 | 577 |

The list and the examples are needed together. Either one alone gives 7 or 8.

**What is left to save** is the list itself: 1,263 tokens read once and copied, 120 seconds and 500 MB on this computer. The plan set that aside as something a prompt cache already handles.

**Checks.** [The six answer files](ANSWERS.sha256) were hashed and pushed before any was marked, in commit 2e581a4d8. Every arm ran with [the published files](PINS.sha256) and was marked with [the published grader](GRADER.sha256). A first run, killed at 36 of 48, had written the same text and step counts for all 36 in all six arms.

**Limits.** These are 48 open questions by one author, who is the same kind of model as the builder. The seconds come from a computer that was busy with other work.
