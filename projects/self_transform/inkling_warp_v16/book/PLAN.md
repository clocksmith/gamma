North-star link: Can a local user correct 20 jobs while using them, undo one mistaken correction and recover exactly what the previous lesson would have said without disturbing the other job in a paired request?
Headroom check: The earlier direct worker took 19.36 seconds to rebuild one deleted job from its file. Retaining the previous revision could avoid processing up to 15 examples and their labels. Require the exact 480 original decisions, including mistakes. No accuracy increase is claimed.

# Undo the teaching, keep the conversation

**Changing a lesson should be reversible even after that lesson has answered a question.** This is an application boundary of the [resident model](../resident/RESULT.md). It reuses the ordinary example histories and the original two optional private readers. It makes no new claim about their accuracy. This is a controlled physical development check on one owner's synthetic jobs.

The [library](book.mjs) accepts runtime requests. It knows neither the workload nor the answer key. A trusted caller authorizes each job before use and submits one or two short items. The caller can take advice without changing the lesson, decline an open recommendation or explicitly confirm the two desired decisions. A confirmation may be an override. Predicted labels never become training examples automatically. A caller cannot start a second interaction while the first awaits feedback.

## What can be undone

Keep the previous and current revision of each job. Share unchanged history slices across revisions and jobs. Every revision owns a complete portable teaching file, two reader files and an active snapshot. One undo restores the previous revision, including the empty state. Redo restores the newer revision. New feedback after undo discards that redo branch. One level per job bounds memory. Measure retained versions as well as current files. Reporting only the active lesson understates memory.

Stage changes to both jobs before publishing either. On abort, failed validation or failed device check, discard provisional state and keep all earlier approvals. Removing a job revokes it and both warm revisions. A fresh grant plus owner-held approval allows cold reinstallation from the portable files. A file cannot grant itself permission. The 16-example capacity and two binary questions match the [reader format](../memory.mjs), not a product requirement.

The application serves advisory branches. It restores the conversation at checkpoints and on release. A revision change itself selects which history the next request will load. It does not immediately rewrite GPU state or delete previously visible words. Count request restoration and verification separately from the cost of selecting the revision. [Accepted chat turns](../chat/PLAN.md) have a different test.

## Physical trial

Keep the exact original prompts, answer order, hardware guards, full 48 visits, model identity and expert placement. The physical reference includes captured activation, logit and routing hashes. The final key is absent. Submission flows through the pinned private Reploid scheduler. No service changes, external tools, publishing or deployment.

1. Test malformed files, mixed owner access, stale responses, a failed second write, cancellation, alternate feedback after undo, the feedback cap and complete release on the host. Exercise the scheduler on both input sizes with synthetic tensors.
2. On physical WebGPU start with the two-job practice. Cancel an attempt at the third decision of a pair. In practice also teach both jobs together, undo each first confirmation, redo it and remove both grants. Require an exact return to empty state. Run the complete 20-job stream only after the trial passes.
3. Start the scored comparison clean. Abort a new two-job request. Use the exact original 320 requests, in order, submitting actual owner feedback only after each answer. Require equality to every original history, lesson, reader, input observation, raw logit hash, expert order and both recommendations. Save and recheck every portable file. Take the same 160 subsequent requests without training. No second selection or tuning.
4. Pair jobs in sorted order. For each of ten pairs check the first later request of each job against its individual result. Undo the first job's latest teaching and require it to reproduce its last teaching answer from before learning it. The second job must still reproduce its own later response exactly. Redo. Repeat in the opposite direction. Require the complete pair and all revision identities back. Each pair works on two different user items.
5. Revoke the first job. Reject a request before touching the model. Reinstall from its approved files. Recheck its state and later answer exactly. Check the conversation and both fact probes after teaching and at final restoration. Require the unchanged expert digest and no live history buffers after closure.

Any discrepancy stops the build. Count elapsed and component timings, cancellations, feedback, verification, all revision storage, actual requests and worker recovery. A pointer swap is not a generation timing. Ordinary persistent histories can also support undo. Passing this test alone cannot earn Rung 3.

## Reproduction

From the parent directory use the [direct worker source](../resident/BUILD.md) before installation as `$DIRECT`. Use fresh output names.

```sh
shasum -a 256 -c -s book/FREEZE.sha256
node book/test-book.mjs
python3 -B book/build.py "$DIRECT" trial smoke
python3 -B book/build.py "$DIRECT" full cache
cmp trial/transfer.sha256 book/smoke.sha256
cmp full/transfer.sha256 book/cache.sha256
node book/test-worker.mjs trial full
```

Use `python3 -B book/audit.py RUN report.json` on a captured output. Add `--small` for practice and `--private` to compare every exported file locally in addition to its recorded digest.
