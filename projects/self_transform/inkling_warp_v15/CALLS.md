# One compact program across six assistant domains

**Can the shared attention correction that worked for coding learn the common operation of filling a typed call?** Use one checkpoint, one 12,360-byte program and all 32 actions. The domain and the ordinary catalog are explicit, so failure to recall an unlisted operation need not dominate. Giving the same program to every domain removes the cost and ambiguity of choosing a different one per request. This is a strong additive control and a test of transfer of a fitting recipe.

## Freeze before fitting

Use the same six [open domains](DESKS.md), prompts and scoring as [the ordinary controls](CATALOG.md). The development inputs are known. No reserve access, real tool invocation or new prompt revision. Fit the shared Q, K and V family from [the disjoint study](SMALLFIT.md) to the 192 fitting calls once. Use the same initialization rule with seed 151935, byte rounding, Adam, gradient clipping and full capped token likelihood. Keep all 48 visits. Each half of training sees three different examples for each operation. Shuffle within domains and shuffle the 32 same-domain batches of three per half as specified in calls.py. The two halves have 1,402 and 1,315 target tokens.

At updates 32 and 64 score all 894 answer tokens of the 64 validation prompts with the same catalog. Choose minimum token-weighted loss with earlier ties. Do not select by development or factual answers. Check neutral logits before training, the derivative against autograd on the first step, all source sites at every batch, then probe and checkpoint hashes after fitting. Reload the selected program from disk for each domain, generate greedily with the existing 48-token cap, check facts under the edit and verify the whole model and probed logits after every removal. Discard request history. Use only the CPU worker.

## Decision and rivals

A success needs **80 of 128** complete ordered calls and all 15 original factual answers while active. That is ten points above [67 from retrieved actions and early fields](CONTROLS-RESULT.md). Also show the same catalog without edits and the full retrieved answer. Per-domain tuning would need stronger domain-specific comparisons. A miss closes this fixed training and deployment choice as a direct quality contender. Distinguish imperfect action selection from wrong field names, values and ordering. Do not deploy, select a compiler or infer a serving win. This external rank-one program is itself ordinary LoRA. No advantage from physical mutation can follow.

## Execution

Check CALLS.sha256 and dependencies on Mars. Verify the worker, programs, input and frozen CPU model on Jupiter. Source the usual CPU launcher. Run python3 -Bu calls.py desks.json NEW_FOLDER. Limit six threads, 105 minutes and 52 GiB peak RSS, at most four MiB of output. Use one model only. Grade twice on Mars with desk_grade.score and the six desk names in DESKS order followed by _shared. Only open fitting and validation examples have targets on the worker. Save the log, shared program and anonymized grade under the run name. Run python3 -B calls_report.py calls01. Hashes and order are fixed, with matched replay of the comparison via verify.sh. This rechecks receipts, not an independent execution of the model.
