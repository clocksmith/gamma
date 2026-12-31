# Asking a second model first doesn't pay on this SQL test. Alone, that model beats Inkling.

**Two models answered the same 1,217 questions: Inkling 2 Mini and Gemma 4 26B. A new method joins both and sends doubtful requests to a third, dearer model. It is expected to get 993.3 right, and the best of eleven simpler methods 1,015.7. [The rule](PLAN.md#the-rule-fixed-now), fixed beforehand, asked for a lead of 30. This is 22.4 behind.** The third model never ran, and its hit rates are the plan's assumption. So there is no pilot of it and no 20-hour test on fresh questions, which stay unopened for this.

**Without Inkling, Gemma got 936 right. Inkling got 868.** Both are counts. With the databases drawn again, Gemma's lead of 68 lies between 32 and 104 in 95 of 100 draws. Gemma was ahead on 27 of 36 databases and behind on 5.

[The plan](PLAN.md) · [Every number](evidence/read.json) · [Hashes of the answers](ANSWERS.sha256), published before any was marked · [Audit](AUDIT.md) · [Goal G2](../README.md#g2-intervention)

## What was compared
The questions are Spider's, from [G1's study](../error_signals/RESULT.md). Both models wrote one SQL query directly, without a thinking step, from the same prompt. Inkling had done so earlier on another computer.

**The new method** takes the answer that is more likely right and sends the 304 most doubtful requests to the third model, the decider. The plan assumes that the decider mends 60% of Inkling's wrong answers and spoils 10% of the right ones. Rows that use a decider or a thought are expected values. The others are counts.

`words` is G1's strongest score for doubt: confidence, the words of question and query, and whether the query runs and returns rows.

**Costs are matched.** A method without Gemma may spend Gemma's cost on more calls or thoughts. A method without Inkling may spend Inkling's.

| Method | Right, of 1,217 | Asks the decider | Thinks |
| --- | ---: | ---: | ---: |
| `words` asks the decider, more often | **1,015.7**, expected | 671 | |
| Gemma asks the decider by its own doubts, **without Inkling** | 1,008.0, expected | 660 | |
| `words` asks the decider, then Inkling thinks about others | 994.9, expected | 304 | 294 |
| **New method** | **993.3**, expected | 304 | |
| `words` asks the decider | 984.8, expected | 304 | |
| Gemma, but Inkling where Gemma's query fails or returns nothing | **959** | | |
| The more likely of the two answers | **959** | | |
| Inkling thinks where the new method's doubts say so | 939.7, expected | | 447 |
| Gemma alone | **936** | | |
| Inkling thinks where `words` says so | 935.5, expected | | 598 |
| Gemma where Inkling's query fails or returns nothing | **912** | | |
| Inkling alone | **868** | | |

**Two choices favour the rivals, and the verdict doesn't hang on them.** Ollama didn't say how many prompt tokens came from its cache, so all 1.47 million count, about four times the planned price. And the rivals' numbers of calls were picked on these same marks. At the planned price the new method is 17.8 behind. Against `words` with the same 304 calls, and nothing charged for Gemma, it leads by 8.5, still far from 30. With a stronger decider, which mends about 80% and spoils about 5%, it is 64.9 behind.

## What was measured
| Where | Requests | Inkling right | Gemma right | Repaired | Spoiled |
| --- | ---: | ---: | ---: | ---: | ---: |
| Everywhere | 1,217 | 868 | 936 | 137 of 349 (39%) | 69 of 868 (8%) |
| The quarter that `words` doubts most | 304 | 90 | 170 | 91 of 214 (43%) | 11 of 90 (12%) |
| The same without Inkling's failed queries | 219 | 90 | 126 | 47 of 129 (36%) | 11 of 90 (12%) |

- **Whom to ask is worth more here than whether to use the reply.** Say that Gemma answers a quarter of the requests and always replaces Inkling. A quarter drawn by chance gains 17. The quarter that `words` doubts most gains 80, and 44 of its 91 repairs are queries that visibly failed. A perfect choice between the two answers there would add 11 more.
- **There is less to choose than we had thought.** Doubtful right answers were spoiled 1.6 times as often as others, where [our earlier table](../NOT_RUN.md) took 2.8.
- **The fit that picks the more likely answer adds nothing.** Where both queries ran and only one model was right, it took Gemma's every time: 93 repairs and all 46 losses.
- **The two models share many mistakes.** Both were wrong on 212 requests. On 106 of these their queries returned the same rows in the same order, so agreement can't show them. A perfect choice between the two answers everywhere would give 1,005.
- **Agreement does help to find mistakes, but not enough.** With it, a list of 304 holds 239 of Inkling's 349 wrong answers, without it 214. These fits had seen no answer on the database in question. G1's 220 came from fits that had.

**Against the forecast:** we guessed that Gemma gets 75% right, and it got 77%. We guessed 48% repaired and 14% spoiled. Both were lower.

## What it means for G2
- **On this task, Inkling isn't the model to put in the middle.** Gemma alone does better. Gemma with the decider is expected to do better than the new method: it leaves Inkling out and makes 356 more calls to the decider instead. That holds where Gemma may see everything.
- **Gemma alone missed 990,** the 81% at which the plan would have said that little is left of G2 here.
- **As the plan says, no other prompt, list or second try with Gemma.** Its measured rates, 39% repaired and 8% spoiled, stand for a local helper that answers directly. They don't replace the 60% and 10% assumed for one that thinks first.
- **Asking Inkling twice, [the test named next](../NOT_RUN.md), isn't run either.** Its hope was a better list. Agreement with a stronger model made the list better by 25. Our draft of that test, written before Gemma's run and not published, asked for 45. *Simulated*, a lead of 25 passes its 10-hour test 19 times in 100, and a 20-hour one 35 times. We think it unlikely, but haven't measured, that Inkling's own second answer does better than Gemma's.

## What it does not mean
- It says nothing about a helper that thinks first, about another task, or about how good the decider really is.
- Spider has been public since 2018. Either model may have seen its questions in training, so 77% isn't a forecast for new databases.
- The plan didn't name these counts: 948 and the other gains of a quarter, the 1,005, the interval, and the databases ahead and behind. They need their own test.

## Cost
**3.2 hours of answering, 3.7 from start to end, where the plan said 0.5 to 1.1.** Ollama ran the model on Orin's processor, about 10 of 12 cores, and not on its GPU. We don't know why. We expect that this changed the time and not the marks. A question took 9.6 seconds on average, the median was 6.4. 47,677 tokens were written, 6,072 of them outside the answers. 13 answers were cut at 200 tokens, and 3 of these were right. The model held about 20 GB, and at least 16.6 GB stayed free. A live model service on the same computer never restarted. The start and end, the cores, the 20 GB and the median come from the run's log and records, not from the reader.

## Code
[`code/`](code/v4) holds what ran, and [CODE.sha256](CODE.sha256) its hashes from before the run. [sides.py](code/v4/sides.py) is the rule, [read_gemma.py](code/v4/read_gemma.py) the reader. The 27 tests need G1's and version 3's files beside them. Spider's questions, keys and databases aren't here.

*An independent reviewer read this page before it was published. It agreed with the verdict and had us correct the reason for Gemma's price, the rows that both models share, and which rates replace which.*
