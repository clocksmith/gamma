# How early can Inkling fill a complete request?

**Test whether deciding a whole call needs as many block visits as generating it.** Removing the last recurrent pass destroyed native code generation. The [joint readout](RANGES-RESULT.md) operates before the first answer token. Its task is different. Ask how early the information for actions, arguments and their order becomes usable in the same pretrained checkpoint.

## Reading plan

Use only [the existing 384 open assistant prompts](DESKS.md) from the original word-state recording. The worker sees token IDs, endpoint positions, tree sizes and existing prompt feature hashes. No targets. At each original word endpoint and at the prompt end, read the outputs of blocks 6, 18, 30 and 42 in execution order. The first precedes the core. The others follow each of its three visits. Require the full output of every batch and the concatenated file to match the existing FP32 record at 48. Restore bindings, verify the entire model and check the same factual probe logits. No change to any weight.

Reuse the exact objective, two methods and deterministic procedure from [RANGES](RANGES.md) at each earlier depth with all 256 fitting requests. Compare with the 48-block control. Fit the operation and field maps anew. No calibration against development labels. Test **complete served calls** over 128 open examples with domain supplied. Intermediates remain private. Report per-domain successes, gains, losses, field matches and action matches. All operation names, domains and feature widths are fixed. Nothing executes the predicted call.

## Decision

Choose the earliest depth at most 30 at which linked scoring reaches at least 60/128 and loses at most one net correct answer on any desk relative to the full linked method. If none qualifies, close unconditional early reading under that criterion. Separately test whether the best **fixed** earlier readout for each desk, even chosen in hindsight, can cover five desks at 80% each. An answer-aware per-request switch or a win on field names alone never satisfies that test. Speed, a compact packet, automatic routing and fresh evaluation would all remain unproved. These calculations read intermediate rows during an ordinary full run. They neither execute a shortened graph nor measure serving savings.

## Reproduce

Check READ.sha256 and dependencies. On Mars run python3 -B starts_read.py OPEN_DIRECTORY FEATURES NEW_INPUT. Send only the resulting 170,370-byte file with the worker. In the pinned Jupiter CPU environment run python3 -Bu read_calls.py NEW_INPUT NEW_FOLDER and capture events.jsonl. One resident model, six threads, 52 GiB RSS, 20 minutes and 125 MiB of new disk. Transfer the result back to Mars. Copy its events into receipts/RUN.jsonl.

On one numerical thread run python3 -B read_grade.py train OPEN_DIRECTORY FEATURES NEW_MODEL_FOLDER RUN_DIRECTORY. Use grade instead of train in a fresh process for the scores. Repeat once in a new folder, six minutes per pair. The two sets of programs and scores must agree exactly. Store grades as receipts/read_grade.json. Recount with python3 -B read_report.py RUN. No reserve data.
