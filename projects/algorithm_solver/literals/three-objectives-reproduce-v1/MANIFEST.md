# Three Objectives: Standalone Replay Manifest (`three-objectives-reproduce-v1`)

**Publishable finding:** In fixed-vocabulary code selection under exact minimum-token parsing, the training-token winner can lose on unseen code as vocabulary size grows (budget-dependent reversal), and fewer tokens need not mean fewer complete archive bytes. **This is NOT a claim of a better general-purpose compressor**: trained `zstd` is smaller than every static dictionary here, and `BPE` produces smaller complete archives than `exact-closed` on all three fresh repository panels at the matched large DAG header budget.

Run from a clean clone of `clocksmith/gamma`, or export the entire `projects/algorithm_solver/literals` subtree at the replay revision and keep its layout. The driver reads its sibling studies, corpora and receipts. With dependencies installed, the commands below run offline and preserve frozen tracked files.

```sh
cd projects/algorithm_solver/literals/three-objectives-reproduce-v1
python3 -B reproduce.py            # checksums, claim verification, Prop. 1 check, Study 1 unit tests, A1a check (~25 s)
python3 -B reproduce.py --full     # adds Study 1 strict replay (109 s) + isolated Study 2 C retrain & byte-exact diff (~3 min)
```

Both modes use Python 3.10+, `shasum`, a C compiler and the zstd library and headers. The full run also needs the `zstd` 1.5.7 CLI, Hugging Face `tokenizers` (tested with 0.22.2) and `tiktoken` (the sealed native-encoder version is 0.14.0). Install the wheels before disconnecting. To use a separate interpreter for `tiktoken`, set `TIKTOKEN_PYTHON` to its path.

## What Is Verified

| Study / Claim | Folder | Check |
| --- | --- | --- |
| Frozen Study 1 artifacts (`SHA256SUMS-FROZEN`) | `objective-holdout-v1` | `shasum -a 256 -c SHA256SUMS-FROZEN` |
| Frozen Scaling artifacts (`SHA256SUMS-FROZEN`) | `scaling-v1` | `shasum -a 256 -c SHA256SUMS-FROZEN` |
| Study 2, 20-repo JS transfer, and A1a receipts & scripts | `three-objectives-reproduce-v1` | `shasum -a 256 -c SHA256SUMS` |
| Core reversal, exact-trainer survival, scaling negative, and archive-byte claims | all 5 folders | `reproduce.py` (`verify_core_claims()` recomputes and asserts headline ratios directly from committed JSON) |
| Proposition 1 (expansion-defect bound) on 3,000 synthetic corpora (81,385 premise cases, 0 failures) + 6-file counterexample | `closure-holdout-v1` | `check_normalized_pairs.py` |
| Study 1 parser, Huffman, varint, header round-trip, and 13 broken-receipt rejections | `objective-holdout-v1` | `test_bits_oh.py`, `test_replay.py` |
| Matched-header DAG round-trips (A1AF/A1AD), 6 corruption controls, `b_max=1` identity, normalized pruning, native encoders, lean zstd | `a1a-fixed-budget-v1` | `replay.py check` |
| Study 1 full strict replay (decode all archives byte-for-byte, rescore 4 sets, retrain all dictionaries byte-exact, post-hoc checks) | `objective-holdout-v1` | `replay.py all --strict` (`--full`) |
| Study 2 isolated C-engine retrain (`engine_closed.c` compiled in temp dir; byte-exact match against frozen Study 2 & Study 1 dictionaries) | `closure-holdout-v1` | `reproduce.py --full` (`verify_closure_retrain_isolated`) |
| Scaling confirmatory scoring algebra (`test-results.json` re-derived from `dev-scaling-test-confirm.json` and `predictions.json`) | `scaling-v1` | `reproduce.py` (`verify_scaling_algebra`) |

## What Is Not Claimed or Reproduced

- **Not a better compressor:** Every static dictionary is larger than trained `zstd-19` on Study 1 (`90,271` B per-file / `60,841` B one-stream on unseen CodeNet; `60,631` B / `27,680` B on Express). On all three fresh repository panels at matched large DAG header budget (`33,241` B / `33,238` B), `BPE` produces fewer complete archive bits than both `open` and `exact-closed`.
- **Wall-clock timings** vary by host CPU and are not asserted for equality.
- **Native runtimes:** Quick mode allows a missing native wheel and reports `PART` in the A1a status line. Full mode passes `--strict` to A1a and requires both live checks. The repository-panel comparisons use the frozen score files. Neither command downloads new repository samples or reruns those panels end to end.
- **Separate tracks excluded:** Six-Bit capacity proofs (`bits-reproduce-v1/`, `capacity-hybrid-certificate-v1/`) and learned cooperative repair (`bits-coop-repair-harness/`) live in their own replay packages and are not bundled here.

## Frozen Artifact Pins

- Study 1 (`objective-holdout-v1`): rules `54f4ca1f9`, freeze `9d7d54b9e`, results `d12125387`, strict replay `350900ec2`.
- Study 2 (`closure-holdout-v1`): freeze `96423fc63`, results `f24954812`, exact chains `22de2b354` / `e5e93bd3f`, normalized-pair audit `b44f772fc`.
- Scaling (`scaling-v1`): preregistration `4d0a4c0d7`, predictions `c8c565555`, sealed test `7e9d8abff`.
- Fresh repository panels & closeout: `frozen-js-transfer-v1` (`37ec5d407`), `a1a-fixed-budget-v1` (`89462b4f1`, reconciled at `cdeeabb9f`).
