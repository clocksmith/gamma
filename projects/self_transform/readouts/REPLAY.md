# Replaying the intervention experiment

The validation path is offline. It needs Python 3.11 or later, NumPy, Bash, shasum and Node 22. It neither launches a model nor contacts another host. Run in this directory from a checkout of the result revision. At the earlier fit checkpoint use only `python3 -B verify.py teach`.

```sh
python3 -B -m unittest discover
(cd live && python3 -B -m unittest discover)
python3 -B verify.py
```

The [verifier](verify.py) checks the frozen source, data, intermediate decisions and results. It recreates the case partition, reruns the original fits and compares every vote and ledger with the receipts. The two staged workers share no reference answers. The [independent scorer](independent.py) reselects each list and verifies the full primary outcome table. [Node reconstruction](crosscheck.mjs) uses an independent calculation of prompt hashes, coefficient fits, ranking and adoption. It solves augmented least squares by QR decomposition. Differences of at most one part in a billion at unit scale are allowed for its numerical comparisons. The vote and selection comparisons are exact.

The original Python replay checks even serialized floating point values, so it can flag a different math library. The two independent checks can run separately without NumPy.

```sh
python3 -I -B independent.py evidence/test.json evidence/decisions.json
node crosscheck.mjs evidence
```

## Rebuilding private model observations

None of the commands above need model files. For an actual model rerun use a fresh directory on a provisioned Linux CPU host. The study used six threads and one process per model. The worker requires the original checkpoint digests, the matching tokenizer, the archived CPU reader and expert source, Python with torch, tokenizers and NumPy, GCC with OpenMP, and the pinned runtime. The runner checks 282 shards and the helper binary and weights. The receipts also include the actual shared library hashes. Do not substitute a different binary or quantization and call it a replay.

Set the following paths in the local environment without publishing them.

| Name | Local input |
| --- | --- |
| `MODEL` | Inkling 2 Mini text checkpoint directory with the original manifest |
| `BLAKE` | Doppler's `src/storage/blake3.js` implementation, checked by digest |
| `QWEN` | Qwen3.6 35B A3B Q4_0 GGUF with the recorded hash |
| `RUNTIME` | llama.cpp b13000 directory with llama-server and the matching libraries |

The worker copies contain only source and the inputs explicitly staged. These examples use a local work directory. Keep raw hidden states, private runtime logs and fitted projections out of publication. All outputs require new paths.

```sh
set -eu
umask 077
here=$PWD
root=$(mktemp -d)
bash stage.sh "$root/worker"
cd "$root/worker"
cp "$here"/evidence/teach.jsonl .
sha256sum teach.jsonl >teach.sha256
bash worker.sh teach
```

Verify the projection hashes before evaluation. For a fresh experiment refit from the new receipts using the training key alone, and lock that model separately. The commands below check against the original projections and original locked selection for a literal rerun.

```sh
cp "$here"/evidence/{lenses.json,test.jsonl} .
sha256sum test.jsonl >test.sha256
bash worker.sh test
cp "$here"/evidence/choices.json .
sha256sum choices.json >selection.sha256
bash worker.sh peer
```

Use the [policy](policy.py) and [timing wrapper](measure.py) on the scoring host, keeping the two reference keys separate. The folder contains the recorded `teach/` and `test/` trees as they become available. Run `python3 -B measure.py train FOLDER` after teaching, `choose` with the test local rows and no test peer replies, then `decide` after freezing the requested IDs and collecting replies. Freeze the resulting decisions before adding the evaluation key. The [score program](score.py) and [ledger](ledger.py) each accept `FOLDER teach OUTPUT` or `FOLDER test OUTPUT`. Use a new output name for each result.

For the [separate two-model run](live/PLAN.md) use the checkout with the fitted public files. The staging script copies no held-out answers, decisions or labels. It requires the original binary projection rebuilt in teaching.

```sh
cd "$here"
bash live/stage.sh "$root/live"
cp "$root/worker/teach/local/readout.npy" "$root/live/"
(cd "$root/live" && bash run.sh)
```

Place the new public files from `served/` and the new `verified.json` in a fresh directory, excluding the private server log. Run `python3 -B live/verify_live.py evidence NEW_DIRECTORY` to check that the live run reproduces the recorded actions. New timings and their dependent file digests will differ. Keep independent timing records separate from the originals.
