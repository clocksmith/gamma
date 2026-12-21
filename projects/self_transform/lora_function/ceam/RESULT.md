# Adapter 7 settles 30 of 40 ledgers at once, against 16 for stock, and stops Inkling from thinking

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
