# Verify a private review with a single resident model

[All 64 drafts matched](RESULT.doc.jsonl). Verifying guesses while reading saved 2.72% over the faster rival.

The original trial stopped on a numerical mismatch. See the [precision test and recount correction](PRECISION.doc.jsonl) before using this initial build. Use role_count.py for scoring.

[Decision rule](PLAN.doc.jsonl) · [Program file](receipts/task/review.json) · [Frozen development inputs](FREEZE.sha256)

The worker runs the same eight-example prompt and four restricted choices under three schedules. It uses the Reploid scheduler on a single private session. It has no external tool privileges. Do not install the worker in a live service.

## Rebuild

Start with the [branches worker](../branches/README.md) and apply its [width repair](../branches/WIDTH.doc.jsonl). Set FIX to that study directory. Use a new absolute path for TRIAL. Use Python 3.11 or later, Node 22 and the original Doppler dependencies and model assets. No second copy of the checkpoint is required.

~~~sh
shasum -a 256 -c -s FREEZE.sha256
python3 -B artifact.py "$TRIAL"
cmp receipts/task/review.json "$TRIAL/review.json"
cmp receipts/task/inputs.json "$TRIAL/inputs.json"
python3 -B build.py "$FIX/worker/doppler" "$TRIAL/worker/doppler"
cp ../step1/guard.mjs "$TRIAL/"
shasum -a 256 "$TRIAL/worker/doppler/closure.sha256"
~~~

Stage the resulting worker directory, guard and inputs.json separately from the labels. Use the same [provider and GPU checks](../step1/README.md) as Step 1. The worker invokes the local checker through a fixed Python command and passes each draft on stdin. It never evaluates user text as a command. The public cases are fictional.

## Check and reproduce

Start with the technical sequence. Preserve health, events.jsonl, monitor.jsonl and the numeric exit status in a file named status. In the study directory on the peer, run the first line below. From this source directory use the second line on the returned files with the pinned manifest hash in PLAN.md. Only after this check succeeds may sequence 0 run on the full panel in a fresh directory.

~~~sh
flock -n .device node guard.mjs desk01 1 "$PROVIDER_PID"
python3 -B recount.py "$RETURNED_RUN" "$MANIFEST_SHA"
~~~

Failure to reproduce any accepted logit vector or the original conversation blocks the comparison. When successful, the optimization changes time spent getting the same answers, including the same mistakes. No messages are published.
