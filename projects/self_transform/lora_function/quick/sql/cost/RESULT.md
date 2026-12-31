North-star link: [G4](../../../../README.md#g4-specialization) accepts "cost at equal quality", with everything charged.
Headroom check: three solved questions that never change cost what the LoRA costs, and they got as many right.

# Result: the SQL LoRA isn't worth it for cost either

**Three fixed examples in the prompt match the LoRA, 52 of 64 each, for the same price.** So [the rule](PLAN.md#the-rule), published before the first answer, closes the test at 64 questions. It asked for at least 2 more right than a prompt that costs the same. The other 64 questions stay unasked. G4 stays at zero qualified skills.

| Arm | Before the question | Right of 32 | Next 32 | Right of 64 | Tokens written | The LoRA's least saving |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `lora` | the tables | 27 | 25 | **52** | 1,899 | |
| `fixed` | three solved questions that never change, the tables, five sentences on the form | 26 | 26 | **52** | 1,648 | none, 10% dearer |
| `fast` | three looked-up solved questions, the rest the same | 26 | 24 | 50 | 1,969 | 16% |
| `one` | one looked-up solved question, the rest the same | 24 | 24 | 48 | 2,040 | 8% |

"Least saving" is the lowest of the six ways of counting in [the plan](PLAN.md#the-rule).

| The LoRA against | Only the LoRA right | Only the prompt right | A coin toss does as well |
| --- | ---: | ---: | ---: |
| `fixed` | 5 | 5 | 62 in 100 |
| `fast` | 6 | 4 | 38 in 100 |
| `one` | 9 | 5 | 21 in 100 |

**What it adds to [round 2](../RESULT2.md).** That round compared the LoRA with looked-up examples and found that it reads less. Nobody had asked for fixed examples without a thought. They are read once and then kept, they need no search through 6,929 solved questions, and here they were as right as the LoRA.

## Checks

- The answers' [hashes](ANSWERS.sha256) were pushed before each half was marked. The files are the same on both computers.
- [read.py](read.py) applied the rule. An independent reviewer had blocked its first version, and it was mended before any mark.
- The grader refused the second half at first, because [one database wasn't on its list](PLAN.md#limits). Its hash was published before any mark of that half existed.
- Every reply held a query.

## Limits

- 64 questions can't show that two ways are equally good. They show that this LoRA has no lead worth another 64 under our rule.
- `fixed` wins on price only where a server keeps the three examples in memory. Read afresh for every question, they would cost more than the LoRA.
- The questions share databases, so the coin toss flatters every difference.
