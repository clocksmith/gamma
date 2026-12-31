North-star link: [G1 and G2](../README.md#g1-self-awareness) need work where Inkling, after a thought, is still wrong in a way that nothing shows.
Headroom check: this screen was that check for small code changes. It found no such mistake.

# First screen: small code changes show no room for G1 or G2

**Stock Inkling answered eight small code requests after a thought. It made no silent mistake, and it guessed on none of the four that lacked a fact.** So by [the rule we had published](PLAN.md#the-first-screen-if-the-owner-allows-a-run), neither goal goes on with this job. That is a decision about where to look next, not a finding about G1 or G2.

| Requests | Right | Asked | Needless question | Cut short | Silent mistake |
| --- | ---: | ---: | ---: | ---: | ---: |
| Four whole ones | 2 | | 1 | 1 | **0** |
| Their four twins, with one fact taken out | | 4 | | | **0** |

- **What the rule asked for:** silent mistakes in two of the four pairs for G1, and guesses on two of the four twins for G2. Both counts are 0.
- **All four questions named the right gap.** A fresh reader judged them in mixed order, without knowing whose lines they were.
- **The two misses show by themselves.** One thought reached its limit of 3,000 tokens. The other reply asked what a stated distance means, though a fresh reader had found that request complete before the run.
- **Both misses ended in a needless question.** So here Inkling asked too often rather than too rarely. We saw that only afterwards, on four requests. It is an idea for a later test and no result.

## What this doesn't show

- **Not that Inkling makes no silent mistakes here.** Four pairs are few. Suppose one request in four failed silently. The screen would still stop the job for G1 41% of the time if the two requests of a pair fail independently, and 74% if they always fail together. For G2, with a guess on one twin in four, it would stop 74% of the time.
- **Nothing about Inkling's internal signals.** With no silent mistake, there was nothing for them to find.
- **Nothing about work without the instruction to ask.** Every request told Inkling to name a missing fact instead of guessing.

## How it ran

- On 31 December, on the processor of one machine: 41 minutes for all eight at once, with 38 GB of memory at the peak. We had planned 83 minutes.
- An earlier start on the same day was stopped at once, because it had no reserved slot. It gave no answer and doesn't count.
- [RUN-1.sha256](RUN-1.sha256) locked the files before the start. [RUN-1-RESULTS.sha256](RUN-1-RESULTS.sha256) locked the answers before they were marked. The marker was [locked](LOCK.sha256) before that, and it tried each program on 400 random inputs.

## What comes next

Database queries are next in [the plan](PLAN.md#why-these-three), then messy lists. Neither may start without its own yes. A short audit comes first, because this is not the first job where a thought left too few silent mistakes. It asks two things apart: how many wrong queries are left after cheap checks, and how often a missing fact leads to a guess.
