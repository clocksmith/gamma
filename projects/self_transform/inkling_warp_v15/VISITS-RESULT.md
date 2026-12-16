# Which uses of the edit matter?

**The existing attention program solved all 16 development functions and kept all 15 factual answers when applied on the first and third middle visits at √(3/2) strength.** Every layer outside the recurrent core kept its original correction. No weights were refitted. All three visits still ran.

[Protocol](VISITS.md) at eda316987b. [Independent scorecard](VISITS-TABLE.md) from [worker events](receipts/visits01.jsonl) and 15 Mars grades. The family forecast at [afd6a3bb01](RANK-TABLE.md) was published before grading. The 16 requests have been used repeatedly. This is one successful configuration among 14 distinct conditions, selected on development. It does not qualify as a general gain.

## Timing and strength interact

At the original strength, concentrating the intervention on the first, second or third recurrent visit produced 0, 4 and 10 correct functions respectively. Any pair produced 15, as did all three. Outer layers alone produced zero. Every one of those conditions retained all 15 factual answers.

The first visit is the clearest counterexample to choosing by solo performance. With only the second enabled, adding the first gained eleven correct functions and lost none. With only the third enabled it gained five and lost none. With both later visits it gained none. These are conditional effects on discrete correctness. They neither identify a unique causal pathway nor prove amplification in a continuous state.

Keeping total squared weight change across uses constant, the last visit alone recovered all 15 original functions but lost one fact. First plus second reached 16 with a factual loss. First plus third reached 16 without it. That treatment changed exactly **one** generated text from the reference. Factual answers stayed correct even though active logits changed.

## Two checks on what changed

* On **star**, the reference took the larger of the squared sum and nine. The task required the smaller. Reversing those branches raised the native grid score from 22 to 324 out of 324.
* On **cliff**, first plus third at ordinary strength fixed star but emitted a typed signature outside the target grammar. Increasing the two gains restored the native signature and all 324 evaluations. Equal task totals can hide different failures.

## Scope and reproduction

The best setting uses 108 Q/K/V corrections per forward instead of 144 and the same 48 block calls. The fixed 15,944-byte source packet needs a schedule choice in the executor. Running exactly this policy externally is an equivalent rival. Four prompt examples already solve 16/16. Timing advantages, uniqueness against retuning a single scalar, transfer and a third-pass skip are all unproven. A separate [shortened graph](SHORTCUT.md) tests actual removal.

The all-on output and factual logits matched the previous run exactly. The middle-only repeat matched both hashes. Every full checkpoint and original probe digest was restored. The six-thread loop took 2,341.20 seconds after loading. Each function was graded natively on 324 argument pairs with separate translation results. See `python3 -B arm_report.py` for per-case and paired accounting. No blind reserve was used.
