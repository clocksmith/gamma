# Stock settles 16 of 40 ledgers at once and all 40 after a thought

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
