# Inspecting the one-lesson study

Use the sibling [readout receipts](../readouts/TEACHING.md) and a checkout containing the study results. The following checks need NumPy, Python 3.11 or later, Bash and shasum. They run in this directory without models or a network.

```sh
python3 -B -m unittest discover
python3 -B verify.py
```

The [isolated grader](independent.py) uses only the Python standard library. It reads the locked lesson IDs, checks candidate membership, reconstructs the most recent and nearest choices, requires the complete panel of distinct demonstrations, and counts correct answers by job. The main verifier additionally refits the strategies and rebuilds every prompt, file and file deletion. The original plain votes and gaps are reused. New serving prompts use the original item text and verified support answers.

## Measurement

The first six requests per job supply feedback. The [partition](prepare.py) releases only their labels and original score gaps to the selection step. It writes an independent list of subsequent requests without labels. The [strategy](lessons.py) receives only the support file and the learned policy weights. It cannot read any future text or votes. Each round contains one later request per job. A [prompt](context.py) states the same rule once and prepends the verified items in chronological order. The [model worker](probe.py) runs a new full prefill for each distinct choice in each request. Single and full contexts share neither input computation nor persistent model state.

When two strategies select the same example on the same request, the physical experiment pays for that model input once. The per-strategy ledger charges its entire measured forward time to either strategy. [Storage checks](book.py) separately save, reload and verify each method's files. A single-lesson file contains just the original item, ID and verified answer. The feedback that led to the choice still cost six observations. File undo keeps a temporary copy while checking every unrelated file. The measured times describe ordinary buffered file operations. No durable storage, network, user or interactive chat latency is implied.

## Rebuilding model observations

Use the same provisioned CPU host and private environment described in the [readout instructions](../readouts/REPLAY.md#rebuilding-private-model-observations). This study requires only `MODEL` and `BLAKE`. The [reader builder](make_reader.py) checks the pinned source and makes a new private copy with a 512-token prompt bound. The original bound of 128 would exclude multi-example contexts. An exact reverse substitution must recover the archived source. All model operations, attention, parameters and output rows stay the same. The worker checks the first and last plain items twice. Offline replay compares them with the unmodified worker too.

Rebuild one phase at a time. Keep keys off the inference host and use a new directory for each run. On the scoring host, from this directory, initialize an empty `work` and set `phase=teaching`. Run the first command before creating the worker. For `evaluation` only, lock the policy using `select` **before** hashing the four input files. Run this phase only after the teaching rule clears it.

```sh
python3 -B timed.py "$work" "$phase" prepare
if [ "$phase" = evaluation ]; then
  python3 -B timed.py "$work" "$phase" select
fi
bash stage.sh "$new_worker"
mkdir "$new_worker/$phase"
cp "$work/$phase"/{support,requests}.json "$new_worker/$phase/"
if [ "$phase" = evaluation ]; then
  cp "$work/$phase"/{strategy,policy}.json "$new_worker/$phase/"
fi
(cd "$new_worker" && shasum -a 256 "$phase"/*.json > "$phase/INPUTS.sha256")
```

Run `bash worker.sh "$phase"` in the restricted copy on the CPU host. Transfer only the phase's input manifest and the `out/` directory back to the corresponding scoring directory. Then run the following commands in this directory.

```sh
if [ "$phase" = teaching ]; then
  python3 -B timed.py "$work" "$phase" select
fi
python3 -B timed.py "$work" "$phase" grade
python3 -B timed.py "$work" "$phase" files
```

A new physical run produces different timing records and dependent digests. Preserve the originals. The teaching report includes the headroom calculation and the decision on continuing.
