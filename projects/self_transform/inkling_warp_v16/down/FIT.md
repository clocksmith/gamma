# Fit and replay the expert-projection controls

**The scorer must follow a learner's own two choices.** On the last 160 items the teacher's first value is unavailable. The two possible continuations are measured before the [trained replay](PLAN.md) uses either of them. Do not train on either continuation from the 160.

## Checks required before fitting

Use the same pre-existing [source and two tiny local input files](BUILD.md). Use an isolated process with single-threaded math and the original guarded measurement. The [observation checker](check.py) verifies the scheduler events, job activation, all ordered route captures by hash, repeated states, expert bank, both exact probes, and correspondence to the original unadapted scores. For each binary branch, recover the unmodified output from the recorded states on the host before computing an adapter change.

```sh
node down/test-state.mjs
node down/test-forks.mjs "$PRACTICE_WORKER"
python3 -B down/test-model.py "$MIXER" "$HEAD"
python3 -B down/test-flow.py "$MIXER" "$HEAD" receipts/queues/plain.json
python3 -B down/check.py "$RUN" "$PACKET" receipts/queues "$RUN/audit.json" --raw "$MIXER" "$HEAD"
```

The model unit test compares against a separately materialized 2,304 by 1,152 dense change at every expert before reduction. It verifies the mixer, convolution and signed two-byte reload. It rejects stale identities, edits to the payload and edits to the footer. The flow test uses deliberately synthetic activations to exercise 120 fits without affecting hardware results. Never use the synthetic run as evidence of adaptation.

## Training isolation

```sh
python3 -B down/prepare.py "$RUN" "$PACKET" fresh-feedback
python3 -B down/train.py fresh-feedback "$MIXER" "$HEAD" fresh-adapters
```

The fitter needs only the two original local coefficient files, the isolated feedback folder and its Python sources. Stage only the first 320 rows and the 640 appropriate captures. No text, identifiers, observations or subsequent labels from the last 160 enter those files. Reject a mutated header, role or digest. Separate training and test programs prevent an accidental read across the boundary. This is open development in a shared workspace, with no adversarial sandbox claim. Use independent processes and require identical approved files, including their footers. Pin the SHA-256 of the approval list before disclosing any outcome. Keep this approval outside files supplied by the user.

* One shared adapter of rank 2, 8 or 32. The activated version uses two matrices of half the rank for each question. One rank-2 adapter needs 13,824 coefficient bytes. The others need 55,296 and 221,184. A single header and footer add 144 bytes to each job. Charge the external allowlist, role definition, model and any retained examples separately. The file contains a model identity, role identity and task identity, with coefficients alone after the header. Grant no tool access to the file.
* For a job numbered j, rank r and zero-based factor set f, the CPU seed is 1,300,000 + 1,000j + 10r + f. Use PyTorch CPU with deterministic algorithms. The [model and optimizer](model.py) implement the frozen objective. Use the default AdamW moment coefficients and epsilon. Record fitting and reload times, CPU environment, initial and selected losses, and rounded votes.
* The traces include both branches. Raw observations are large. A 320-item fit with two observations per item reads 129,843,200 bytes. These traces are used to test a competitor and count toward the cost. They are unnecessary for reloading a trained file.

## Replay

```sh
python3 -B down/replay.py "$RUN" "$PACKET" fresh-adapters "$HEAD" "$MIXER" "$TRUTH" fresh-scores.json "$APPROVED_SHA"
```

The last command needs the public [reconstructed development key](../rebuild_open.py). The original scorer receives placeholder values only for its ungraded 320 keys. The measurements separate authorization, reconstruction, factor application, the alternate continuation, and detachment. Charge the physical capture and the host-side measurements separately. Check repeated answer values and raw byte identity after leaving the adapters. The only physical run in this comparison captures the original model. A successful replay would establish neither deployed adapter speed nor blinded confirmation.
