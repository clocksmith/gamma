North-star link: G2, choose when to ask an outside model. This run replaces the guess under every G2 plan so far: how often another model repairs and spoils Inkling's SQL.
Headroom check: 349 of 1,217 queries are wrong. If Gemma repairs half of them, even a perfect choice between the two answers gives about 1,040 right. The rule needs 30 more right answers than the strongest rival. The simulation expects 8.

# Another model answers too

**Fixed on 2026-12-24, before any answer of Gemma's existed. We expect that the way does not open.** The run costs about an hour on Orin and no fresh question. It is worth that for the measurement.

**Scope:** one helper that answers at once, on Spider SQL. It says nothing about a helper that thinks first, or about other tasks.

## The run
Gemma 4 26B answers G1's 1,217 development questions once, without a thought, with G1's own prompt. Greedy, fixed seed, one at a time, at most 200 tokens.

**Measured, deciding nothing:** Gemma's right answers; repaired and spoiled, on all requests and on the quarter that `words` doubts most; both right; both wrong with the same or other rows; the lead in finding Inkling's wrong queries.

## The rule, fixed now
**New side:** two fits say how likely each answer is wrong, from `words`, agreement and Gemma's scores. The likelier answer stands. The 304 most doubtful requests go to a dearer model, the decider: Qwen3.8 27B after a thought.

**The way opens if this side expects at least 30 more right answers of 1,217 than every rival.** Both models' answers are measured. The decider is assumed, as before: it mends 60% and spoils 10%.

**Rivals** may spend what Gemma's calls really cost, by the run's receipt. Each rival's list stops where it does best, so a dearer Gemma can't weaken a rival:
- Gemma alone. Gemma wherever the two differ. Gemma where Inkling's query fails. The likelier of the two, and nobody else.
- `words` asks the decider as often, or more often (at most 563 requests at the planned price), or as often and then Inkling thinks. Inkling thinks and nobody is asked.
- Gemma asks the decider by its own doubts, **without Inkling**. If this one wins, Inkling isn't needed.

**Why not the lead in finding wrong queries?** It grows as Gemma gets better, from 24 to 74 in one list of 304. But then Gemma alone does the job, and the later test fails. In the wide range no such lead passes more than 16% of the time.

**Why 30?** From there on a later test of 20 hours passes more often than not. The number was fixed before any answer. In 10 hours no lead gives an even bet.

| Expected lead | Passes in 10 hours | In 20 hours |
| ---: | ---: | ---: |
| 10 to 20 | 8 to 15% | 25 to 36% |
| 25 to 30 | 16 to 19% | 43 to 49% |
| **30 or more** | **26%** | **57%** |

The ranges join a wide range of helpers and helpers with little overlap. A lead of 30 came up in 6 of 3,000 wide settings and 87 of 1,500 with little overlap. The last row is from those 87.

## Forecast

| Gemma right | Overlap | Repairs | Spoils | Expected lead | Opens |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 65% | .60 | 36% | 23% | −4 | 0% |
| **75%** | **.60** | **48%** | **14%** | **8** | **0%** |
| 85% | .60 | 65% | 7% | −6 | 0% |
| 75% | .45 | 56% | 17% | 20 | 1% |

We found no published Spider number for this model, so 75% is a guess. Overlap .60 means that right and wrong correlate by about .4 between the two. Published: [.42 on average between judges](https://arxiv.org/pdf/2609.22512) and [.43 between two judges of SQL](https://arxiv.org/abs/2607.06799). On Spider, one answer of a second strong model [differed on about 72% of the wrong and 24% of the right answers](https://arxiv.org/abs/2610.17256).

**The strongest objection:** a helper good enough to point at Inkling's mistakes is good enough to replace Inkling. And the pass hangs on a decider that nobody has measured on these questions.

## What follows
- **If it opens:** a pilot of the decider first, then 832 fresh questions, about 20 hours on Jupiter. The answer stands or a dearer model decides. **That is a rule of ours, not "Inkling chooses when to consult":** Gemma is asked every time. Inkling adds only its own doubt.
- **If Gemma alone gets about 990 right (81%),** it equals Inkling with the decider's help on 304 requests, as simulated. Then little is left of G2 on this task: use Gemma. **That holds only where a local model may see everything.** A claim would need a helper that costs far more than Gemma.
- **If neither:** the measured rates replace 60% and 10% for a helper of this price. No other prompt, list or second try with Gemma.

## Cost and care
About **0.5 to 1.1 hours** for 1,217, from [published speeds on this board](https://www.jetson-ai-lab.com/models/gemma4-26b-a4b) with another runner. The practice run measures it. The worker stops below 10 GB, if the service beside it restarts, if Ollama serves somebody else (as far as that shows), or if a thought appears. Then it unloads the model, unless somebody else uses it.

**Files:** the code comes with the result. [CODE.sha256](CODE.sha256) and [PINS.sha256](PINS.sha256) hold its hashes, and those of the requests, from before the run. `sides.py` is the rule. An independent reviewer read the plan and the code and found two blockers in the worker, which are fixed.
