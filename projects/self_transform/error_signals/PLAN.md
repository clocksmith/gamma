North-star link: G1, find errors better than ordinary confidence. A win shows that, on databases where some answers were already checked, Inkling's internal signals point at wrong answers that its scores and the record so far miss.
Headroom check: at about 28% wrong, reviewing a quarter of 1,217 answers finds about 85 wrong ones by chance and 168 by the strongest rival (simulated at AUC .70). The most possible is 304. The development run measures the real gap before any fresh question is asked.

# Do Inkling's internal signals find wrong queries that its confidence misses?

**Fixed on 2026-12-24, before Inkling wrote any of these answers.** Numbers about this test are simulated or carried over from other runs. An independent reviewer read the plan and the code twice; the first reading led to nine changes.

[Goal G1](../README.md#g1-self-awareness) · [What ran before](GRADED-RUNS.md) · [The draw's hashes](DRAW.sha256) · [What the run is pinned to](PINS.sha256)

**Hypothesis.** While Inkling writes a query, signals inside it show mistakes that the scores of the written words do not.

## Setting
Stock Inkling writes one SQLite query at once. Its answer is opened, so it cannot think first. The prompt is the `told` text of [the SQL skill's round 2](../lora_function/quick/sql/ROUND2.md) with round 1's three examples. The query is marked by running it. **The fresh questions are new, but their databases are not:** other answers there were already checked. That is a recurring job.

**Why this setting.** [A study of text-to-SQL](https://arxiv.org/abs/2607.06799) tried a classifier on embeddings, log-probability and self-consistency. It reached an AUC of .768 on databases it had answers for, and .661 on new ones. Plain log-probability reached .669. Its questions came from BIRD, a harder set than Spider. So a gain is plausible on known databases, and already known to fail on new ones.

**Why written queries.** In [both](../readouts/RESULT.md) [earlier misses](../coda_skip/RESULT.md) the answer was one word, and its score held what the states knew. A query has about 34 tokens. Their scores mix "is this right?" with "could it be worded otherwise?".

## The two sides
| Side | What it uses |
| --- | --- |
| **Rivals: ordinary confidence and text** | Log-probability, margin and entropy of the tokens. Inkling's own Yes or No to "is this query right?". Lengths and keyword counts. Whether the query runs and returns rows. The words of the question and query. **The share of wrong answers so far on the same database** |
| **New score** | All of that, plus: a probe on the state after pass 3; how passes 1 and 2 scored each written token; the lead of the 8th expert over the 9th |

**There are eleven rivals.** Three are fits: `fitted` (all but the words), `words` (all of it), and log-probability with the share so far. Eight are single signals. The share never counts the scored answer or another answer to its key query. A query that fails or returns nothing is wrong for certain, so every score puts it first.

## Questions
Both parts come from Spider's training part. Its development part stays whole for the SQL skill's blind test. Left out: the databases of the three examples, tables over 3,000 characters, every key query that round 2 shows as an example, and keys that fail or return nothing.

| Part | Databases | Key queries | Questions |
| --- | ---: | ---: | ---: |
| Development | 36 | 636, 13 to 24 on each | 1,217 |
| Fresh | the same 36 | 636 others | 1,216 |

**Two queries count as one key query if they read the same tables and return the same rows.** Each key query stays in one part and one fold, with at most two questions.

## Measure and rule, fixed now
A reviewer reads the **25%** of answers that a score ranks as most doubtful. We count wrong answers found, wrong answers missed and false alarms. 10% and 50% are reported and decide nothing.

1. **Development gate.** Fits never see the scored answer's key query. Go on only if at least 15% of the answers are wrong and the new score finds at least **8 more** than the strongest rival. This only decides whether the second half is worth its cost.
2. **Fresh test.** Everything is fitted on the development answers. The hash of all review lists is published before marking. The new score is held against whichever finds most **on the fresh answers**: the rival chosen in step 1, `fitted` or `words`. **Pass:** it finds at least **15 more**; a coin tossed once for each key query on which the two differ does as well at most 1 time in 20; and the lead stays above zero whichever database is left out.
3. Anything else is a miss. There is no second try on these questions.

**A pass may say:** this bundle of internal signals finds more wrong queries than confidence and text at 25% reviewed, on 36 recurring Spider databases, for queries written at once.
**It may not say** anything about new databases, which part of the bundle did it, answers after thinking, or repairs.

**Reported beside it, deciding nothing:** the same answers scored by fits that saw no answer on their database. **Forecast: no lead,** as in the study (.661 against .669).

| True AUC, rival → new | Mean fresh lead | Gate opens | Fresh passes | Both |
| --- | ---: | ---: | ---: | ---: |
| .70 → .70 (nothing there) | −4 | 1% | 0.1% | 0% |
| .70 → .74 | +9 | 45% | 12% | 4% |
| **.70 → .76** | **+15** | **83%** | **44%** | **37%** |
| .70 → .78 | +22 | 97% | 81% | 79% |
| .70 → .80 | +29 | 100% | 97% | 97% |
| .75 → .81 | +17 | 90% | 52% | 46% |

**A real gain of .06 in AUC is missed about 6 times in 10, and one of .04 almost always.** Only a gain of about .08 or more is seen reliably. So a miss does not show that the states know nothing. ([power.py](power.py), 1,000 simulated runs a row, [output](evidence/power.txt).)

## Cost
Each stage takes about 94,000 steps, 40,000 tokens read together and **4.75 CPU hours. Both take 9.5.** A step is one token for one question: 34 written, 17 of the question and 26 for the Yes or No. The hours use round 1's measured seconds. Memory: at most about 40 GB with 12 lanes.

## What saved answers say (development evidence only)
[Forced choices](evidence/saved_choices.txt) · [two-way choices with states](evidence/saved_states.txt) · [written answers after a thought](evidence/saved_written.txt)

On 480 forced choices confidence finds 84 of 250 wrong answers at 25%; adding passes 1 and 2 changes that by −1 (−8 to +4). On 960 two-way choices with states it finds 95 of 117; adding the probe changes that by 0 (−6 to +7). **One-word answers are not worth another test.**

## If it misses
At the gate, no gain worth the second half showed, and the fresh questions stay unopened. On the fresh test, the gain did not reach 15. **Either way, no further probe variation.** Next is a check that costs more: ask twice, or let Inkling think about its own query. That leads into G2.

## Limits
- The study did not give log-probability the record so far. Part of its .768 may only say which databases are hard, and our rival knows that.
- Stock's error rate without a thought is unknown. Round 1 let it think, and 31 of 128 were wrong with examples.
- A win holds for databases with about 34 checked answers each. Some published keys are wrong, and stock may have seen Spider.

## Files
Spider's questions, queries and databases are not published here, only their hashes. `steps.sh` names every step in order. [record.py](record.py) runs beside the runner's `quick.py` and `shared.py`, in the versions that [PINS.sha256](PINS.sha256) names; those two are published with the runner. Before the 1,217 answers, 16 made-up questions tested the recorder. They are not from Spider and decide nothing. A second reading in one piece gave the same 356 tokens, with scores at most 0.002 apart, and memory reached 31 GB.
