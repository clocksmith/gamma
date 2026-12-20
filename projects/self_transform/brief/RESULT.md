# Plain Inkling cannot be told to think briefly

**None of the three cheap ways to shorten Inkling's thinking passed, so full thinking at level 0.2 stays the bar for later edits: 238 of 240 right, about 153 thought tokens a request.**

[Plan](PLAN.md) · [Locked outputs](OUTPUTS.sha256) · [Grades](evidence/grade.json)

| Arm | Right of 240 | Repairs | Losses | Decode steps | Share of `full` | Thoughts cut |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `full`, level 0.2 | **238** | – | – | 38,380 | 100% | 1 |
| `ask`, "Think in under 30 words." | 236 | 1 | 3 | 35,395 | 92% | 0 |
| `ask0`, same at level 0 | 236 | 0 | 2 | 41,495 | 108% | 1 |
| `cap`, closed at 64 tokens | 146 | 0 | 92 | 16,920 | 44% | 240 |

An arm had to lose at most five more answers than it repaired and spend at most half the steps.

- **Asking does almost nothing.** The thoughts averaged 141 tokens instead of 153. At level 0 they were longer than without the request, at 166.
- **Cutting breaks the answer.** Every thought was still open at 64 tokens. Forcing an answer there lost 92 and repaired none.

**What this leaves open.** An edit that gets the same answers from much shorter thoughts would beat every plain mode tried here. These arms do not show whether one exists. One sentence, two levels and one cap were tried, not every prompt or cap.

This is a development measurement. The builder drew the items and holds the key, and ordinary code answers every item, so it supports no claim that Inkling is useful for them.
