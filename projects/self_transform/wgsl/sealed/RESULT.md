# There is room in WGSL logic repair

**Thinking Inkling repaired 44 of 48 new tasks. Answering at once it repaired 27. The plan needed a gap of 8 and at most 32 at once, so WGSL repair stays a candidate skill.**

[Plan](PLAN.md) · [Locked answers](OUTPUTS-1.sha256) · [Totals](evidence/tally-1.json)

| Stock Inkling, level 0.2 | Solved of 48 | Logic, of 36 | Syntax, of 6 | Both, of 6 | Compiled | Thought tokens | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| At once | 27 | 22 | 2 | 3 | 42 | 0 | 897 |
| At once, with notes | 26 | 20 | 3 | 3 | 43 | 0 | 1,411 |
| Thinking | **44** | 34 | 6 | 4 | 46 | 36,191 | 5,539 |
| Thinking, with notes | **44** | 33 | 6 | 5 | 45 | 32,290 | 6,074 |

- **The gap is mostly logic.** Thinking repairs 12 more logic faults than the better of the two immediate arms.
- **The notes no longer help.** On the [old tasks](../RESULT.md#without-a-thought), where 13 of 18 misses did not compile, they raised immediate answers from 6 to 10. Here most answers compile, and the notes change the total by one.
- **Quality has little room above thinking.** Four misses are left at level 0.2. A trained edit's likely value is reaching thinking's answers without the thought, about 750 tokens a request.

The set has now been used for stock. It has one use left, for a trained edit that was chosen without it. The builder has seen totals only, apart from one task name that a failed launch printed; that task was replaced before any answer. Thinking at 0.9 has not been run here and must be before any claim about quality.
