# What would move Self-Transform past Rung 2?

**Rung 2.** The [two-skill trial](switch/RESULT.md) passed removal and recovery. Activating both skills cost a correct search and a correct function and gained two different successes. Their 2/8 pairs fall below 7/8 for cached examples. A replay with the application taking the search role gives 8/8.

On [conversational CI requests](language/RESULT.md) ordinary code solved 113 of 128, ahead of the full policy prompt at 106 and retrieval at 91. We repaired the code on those requests and skipped fitting an edit. The repair then missed [seven of 32 fresh requests](language/followup/RESULT.md), including a run recommendation for the wrong ticket. No CI action was taken.

[Four private checks](preview/RESULT.md) gave 45/64 exact drafts. Eight cached examples gave 52. The files took the lead on nine drafts and lost it on sixteen. Every surviving score was stable over 1,024 changes of active checks. Correctness and total cost still govern the decision.

[Four short question files](branches/RESULT.md) reproduced 337 full outputs from separate questions while saving 18.59% in the within-run comparison. Both versions judged only 17/64 drafts correctly. This passes the numerical and speed checks alone.

[Overlapping verification and reading](verified/RESULT.md) reproduced all four model scores on all 64 drafts. It saved 2.72% against verification after reading, below the 5% rule for this experiment.

[Choosing a correction for each check](signals/RESULT.md) reached 57/64, one ahead of a simpler selector. The [twenty-job study](../../inkling_warp_v16/TASK.md) asks what happens when a user gives corrections between jobs.

## Assistant calls

On a separate set of 128 open requests, choosing examples or an edit by domain got **76** on replay. The best fixed prompt policy, retrieval with phrase check, got **74**. The best edit before application checks got **65** with all 15 original facts preserved. The 90% target requires **116**.

Against the fixed ordinary controls, a ten-point lead needs **87** at matched cost. An ordinary external adapter can run the same domain rule. Against that expanded set of controls the comparison needs at least **89**. These counts do not replace the [original screens](ROADMAP.md).

The [domain rule](BY-DOMAIN-RESULT.md) used the edit only for inbox and travel. An unedited combination chosen with the answers visible also got 76. Estimated CPU time at that score fell 4.23%, short of 5% even before charging for setup and switching. The comparison with the cheapest way of getting 74 was 20.67% slower. Neither estimate is a live timing result.

Even a chooser given the answers in advance could get only **87/128** by selecting one intact response from the [query and output edit](STAGES-DELTA.md) or the domain policy for each request. This does not limit corrections within a call.

## Identical requests and exact calls

Each call needs the operation, every field name and its exact value in order. The grader supplies the broad domain to every method. Gains and losses compare each row with the best listed ordinary policy. Facts count the worst active setting out of 15.

| Method | Exact /128 | Gained | Lost | Facts |
|---|---:|---:|---:|---:|
| [Examples or edit by domain](BY-DOMAIN-RESULT.md) | 76 | 6 | 4 | 15 |
| [Retrieval with phrase check](LOOKUP-RESULT.md) | 74 | 0 | 0 | 15 |
| [Edit with phrase check](LOOKUP-RESULT.md) | 70 | 11 | 15 | 15 |
| [Four retrieved examples](USUAL-RESULT.md) | 68 | 0 | 6 | 15 |
| [At invocation, stages](STAGES-RESULT.md) | 65 | 10 | 19 | 15 |
| [Edit with grammar](USUAL-RESULT.md) | 63 | 10 | 21 | 15 |
| [Original edit](CALLS-RESULT.md) | 61 | 10 | 23 | 15 |
| [One example per action](USUAL-RESULT.md) | 60 | 6 | 20 | 15 |
| [Fixed output edit](TERMINAL-RESULT.md) | 43 | 6 | 37 | 15 |
| [Fixed, extra copy weight](TERMINAL-RESULT.md) | 37 | 6 | 43 | 15 |
| [Catalog](USUAL-RESULT.md) | 36 | 6 | 44 | 15 |
| [Stage-specific output edit](TERMINAL-RESULT.md) | 33 | 4 | 45 | 15 |
| [Stage-specific, extra copy weight](TERMINAL-RESULT.md) | 33 | 5 | 46 | 14 |

The strongest fixed combination of an action source and a field source among 85 separate predictors got 68. It uses near for the operation and grammar-near for the fields. This search includes programs with edits and uses known outcomes. Counts in this recombination exclude the separate checks applied after generation. The phrase checks and domain choices are application rules. Their fact counts come from the underlying generation. [One 15,967-byte file](BOOK-RESULT.md) reconstructs the attention edit and its phrase checks. No edit here gets credit for physical weight mutation.

## Is there a choice for a compiler to learn?

This [eligibility check](ELIGIBILITY.md) covers the completed programs shown here. It gives a chooser the answers in advance. It picks one whole program per domain. The [terminal repeat](REPEAT-RESULT.md) already lost a required fact, ruling out a controller here. This additional count asks whether a hypothetical repair to stability would leave enough tasks. The terminal family acts after the final cache write. The attention family includes the original and grammar-constrained edits. The two families exclude application rules, external combinations and programs that lose a known fact.

| Domain | Needed | Attention | Terminal | Best ordinary listed |
|---|---:|---:|---:|---:|
| agenda | 20/24 | 10 | 7 | 12 |
| inbox | 16/20 | 12 | 9 | 14 |
| media | 16/20 | 8 | 8 | 9 |
| travel | 16/20 | 11 | 4 | 9 |
| local | 16/20 | 10 | 4 | 13 |
| general | 20/24 | 18 | 14 | 17 |

Choosing the better program separately for each domain with all answers visible reaches 69/128. Ignoring factual losses would give 69. Permitting a different choice for every request gives 75. Neither is a runnable policy.

The two families can reach 80% on 0 of six domains between them. Five are required. The success counts for the individual families are 0 and 0. A selector also needs different winners, a gain at matched cost and new tasks. No selector has qualified.

## Independent requirements

* **Quality.** A development lead would only justify designing a fresh paired trial. The [research standard](../inkling_warp_v14/DECISION.md) also requires matched resources, all eligible controls, independent new cases, confidence bounds, broader retention, exact recovery and a separate replay. All existing reserves stay closed.
* **Serving cost.** On [physical Doppler](PARTITION-RESULT.md) the scheduled edit saved 1.50% against examples on a known coding task. The target is 5% over the strongest alternative at matched quality. In a [long Reploid chat](CHAT-RESULT.md), later activation cut setup from 112.64 to 7.32 seconds. It solved 26/36 versus 35 with 18 examples. [Checking required inputs and converting versions](LITERAL-RESULT.md) let four examples solve 36/36 on replay.
* **Autonomy.** The [roadmap](ROADMAP.md) requires a program that learns to choose and reuse circuits on new tasks and beats both a matched outside search and its own frozen strategy.
