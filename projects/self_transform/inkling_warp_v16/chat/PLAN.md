North-star link: Can one local assistant use 20 jobs learned from 16 corrections each, combine two of them on a request and remove either job while keeping every accepted chat turn intact?
Headroom check: The previous [shared run](../branch/RESULT.md) verified history after 500 temporary requests and zero new committed turns. Here we can verify 30 new turns and 40 applications. Those 40 are a subset of the 160 development requests. Require zero differences from the same decisions in isolation. This is a state integrity test, with no proposed quality increase.

# Let the conversation advance

**An accepted answer must remain in the chat after the lesson that produced it goes away.** Cancellation must leave no new answer. Test those two promises on the actual private Reploid scheduler, one AMD WebGPU resident and the same local user. No tools, external actions, old holdouts or deployment. Give the application this ordinary design regardless of which method wins later.

## Product boundary

The owner explicitly selects one or two jobs and supplies a complete item for each. A lesson is the original data-only file of 16 demonstrations from the owner's feedback. Recreate the files from the public development stream. Require byte equality with the actual recorded files. A separate owner allowlist pins their hashes. No role file can authorize itself. Revoking a job removes the active history and denies subsequent requests. It does not erase the owner's stored data, the allowlist held by the test driver, or any visible text the owner already accepted.

Use a single model for the chat and all jobs. Keep each job's teaching examples separate from the ordinary conversation. Input to each selected job is its role, two questions, 16 examples and just the selected item. Combining two jobs means performing both independent reviews on two selected items in one turn. It does not show that two skills can jointly write a single passage, infer the right job, or resolve an unstated reference to earlier conversation. No learned output corrections or model parameter changes. Compare with the [ordinary isolated job](../notes/COMPARE.md) on the same selected items.

## State transitions

1. Load the original 3,000-token development conversation. Record its canonical state digest and both original factual probes. Keep an immutable starting snapshot and a separate current tip. The one active model lends its buffers to jobs in turn.
2. Run a two-job practice with four items taken from previously labeled teaching examples. The first item for each job must match its isolated practice behavior. Do not score practice. Stop on a state, service or parity failure. Run the 20-job test only upon success.
3. In the complete test take the first two later rounds in their frozen order. The first 20 requests activate the jobs one at a time. The second 20 items form 10 consecutive pairs. Commit the user's request and the exact assembled answers after scheduler success, replaying only this visible turn on the ordinary chat. Preserve the normal base state before every completion. The first and last user messages also state preferences for later recall. The grammar precomputes all possible renderings of decisions without the answer key.
4. On the first and last pairs, cancel after the first choice of the second job. Require identical beginning and ending state and all four probe score hashes. Then preview both, remove the first job on the first pair or the second job on the last, require a rejected combined request and run the survivor. Reload the removed job from its file. Require bit-identical component results. Commit only the final accepted pair. Practice has one such pair.
5. Remove all active jobs. Require an unchanged current state and four identical post-conversation probe results. On the same checkpoint reset to zero and replay the original chat and accepted text from scratch, without any jobs. Require the same state digest at the beginning, at every turn and at the end, and the same final probe choices, scores and logit hashes. Separately restore the original pre-session root and verify its probes exactly. Test replay has the same token boundaries as the live commits. It cannot prove equivalence to arbitrary batching.
6. Require bit-for-bit agreement with the [ordinary reference](../notes/COMPARE.md) on all 40 applications, from the verified job prefix through both decisions, logits and routes. Report any fact the model forgets, even if clean replay also forgets it. A perfect replay and a wrong answer can coexist. Keep a failed run, report it and resolve the cause before considering any new test.

## Account for what is used

Charge the original feedback collection, retained lesson files, identity and approval data, activation including verification, all role buffers, chat snapshots, repeat checks, probes, cancellation, revocation, restoration, fresh replay and time to commit each visible reply. Separate first-use single jobs and already active pairs. Do not compare those two different requests as speed rivals. Include peak tracked allocations, sampled process memory and provider activity. The history buffers and the separately allocated copy used to check the final reply must be visible. Preserve the [resident worker](../resident/PLAN.md) limits and the live provider. No conclusion about Rung 3 follows from reproducing an ordinary decision.

## Reproduce

From the parent directory use the [original tokenizer](../inputs.py) and the [direct expert worker](../resident/BUILD.md) as `$DIRECT`. Rebuilding does not require any unseen data. The scheduler tests use actual files and simulated model states. The physical check needs the original model.

```sh
python3 -B chat/build.py "$DIRECT" "$TOKENIZER" new-trial new-session
cmp new-trial/transfer.sha256 chat/smoke.sha256
cmp new-session/transfer.sha256 chat/plain.sha256
node chat/test.mjs new-trial new-session
```

The [checker](grade.py) takes the captured run directory, its input JSON, the verified isolated reference archive and a fresh output file. It reconstructs the entire committed conversation and checks the scheduler and device receipts without reading the current task's answer key.
