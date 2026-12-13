# Reproducing the CPU screen

[Pre-run freeze](https://github.com/clocksmith/gamma/commit/8030ff1fc9ce780ba261723069fc9b944e283067)
includes the method, task hashes, thresholds and independent scorer. The
author and scorer worked in separate contexts. The author saw the task
contract and no method or development cases. The scorer saw the schema and
decision rule and no method or cases. The builder opened cases after the
freeze and qualification. The splits are by instance. The templates recur
between support and test. The two skills and small sample sizes limit
inference. No claims about unseen template families or pretraining overlap.

## Receipt-only verification

From this directory, use Python 3.13 without optimization. No checkpoint,
network, accelerator or third-party packages are needed for these steps.

```sh
shasum -a 256 -c FREEZE.sha256
shasum -a 256 -c CASES.sha256
shasum -a 256 -c RECEIPT.sha256
python3 -B -m unittest -v test_score
python3 -B audit.py first
```

The [generator](make.py) reproduces the exact JSON case array. The verifier
checks it in memory, reruns the [scoring rule](criteria.md) on the saved
outputs, recomputes packet checksums and sign choices, compares unchanged
answers and validates the recorded restoration checks.

## Full local replay

The original machine was an Apple Silicon Mac with 24 GiB RAM. Dependencies
were Python 3.13, NumPy 2.2.3, gguf 0.17.1, PyTorch 2.9.1 and tokenizers
0.22.2. Use three PyTorch CPU threads. The code performs no downloads.
Set QWEN_ROOT to the local converted
`qwen-3-5-0-8b-q4k-ef16-af32-vf16` directory if it is outside the default
Reploid weight store. The exact manifest SHA-256 is
`cdda7ddc748f581e3c79b5067fc8647a20d43c7030644e0c48b1560a1ac30d7d`.
The [CPU implementation](model.py) verifies the tokenizer and all 18
shards. It dequantizes Q4_K to FP32, uses the packaged output matrix,
and evaluates all 24 text layers, including the recurrent layers.
No native Doppler benchmark or cross-runtime bit-parity claim is implied.

```sh
set -e
python3 -B -m unittest -v test_packets
out=$(mktemp -d)
python3 -B hybrid.py "$(cat first/seed.txt)" > "$out/hybrid.json"
cmp first/hybrid.json "$out/hybrid.json"
python3 -B lift.py "$out/stack.json"
python3 -B -u run.py cases.json "$out/screen"
python3 -B score.py cases.json "$out/screen/predictions.json" > "$out/score.json"
python3 -B reconstruct.py "$out" > "$out/reconstruction.json"
python3 -B audit.py "$out"
```

Reconstruction runs in a fresh process. It reads the packet bytes and
reference hashes, without the support file or an activation cache. It
regenerates all selected matrices and all intermediate stack states. The
negative control deliberately attempts to remove one overlapping program
without clearing the other. That disposable process exits with the altered
RAM copy. The model files remain untouched. Compare token sequences,
scores, matrix hashes and sign choices. Timings and memory readings vary
across runs. Floating-point reductions may differ on other hosts.

## Cost boundaries

Each edited matrix is 1,024 × 3,584. Its Q4_K packed data takes 2,064,384
bytes, Q16 data takes 7,340,032 bytes plus 4,096 scale bytes, and an FP32
working copy takes 14,680,064 bytes. There are two Q16 matrices. The screen
keeps extra evaluation copies for prefix sharing and the original conversion
control.

All fitted arms use four score-bearing prefills plus eight readouts on cached
upstream states, four prefix replays to reconstruct, and for Q16 arms another
four to undo. These replays see no new labels. The seed control could omit
anchor records and prefix replay in a specialized implementation. The measured
LoRA path reconstructs two FP32 factors (18,432 bytes) and materializes their
product for scoring. Its revert timer excludes deallocation. ICL repeats the
four demonstrations on every test prompt. They occupy 131 and 153 tokenizer
IDs for formatting and arithmetic, respectively, or 295 and 345 bytes if
packed at 18 bits per token before framing. The raw demonstration strings
are 478 and 519 UTF-8 bytes. No common wall-time or RAM advantage follows.

Identical prefixes share one upstream computation within a test question.
Generated token counts, calls and timing include early stops. This favors
later arms on cache hits. Per-arm decode seconds must not be ranked.
The support comparison uses the same label and score budget with slightly
different linear algebra work. This is one reset rank-one fitting rule, with
no full gradient step, iterative Adam training or unrestricted LoRA search.
