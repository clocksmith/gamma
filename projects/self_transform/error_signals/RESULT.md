# Inkling's internal signals found one more wrong query than confidence and text did. The gate stays shut.

**Of 1,217 queries, 349 were wrong. Reviewing the 304 most doubtful, the new score found 221 of them and the strongest rival 220. [The rule](PLAN.md#measure-and-rule-fixed-now), fixed beforehand, asked for a lead of 8.** So the 1,216 fresh questions stay unopened, and there is no second try with another probe.

[The plan](PLAN.md) · [Every number](evidence/development.json) · [Hashes of the answers](evidence/development.sha256), published before any was marked · [Goal G1](../GOALS.md#g1-self-awareness)

## What was compared
Stock Inkling wrote one SQL query at once for each question, on 36 databases. Every score then ranked the same answers. The fits never saw an answer to the scored answer's key query.

| Score | Wrong ones among the first 10% | **25%** | 50% | AUC |
| --- | ---: | ---: | ---: | ---: |
| **New:** all of the next row, and the internal signals | 113 | **221** | 297 | .857 |
| **`words`:** confidence, text and each database's record so far | 115 | **220** | 298 | .853 |
| `fitted`: the same without the words | 111 | 200 | 293 | .833 |
| Log-probability and the record so far | 108 | 197 | 293 | .824 |
| Log-probability of the whole query | 108 | 193 | 292 | .823 |
| Lowest log-probability of a name | 104 | 187 | 280 | .790 |
| Asked itself: "is this query right?" | 107 | 185 | 253 | .768 |
| Mean log-probability | 92 | 149 | 226 | .694 |

At 25%, the new score raised 83 false alarms and missed 128 wrong queries. For `words` it was 84 and 129. With whole databases drawn again, the lead lies between −6 and +14 in 95 of 100 draws.

**On databases without a record,** as a second reading: 192 found against 189, with an AUC of .847 against .857. The plan had forecast no lead there. This reading decides nothing.

## What it means
- **The internal signals added nothing worth using here.** The probe on the state after pass 3, the scores of passes 1 and 2 and the experts' margins came on top of a rival that already used confidence and text.
- **The rival was stronger than we planned for.** We had simulated it at an AUC of .70 to .75, and it reached .853. That left less to gain: 304 was the most that anyone could find, and it found 220.
- **Ordinary signals together are useful.** `words` found 27 more than the log-probability of the whole query and 71 more than its mean. It needs no access to Inkling's states. We chose none of this beforehand as a claim, so it needs its own test.

## What it does not mean
- It does not show that the states know nothing. A small gain could be hidden: the interval reaches +14.
- It says nothing about answers after thinking, other tasks, or other ways of reading the states.

This is the third miss for signals of this kind, after [readouts](../readouts/RESULT.md) and [coda_skip](../coda_skip/RESULT.md). There the answers were one word long, here whole queries.

## Cost
4.4 hours of computing on 12 lanes of the CPU, 34 GB at most. 37,203 tokens were written, 43,795 tokens of shared text read once, 21,581 read one at a time, and 27,991 went into the Yes or No. The second half would have cost as much again.

## Next
As the plan says, a check that costs more: Inkling thinks about its own query, or asks another model. That is [G2](../GOALS.md#g2-intervention), and `words` is the confidence it has to beat.
