# Reproduction and limits

## No hardware or model

Run `bash verify.sh` with Python 3.11+, Node 22 and shasum. It checks tracked files, regenerates developer prompts, verifies item margins against v8, checks inverse fixtures, recomputes verdicts from raw predictions, checks hardware receipt states and timing summaries, and runs the two external scorers' unit tests. It does not repeat the model or remeasure device time. Two external author directories contain the unreleased pairs and quads. Do not include either in replay.

## CPU experiment

From a fresh disposable directory, export STUDY as the absolute path to projects/self_transform and MODEL as the local Inkling text shard directory with the manifest hash in v8. Verify all 282 model shards against that manifest before using the archived verification record. Provide node_modules/dopplerx 0.2.10 (the float16 helper hash is b3faf423ee67d7ee592205cecbdeecaf1d028eb928a431d4eb1411b10c578c2d). Run `bash "$STUDY/inkling_warp_v9/replay.sh"`. The original CPU host used Linux, GCC 15.2, Torch 2.11.0, tokenizers 0.22.2, six threads and AVX-512. The library requires 60 GiB of available memory before loading the checkpoint. Do not run under memory pressure. The original study reused the verified v8 exports. The replay script recreates them using offline.mjs. Minor floating-point differences are possible across implementations. Compare raw margins as well as decisions.

All CPU comparisons reuse the v1 cut immediately before the final output projection. The last seven tokens suffice for the two four-tap causal convolutions. Tail scores are capped YES/NO logits compared directly. The original CPU kernel was used for the archived miss. The developer screens use an accelerated prefix and the original CPU evaluation tail. The CPU path reads packed experts. It is distinct from the Doppler native path. Timing on CPU here is diagnostic.

For the additional studies in the same scratch directory:

```sh
cp -R "$STUDY"/inkling_warp_v9/{quads,basis} .
bash basis/start.sh
bash basis/search.sh
(cd quads && bash start.sh)
bash quads/fit.sh
bash quads/evaluate.sh
```

The first two commands after the copy compute real VJPs then run the greedy basis test. Only v8 fitting cases are used. The independent positive-control screen uses a separate dataset. The actual run cached its unlabeled fitting prefixes before the basis calculations and fit the adapter before computing validation answers. Replaying a verdict never consumes the blind cases. Use the [standalone switch protocol](switch/README.md) only for a separately approved hardware test. It is a systems experiment on v8 sparse programs, with no evidence about a dense specialist's serving cost.

For the fitting-prompt byte subtotal, run `python3 -B basis/account.py` in the scratch directory after capturing v8 records. The input format is the pinned v1 CPU template. This calculation uses only the tokenizer. It does not evaluate an alternative method.
