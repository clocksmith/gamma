# With blocks 6 to 17 in, Inkling skips its thought on ledgers, and #7 stops as a G4 target

**The [frozen cost test](COST.md) fails at its first condition.** With blocks 6 to 17 of adapter 7 in and thinking at level 0.2, Inkling opened no thought on any of the 40 ledgers and got 31 right. Stock's thought, run again in the same process, got all 40. Keeping the answers needed 38, with at most 2 net losses; `core-think` lost 9 and gained none. Passing needs `core-think` to keep the answers, so the rivals still running cannot change this. By the plan, #7 stops as a G4 target and is G4's second miss.

[Locked answers](OUTPUTS.sha256), pushed before grading · [Reading](evidence/cost-read-costA.json) · [Reader](cost_read.py), committed before any answer existed · [Grades](evidence/grade-costA.json)

| 40 short ledgers, thinking level 0.2 | `stock-think` | `core-think` |
| --- | ---: | ---: |
| Right (trimmed) | 40 | 31 |
| Right letter | 40 | 33 |
| The 32 with an answer | 32 | 26 |
| The 8 without: unknown, unsupported, malformed | 8, 0, 0 | 5, 3, 0 |
| The 16 pairs with both twins right | 16 | 10 |
| Thoughts opened, of 40 | 40 | 0 |
| Thought tokens | 29,715 | 0 |
| Decode steps | 30,451 | 635 |
| Serving seconds, same process, turns alternating | 5,086.5 | 1,688.8 |
| Installing and removing, seconds | | 0.37 |

**What the adapter improved, and what the part kept.** The whole adapter took stock at once from 16 to 30 of 40. Blocks 6 to 17 alone got 32 at once, and 31 here. They opened a thought on all 60 nearby questions, but on none of the ledgers. So the plan reports the part as stopping the thought on ledgers. With them in, Inkling answers a ledger at once whether asked to think or not. That is a fast mode at 31 to 32 of 40, not a match for stock's thought at 40.

**The run counts.** `stock-think` gave stock1's locked replies on all 40. After every batch, each stored tensor was the one loaded, so removing the part restored stock each time.

**`costB` was stopped, unread.** It ran `stock-0.1`, `stock-brief` and `fewshot`, which could not change the verdict, and it shared Jupiter with #3's first stage. It was stopped after 24, 24 and 36 of 40 ledgers. Those answers are [locked](OUTPUTS.sha256) and not graded, so the rivals and the few-shot control are not reported.

