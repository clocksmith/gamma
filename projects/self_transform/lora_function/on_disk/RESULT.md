North-star link: [G4, replace one specialist](../../README.md#replace-one-specialist) starts from a LoRA that does what cheaper help can't.
Headroom check: counted below for every adapter file we already hold, before any of them gets GPU time.

# We found no case for more GPU time among the 17 adapters we hold

**We found 17 different adapter files for Inkling 2 Mini on our machines. None has established a clear lead in right answers, on fresh cases, over the best way we know without an adapter.** So we spend no more GPU time on them, for speed either. Two of them did pass their own held-out tests against stock, by 11 and 16 answers with none lost, but one line of code does that job. This page counts finished tests and adds two checks made afterwards, on cases that were already public. No model was loaded for it.

| Adapter's job | The adapter | Without an adapter |
| --- | ---: | --- |
| [Cases under a written policy](../quick/policy/PLAN.md) | 138 of 141, by its author | A program written with these cases in view: 201 of 201 (new) |
| Fields from a document, empty when absent | 40 of 40, by its author | Stock: 12 of 40. With each 0 read as empty, a fix chosen after seeing its replies: 40 (new) |
| [GPU kernels](../kernel_line/PLAN.md) | 19 of 32, by its author | The given function, renamed: 32 of 32 |
| [Database queries](../quick/sql/RESULT2.md) | 109 of 128, then [52 of 64](../quick/sql/cost/RESULT.md) new ones | Looked-up examples: 104. The adapter won 13 and lost 8, and the rule asked for a lead of 8. Three fixed examples: 52 on the new ones |
| Database queries, older version | not run here | Its author scores it below the version we ran |
| [State tracking](../state/even/RESULT.md) | 118 of 120 | Stock after a thought: 119 |
| [Shorter thoughts, rank 32](../swift/RESULT.md) | 235 of 240 | Stock after a thought: 238 |
| [Shorter thoughts, rank 4](../swift/fresh/RESULT.md) | 117 of 120 | Stock asked to be brief: 118 |
| [Editing characters](../char/RESULT.md) | 61 of 240 | Stock after a thought: 199 |
| [Ledgers](../ceam/RESULT.md) | 30 of 40 | Stock after a thought: 40 |
| [Odd one out](../../odd_one_out/lora/RESULT.md) | 204 of 236 | Stock after a thought: 219 |
| [Rhyming verse](../../verse/lora/RESULT.md) | 2 of 24 | Stock after a thought: 14 of 23 |
| [A shop's rulebook](../../house_rules/RESULT.md) | 9 of 32 | Stock after a thought: 31 |
| [Byte ranges, two adapters](https://github.com/clocksmith/reploid/tree/main/docs/evidence/inkling-adapter-studies) | 15 and 18 of 24, where stock got 4 and 2 | One line of code. The key is made that way, so we cite no separate run |
| Cache checks and package versions, two adapters (same page) | 24 of 24 each | Stock: 24 of 24 each |

## The two new checks

**Policy cases.** [Our program](../quick/policy/policy.py) reads the rules and facts from the question, and gets all 201 cases of the author's three test files. This is a look back, not a blind test:

- We wrote the program after reading all 801 published cases. The key follows four habits that the question doesn't state, and we found them there.
- The 600 published training cases only choose among the 16 ways to read those habits. One way gets all 600, and the next best 599. The way that gets all 600 also gets the 201. No identical question is among the 600. The adapter also learned from 1,200 cases that aren't published.
- The adapter's card reports 45 of 45, 74 of 76 and 19 of 20. It doesn't say which 20 of the 80 paired cases it was asked, so we compare totals and not case by case.

**Empty fields.** In the author's published replies stock got 12 of 40 documents fully right, and the adapter 40. All 28 misses have 0 where the key wants an empty field, mostly for "zero data breach fines". With each 0 read as empty, stock gets 40 too. We chose that fix after seeing the replies. No key in this set holds a real 0, so it can't show what the fix would break elsewhere.

[check.py](check.py) does both in under a second and prints [these counts](check.txt). Two planted faults, a wrong decision and a neighbour's answer, passed on none of the 201 policy cases.

## What stays open

- **Fewer steps.** State tracking took 44% fewer steps than stock. [Three solved examples](../state/examples/RESULT.md) gave 89% of what a small cut of it saves, on 36 questions. Rank 32 of the shorter thoughts took 19% fewer. On new questions rank 4 took fewer steps, but more seconds than stock.
- **Kernel speed.** The planned GPU test of one PyTorch line is shelved. It never ran.
- **Invoices and charts.** By its author's count the fields adapter leads by 31 to 26 of 40 on invoices and by 33 to 31 on charts, and trails by 7 to 10 of 24 on short PDFs. That is against stock without a thought. With one, stock got all 10 invoices it was given, too few to settle the 40.

## Limits

- The first three rows use the authors' own counts. We have no marked run of those adapters.
- The program reads the fixed sentences of this policy set. It wouldn't read a policy in free text, and this set doesn't test that.
- "Without an adapter" isn't always cheaper: a thought costs many more tokens.
- We looked for the usual adapter file names on five computers. A renamed file could be missed.
- The first three rows and the last two rest on published cases, not on a fresh blind test.
- This says nothing about adapters that we don't hold, or haven't trained.
