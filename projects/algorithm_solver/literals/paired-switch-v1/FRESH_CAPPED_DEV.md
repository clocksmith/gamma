# Fresh capped helper-row development test

## Question

After the solver has called a newly exposed helper, does a size-limited change to the helper token's input embedding let it finish a program that cheaper alternatives miss? This is one development test on three new helper families with three problems each. The eighteen helper-dependent cases from the previous calibration and validation runs are spent. No sealed catalogue is used.

## Methods fixed before inference

Use the same offline Qwen3-4B-Instruct-2507 checkpoint, reserved token ID 151670, bf16, greedy continuation and context-distillation recipe as the [previous run](runs/CONTEXT_SCARCE_RUNG2_RECEIPT_20261128.md). The freeze pins the exact model files, source, families and runner settings. Freeze once, run once, retain every attempt. A failure of the apparatus is recorded separately from a failure to solve.

| Arm | Information and model change | Setup charge |
| --- | --- | --- |
| Ordinary helper | Named function with a short summary produced from its specification at the switch | Construct and tokenize the summary, including the longer context |
| Score only | Reserved alias with compact signature and independently fitted output row | Full teacher and output-only fit |
| Score and input | Same alias and signature with learned output and norm-capped input update | Full teacher and joint fit |
| Copied output only | Exact output row from the joint fit, with the input update disabled | Full measured cost of that joint fit charged again to this arm |

Each optimizer step projects the input update onto an L2 ball. Its radius is the median original input-embedding norm of the distinct nonspecial token IDs spelling the helper signature, before adaptation. This gives each helper a scale fixed by the checkpoint and its declaration. No validation result enters the cap. Record the radius and realized update norm. The two arms sharing the joint output must agree exactly before the forced alias enters the model. The independently fitted score-only arm is the practical competitor.

Every arm starts with the same problem history and is forced to use the same helper implementation, operands and assignment. Generation resumes immediately after the call. Score a solve only for an on-time continuation that passes every public and hidden development case and executes the helper. The offline checker can replay an accepted continuation. It cannot award credit for an on-time failure.

Each arm gets **240 synchronized wall-clock seconds per family** to prepare the helper and complete all three continuations. Preparation includes the actual teacher work, adaptation or summary creation. Charge prefix processing, generation and verification, including failed work. Reused work is charged in full to each arm that needs it. Each arm pays the same measured cold model and adapter setup per family. Verify the frozen files before starting the clock. The summary is constructed deterministically from the helper contract that all arms share. No arm is charged for authoring that shared fixture. Stop before launching a verifier without room for its full timeout. Incomplete tasks stay in the denominator. Reserve the physical GPU for the whole comparison.

## Decisions

1. With valid measurements, zero joint-only verified solves versus the copied-output arm parks this recipe. Publish the per-case wins and regressions against the independent score-only and summary controls as well. An observed effect attributable to the input row that a cheaper control also obtains is reported separately.
2. A solve acquired through the input row that both cheaper controls miss warrants a **development predictor test**. Fit a switch rule using only information available before installation. Freeze it and score it on separate families, including cases where installation is wasteful. Compare its total utility to always using the summary, the independent score-only arm and unconditional installation. This forced-call result alone cannot earn Rung 2.
3. A successful independent prediction gate permits a free-search development test. Rung 3 requires at least **five percentage points** more verified solves than each strong control at equal total time, with a positive lower endpoint for each paired, family-clustered confidence interval. Publish the interval method and sample design before that run. The sealed holdout stays closed until development passes. Rung 4 stays locked pending a Rung 3 win.
