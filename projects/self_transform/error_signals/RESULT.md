# Inkling's internal signals found one more wrong query than confidence and text did. The gate stays shut.

**Of 1,217 queries, 349 were wrong. Reviewing the 304 most doubtful, the new score found 221 of them and the strongest rival 220. [The rule](PLAN.md#measure-and-rule-fixed-now), fixed beforehand, asked for a lead of 8.** So the 1,216 fresh questions stay unopened for this test, and there is no second try with another probe.

[The plan](PLAN.md) · [Every number](evidence/development.json) · [Hashes of the answers](evidence/development.sha256), published before any was marked · [Goal G1](../README.md#g1-self-awareness)

## What was compared
Stock Inkling wrote one SQL query at once for each question, on 36 databases. Every score then ranked the same answers. The fits never saw an answer to the scored answer's key query.

**85 of the 349 wrong queries failed or returned nothing.** Running a query shows that, so every score puts these 85 first. The scores differ only on the other 1,132 queries, of which 264 were wrong. The last two columns are about those.

| Score | Wrong found, of 349 | Of the 264 that running does not show | AUC there |
| --- | ---: | ---: | ---: |
| **New:** all of the next row, and the internal signals | **221** | 136 | .811 |
| **`words`:** confidence, text and each database's record so far | **220** | 135 | .806 |
| `fitted`: the same without the words | 200 | 115 | .779 |
| Log-probability and the record so far | 197 | 112 | .767 |
| Log-probability of the whole query | 193 | 108 | .765 |
| Lowest log-probability of a name | 187 | 102 | .722 |
| Asked itself: "is this query right?" | 185 | 100 | .693 |
| Lowest log-probability | 184 | 99 | .703 |
| Length | 167 | 82 | .679 |
| Lowest margin | 152 | 67 | .581 |
| Mean log-probability | 149 | 64 | .596 |
| The database's record so far, alone | 145 | 60 | .589 |

The new score raised 83 false alarms and missed 128 wrong queries. For `words` it was 84 and 129. Reviewing 10%, the new score found 113 and `words` 115; reviewing half, 297 and 298. With whole databases drawn again, the lead lies between −6 and +14 in 95 of 100 draws, with 1 in the middle. The fits were not made again for each draw, so the true range is wider.

**A second reading, on databases without a record,** counts differently: the fits saw no answer on the scored answer's database, and a quarter was reviewed on each database by itself. There the new score found 192 and `words` 189. Its AUC, the mean over databases, was lower: .847 against .857, the 85 included. The plan had forecast no lead there. This reading decides nothing.

## What it means
- **The internal signals showed no gain worth using here.** The probe on the state after pass 3, the scores of passes 1 and 2 and the experts' margins came on top of a rival that already used confidence and text.
- **The rival was stronger than we planned for.** We had simulated it at an AUC of .70 to .75, and it reached .853 with the 85 included, as in the plan's count. That left less to gain: 304 was the most that anyone could find, and it found 220.
- **Several ordinary signals together find more than one alone.** `words` found 27 more than the log-probability of the whole query. Most of that, 20, came from the words of questions and queries on databases it knew. On new databases the words added 4. It also needs about 1,200 marked answers, a Yes or No from Inkling and a run of each query. We had not claimed any of this beforehand, so it needs its own test.

## What it does not mean
- It does not show that the states know nothing. The interval allows a real gain, and our way of reading the states may be poor. The saved states themselves are sound: every value is finite, none is constant, and no two answers share a row.
- It says nothing about answers after thinking, other tasks, or other ways of reading the states.

This is the third miss for signals of this kind, after [readouts](../readouts/RESULT.md) and [coda_skip](../coda_skip/RESULT.md). There the answers were one word long, here whole queries.

## Cost
4.4 hours of computing on 12 lanes of the CPU, 34 GB at most. 37,203 tokens were written, 43,795 tokens of shared text read once, 21,581 read one at a time, and 27,991 went into the Yes or No. The second half would have cost as much again.

## Next
As the plan says, a check that costs more: Inkling thinks about its own query, or asks another model. That is [G2](../README.md#g2-intervention). On new databases, the confidence to beat there is `words` without a record, with its full cost.

*Corrected on the day it was published, after an independent reviewer had read it. The first version did not say that 85 wrong queries show when run, which made every AUC look better. It also set the second reading beside the first as if both counted alike. The verdict is the same.*