**Next.** By the [regime audit](../AUDIT.md)'s first rule, the next target screens stock's thought first. [#3, state tracking](../state/PLAN.md), is in its first stage on questions drawn with its author's own generator.

## Locating: blocks 6 to 17 keep the ledger gain at once and leave the nearby thought alone

**Two parts separate, by the readings [fixed before they ran](LOCATE.md).** Adapter 7's 60 matrices in blocks 6 to 17 (`core`), installed alone, get 32 of 40 ledgers at once, against 30 for the whole adapter and 16 for stock. With them in, Inkling opens a thought on all 60 nearby questions and gets all 60 right after it. The adapter without blocks 18 to 23 (`no-coda`) gets 29 and also opens all 60. So #7 is not G4's second miss. Nothing is fitted yet. The [regime audit](../AUDIT.md) and the plan's few-shot control come first, and stock after a thought still gets all 40.

[Locked answers](OUTPUTS.sha256), pushed before grading · [Readings](evidence/locate-read.json) · [Reader](locate_read.py), committed before grading

| Part, installed alone | Matrices | Ledgers right at once, of 40 | The 32 with an answer | Readable pairs, both letters right (stock) | Thoughts opened, of 60 nearby | Right after a thought, of 60 | Reading |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Stock | 0 | 16 | 16 | 5 | 60 | 60 | |
| `all` | 120 | 30 | 25 | 13 (5) | 0 | 38 | carries, stops |
| `qk`, queries and keys | 48 | 15 | 15 | 3 (5) | 60 | 60 | |
| `relpos`, relative position | 24 | 16 | 16 | 5 (5) | 60 | 60 | |
| `vo`, values and outputs | 48 | 29 | 24 | 10 (5) | 0 | 33 | carries, stops |
| `stem`, blocks 0 to 5 | 30 | 19 | 19 | 4 (5) | 60 | 60 | |
| **`core`, blocks 6 to 17** | 60 | **32** | **26** | **11 (4)** | **60** | **60** | **separates** |
| `coda`, blocks 18 to 23 | 30 | 16 | 16 | 5 (5) | 5 | 31 | stops |
| `no-vo` | 72 | 20 | 20 | 6 (5) | 60 | 60 | |
| `no-qk` | 72 | 30 | 26 | 12 (5) | 0 | 32 | carries, stops |
| `no-relpos` | 96 | 28 | 24 | 12 (5) | 0 | 35 | carries, stops |
| `no-stem` | 90 | 31 | 25 | 12 (4) | 0 | 17 | carries, stops |
| `no-core` | 60 | 19 | 19 | 4 (5) | 2 | 44 | stops |
| **`no-coda`** | 90 | **29** | **24** | **12 (5)** | **60** | **60** | **separates** |

A readable pair is one where both arms gave a letter A to D on both twins, so stock's count depends on the part it is read against.

**The run counts.** Run part by part, `all` gave adapter1's locked replies on all 40 ledgers and all 60 nearby questions, with the same prompts, decode steps and thought records. So the parts runner reproduces ask.py's. Every part's receipt matches stock's inputs, every row matches stock's prompt, and every part passed the three-pass check. After each part, every stored tensor was the one loaded.

**Where each lives, from overlaps the screen did not test directly.** Every set holding both the value and output matrices and blocks 18 to 23 opens at most 5 thoughts. Every set missing either opens all 60. Every set holding both the value and output matrices and blocks 6 to 17 gets 28 or more ledgers. Every set missing either gets 20 or fewer. So the gain fits values and outputs in blocks 6 to 17, and the stopped thought fits values and outputs in blocks 18 to 23. No part held only those matrices in those blocks.

**`core`'s gain.** Against stock at once it gained 18 and lost 2. Against the whole adapter it gained 3 and lost 1, with the same reply on 35 of 40, which is not a claim that it beats the adapter. [pairs.py](pairs.py) counts:

- 10 decisions corrected and 3 broken;
- 2 citations repaired and 1 broken;
- 3 replies repaired in format;
- 6 abstentions gained, and 2 wrong U's on ledgers that have an answer.

By family, out of 8: supersession 8 (stock 4), cutoff 6 (5), alias 6 (3), surface 6 (4). Out of 4: missing 4 (0), decoy 2 (0). Decoys accepted: 5, against stock's 15.

**After a thought, `core` thinks less.** On the 60 nearby questions it took 4,976 decode steps against stock's 5,751, 13.5% fewer, with 4,198 thought tokens against 4,973, and got every answer right. `no-coda` took 5,027. Stock is at the ceiling here, so this shows a saving without loss, not a gain. Serving seconds ran beside other jobs, so they are not compared.

**Limits.** These are the development ledgers and the nearby questions already graded, and the builder has read both keys. This locates; it does not test. By the owner's bar relayed on 2026-12-20, a replacement must match stock's thinking on fresh cases at lower total cost, or beat it at comparable cost, without hurting nearby abilities. `core` at once gets 32 of 40 against stock thinking's 40. That makes it a fast mode that keeps the thought, not skill #1. `core` with a thought on the ledgers has not run.

## The whole adapter: 30 of 40 at once, and no thought

**Two verdicts, as [named before grading](PLAN.md).** As a teacher under the frozen rule, adapter 7 misses: it gets 30 of 40 at once where 38 were needed to come within 2 of stock's thinking, and it breaks nearby questions after a thought. By GOALS' bar for starting to fit, it passes: 14 more right than stock answering the same way, with the gain on the ledgers that have an answer and in readable twin pairs, not in abstention or format alone. It beats stock at once, not thinking.

[Locked answers](OUTPUTS.sha256), pushed before grading · [Grades](evidence/grade-adapter1.json) · [Pairs](evidence/pairs-adapter1.json) · [Nearby](evidence/near-adapter1.json)

| 40 short ledgers | Stock at once | Adapter at once | Stock after a thought |
| --- | ---: | ---: | ---: |
| Right (trimmed) | 16 | 30 | 40 |
| Right letter | 20 | 34 | 40 |
| The 32 with an answer | 16 | 25 | 32 |
| The 8 without: unknown, unsupported, malformed | 0, 6, 2 | 5, 3, 0 | 8, 0, 0 |
| The 16 pairs with both twins right | 3 | 10 | 16 |
| Decode steps | 728 | 617 | 30,451 |
| Serving seconds, 12 lanes | 2,069 | 1,967 | 6,851 |

**The rule, step by step.**

1. 8 more than stock at once: 30 against 16. Passes.
2. Thinking got 40, so the adapter needed 38 with at most 2 net losses: it lost 10 and gained none. Misses.
3. More than 15: passes.
4. At most 3 net losses on the 60 nearby questions in each arm: at once it gained 16 and lost 3; after a thought it lost 22. Misses.

**Starting to fit.** Step 1 passes. On the 32 ledgers with an answer it gets 25 against 16. Of the 15 pairs where both arms gave a readable letter on both twins, 13 have both letters right with the adapter against 5 without: 10 gained, 2 lost. So fitting starts.

**Where the gain is.** Against stock at once it gained 17 and lost 3: 12 gained on ledgers with an answer and 5 on those without, all five by saying U. [pairs.py](pairs.py) counts 11 decisions corrected and 2 broken, 1 citation repaired and 2 broken, 3 replies repaired in format, and 5 abstentions gained with 1 wrong one. Decoys accepted fell from 15 to 5. By family, out of 8: supersession 8 (stock 4), cutoff 7 (5), alias 4 (3), surface 6 (4); out of 4: missing 4 (0), decoy 1 (0).

**It stops Inkling from thinking.** With the adapter in and thinking level 0.2 in the prompt, Inkling opened a thought on none of the 60 nearby questions; stock opened one on all 60. After a thought stock got all 60 right; the adapter got 38, all at once, losing all 12 sums, 6 facts, 3 copies and 1 code result. At once it did better than stock on these questions, 41 against 28, mostly by writing the JSON string asked for. Any first-result claim needs this fixed: a change that matches the adapter here would also break thinking.

**Long ledgers.** On the 12 padded ledgers the adapter got 5 against stock's 3, a lead of 2 where the plan asks 4. On the same 12 short, both got 7. So no claim is made for padded ledgers.

**Cost.** At once the adapter used 2% of thinking's decode steps and 29% of its serving time for 30 of 40 against 40. It is not the same quality at lower cost.

**Passes.** The plan runs the second and third passes off only if the adapter qualifies as a teacher, so those runs do not follow from this rule. Locating the skill under GOALS starts instead, and also asks which part stops the thought.

## Stock

**There is room, so the adapter arms run.** Stock answering at once got 16 of 40 right, and the [frozen check](PLAN.md) opens at 32 or fewer. After a thought stock got every one right, at 42 times the decode steps and 3.3 times the serving time, since reading a ledger of about 900 tokens dominates an answer at once. Under step 2 of the rule, the adapter must therefore get at least 38 of 40 at once, at most 2 net losses to thinking, to qualify. Its arms started on 2026-12-20 at 21:21 ET.

[Locked answers](OUTPUTS.sha256), pushed before the key was read · [Grades](evidence/grade-stock1.json) · [Nearby grades](evidence/near-stock1.json) · [Grader](grade.py)

| Stock, 40 short ledgers | At once | After a thought |
| --- | ---: | ---: |
| Right (trimmed) | 16 | 40 |
| Right, exact lines | 15 | 40 |
| Right letter | 20 | 40 |
| The 32 with an answer | 16 | 32 |
| The 8 without: unknown, unsupported, malformed | 0, 6, 2 | 8, 0, 0 |
| The 16 pairs with both twins right | 3 | 16 |
| Decode steps | 728 | 30,451 |
| Serving seconds, 12 lanes | 2,069 | 6,851 |

**What the rule needs from the adapter, at once.**

1. 24 or more right, 8 more than stock at once.
2. Thinking got all 40, so 6 more than thinking is impossible. The other branch needs at most 2 net losses to thinking, which is 38 or more right, in 15,225 decode steps or fewer.
3. More than 15 right.
4. At most 3 net losses on the 60 nearby questions, at once and after a thought.

**Where stock goes wrong at once.** Of 24 wrong answers, 15 accept a decoy: a record on the right entity or link that does not count by role, scope, date or a superseded ID. Six are other mistakes, two cite another entity's record, and one cites a record not in the prompt. Stock never says U at once: on the 8 ledgers with no answer, it gives a letter 6 times and malformed text twice. By family, out of 8 each: supersession 4, cutoff 5, alias 3, surface 4; and none of the 4 missing or the 4 decoy cases.

**Padded ledgers.** On the 12 padded to as many as 2,712 tokens, stock at once got 3 right, against 7 on the same 12 short: 4 lost, none gained.

**Nearby questions, stock.** At once 28 of 60: all 12 JSON and all 12 code, 4 of 12 facts, and none of the copies or sums. Of the 32 misses, 30 wrap the reply in a one-key object such as `{"answer": "7"}` where a JSON string was asked for, and 23 of those hold the right value. So at once these questions mostly measure format, and with no copy or sum right they cannot show a loss there. After a thought, 60 of 60, in 5,751 decode steps, which makes that arm the stronger damage check.

**Limits.** As in the plan: our prompts state which records count, so scores are not comparable with the adapter author's 34 of 120 for stock. Thinking runs only at level 0.2. Families of 4 or 8 are counts, not percentages.
