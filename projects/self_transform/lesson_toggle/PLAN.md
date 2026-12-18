North-star link: Can one resident Inkling reverse a lesson that actually changed its answer, without changing the paired job, the conversation or any other stored example?
Headroom check: The [one-lesson study](../lesson_choice/RESULT.md) recorded 36 changes on 120 later decisions in 17 of 20 jobs. Demand exact reversal of all 17 sampled changes, no flip on the other three jobs and no failure on any state check. This is a selected stress test with no accuracy target, GPU or promotion.

# Undo where the answer changes

Deleting an interior example in the [six-example session](../lesson_rewind/PLAN.md) moved all 20 score gaps, yet never changed the binary decision. That test covers removing an interior example. This supplement removes a job's **only** demonstration while retaining the ability to answer that job with its plain prompt. The two populations and operations differ. Keep all results separate.

## Select without reference labels

Use only the public 20 transfer jobs, their [frozen AB choice](../lesson_choice/evidence/evaluation/policy.json), and [original request order](../lesson_choice/evidence/evaluation/requests.json). For each job take the first later request on which that one lesson changed the model's Yes or No relative to its [plain vote](../readouts/evidence/test/local/local.jsonl). With no change, take its first later request. Job order is first appearance in the request file. The selector may compare the signs of the recorded score gaps. No outcome label chooses a request. Score changes in both directions afterward. Preselection rules out estimating the frequency or typical benefit of these changes on new work.

## Fixed comparison

Use the [two-process protocol](../lesson_rewind/PLAN.md) with one or zero demonstrations. Preserve the rule text and question. File removal here means replacing that job's one-element list with an empty list, then restoring the one-element revision. Remove every job at the end. A missing job must be refused. Verify all other files before, during and after each trial, and exactly match the original one-lesson and plain score gaps. No tuning or new consultation. Stop on any discrepancy.

Use the full original job answers for each two-job visible reply. Give a fresh process only the selected unlabelled requests, ten visible pairs of responses and empty demonstration files. It must reproduce the same state at all 11 chat boundaries, all 20 empty prompts and all eight fixed probes. Require exact prompt, token, normalized hidden state, final vocabulary logits and answer gap comparisons. Evaluate each probe against its fixed target too. Require parameter equality across both processes. Use a separate implementation to reconstruct the sample, check predictions and count effects. Preserve physical time, peak memory, file, deletion, recovery and earlier learning costs.

This checks a known reversible effect in a scripted conversation with explicit job selection. It does not require new model learning, access to any reserve, restoration of a KV cache, combining two rule sets inside one decision or authorization to erase history.
