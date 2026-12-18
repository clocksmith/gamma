# Reproducing the comparison

Use this directory from a checkout of the result revision. Public checks need Python 3.11 or later, NumPy, Bash, shasum and no network or models.

```sh
python3 -B -m unittest discover
python3 -B teaching.py
python3 -B verify.py
```

The [plain Python scorer](independent.py) can be run in isolation to recover every selection, adoption and score. It reads only the original case key, a subset of the previously fitted coefficients and the records of acted-on decisions with all comparison replies joined for grading.

```sh
python3 -I -B independent.py evidence/author/labels.json used.json evidence/decisions.jsonl
```

The test fixtures use invented votes. The headroom calculation regroups just the two public training partitions in their original round order. The verifier rebuilds the author inputs and the paired split. It recomputes every bound and the charges for either invocation order. At the intermediate locks use `python3 -B verify.py local` before collecting replies or `python3 -B verify.py peer` before opening labels. Use `shasum -a 256 -s -c FREEZE.sha256` to check the protocol independently.

## Inputs and authority

The author and judge worked separately, as did the author of the independent scorer. The judge received exactly the unlabelled final items and tested both meanings. They agreed with the author on all 240 positive answers, with zero ambiguous items. Authoring took 150 seconds and judging took 33 seconds as reported by those roles. These are elapsed times from separate sessions of the same agent family on a shared host. They do not measure human labeling effort. The [case hashes](CASES.json) pin both keys, the author program, both copies of the raw input and the exact paired presentation. No key is staged with either model.

## Rerunning the physical workers

Use previously provisioned resources matching the [original environment](../readouts/REPLAY.md#rebuilding-private-model-observations). Reuse the exact private `readout.npy` trained in that run. All other parameter files are public. Neither worker can use the other worker's predictions for inference. Run the two phases in separate, new directories. Keep the raw server log and model files private.

First stage the local comparison from the checkout. The inputs below assume the final published evidence is available. For an independent run with a new scoring directory, copy only the unlabelled requests and use the new measurements and new selection lock. Keep any previous receipts intact.

```sh
set -eu
umask 077
root=$(mktemp -d)
bash stage.sh "$root/inkling"
cp evidence/requests.jsonl "$root/inkling/"
cp "$PRIVATE_READOUT" "$root/inkling/readout.npy"
(cd "$root/inkling" && sha256sum requests.jsonl > INPUTS.sha256 && bash worker.sh local)
```

On the scoring host, in a separate study copy with a new evidence directory, save the requests, verified.json and local/{batches.jsonl,ledger.json,receipt.json}. Run `python3 -B timed.py choose` and check the local replay. Freeze choices.json before the helper stage. A literal replay uses the published choices.

```sh
bash stage.sh "$root/qwen"
cp evidence/requests.jsonl evidence/choices.json "$root/qwen/"
(cd "$root/qwen" && sha256sum requests.jsonl choices.json > INPUTS.sha256 && bash worker.sh peer)
```

Transfer peer/{calls.jsonl,ledger.json,receipt.json} for offline scoring. Run `python3 -B timed.py decide` and `python3 -B timed.py costs`. Check the peer replay and lock decisions.jsonl before adding the author and judge records. Run `python3 -B timed.py grade` and compare the two scoring implementations. Physical timers, memory observations and dependent hashes will vary. Do not replace the original receipts with those from a new execution.
