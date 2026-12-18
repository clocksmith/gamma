# Verifying a paired session

From this directory the public checks require Python 3.11 or later and shasum. They do not start a model.

```sh
shasum -a 256 -c -s FREEZE.sha256
shasum -a 256 -c -s RESULT.sha256
python3 -B -m unittest discover -v
python3 -B audit.py
```

The [main check](audit.py) verifies the input partition, recomputes every prompt from the original public text and the committed visible answers, checks the order of activity and the 20 sets of changed and untouched file digests, and compares the recorded states across two processes. The [second grader](independent.py) reconstructs which lesson was removed, compares repeated calls and recounts correct answers. The two processes must also match on their complete parameter digests. A digest comparison checks a recorded claim. Independent physical reproduction requires a fresh model run.

## Physical reproduction

Use the [CPU environment](../readouts/REPLAY.md#rebuilding-private-model-observations) with `MODEL` and `BLAKE` set. Both processes verify all 282 shards. The staged reader differs from the archived worker only in its prompt bound. It uses a maximum of 1,024 tokens for the growing history and rejects overflow.

Use [stage.sh](stage.sh) to copy the source and inputs for just one process into a **new** private directory. Run the CPU worker from there. A literal replay of the two published input sets, with no newly derived data, uses the following commands.

```sh
work=$(mktemp -d)
bash stage.sh "$work/first" live
(cd "$work/first" && bash worker.sh live)
bash stage.sh "$work/second" cold
(cd "$work/second" && bash worker.sh cold)
```

The first directory contains only the six-example inputs and the job requests at startup. The second directory starts with five examples per job, the requests and the ten pairs of visible responses. To derive the second input set from a new first run use `python3 -B prepare.py ROOT cold` in a new record directory with the first process's `live/out/visible.json` in place. Stage that set instead of copying the published one. Both runs write a ledger, receipt, event log and visible response file in their respective `out/` directories. Keep new measurements separate from the original receipts.

The file operations run in a private working directory. A successful removal in this study removes the entry from active service. It does not erase archived inputs, prior copies or an answer already shown. The worker keeps the previous revision only during the reversible operation. It retains the visible conversation outside the active lesson files. No state from the first process's tensors is passed to the second.
