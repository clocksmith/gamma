# Replaying the frozen token measurement

The first combined measurement exited with code 1 on 15 December 2026 at 02:57 UTC. All 32 unedited fitting batches had run. The first comparison with the archived gradient failed before publishing a state, computing any site spectra for release or starting the two adapted arms. It raised `KeyError: '1'`. No development or reserved inputs are needed.

The PyTorch summary uses integer ranks. JSON supplies string keys. The [repair](probe.py) verifies both complete key sets and compares all six numeric fractions with the same strict absolute tolerance of 0.0001. The test round-trips a spectrum through JSON and rejects a missing or perturbed value at each rank. Before restarting, we also recomputed all 18 original fractions from the saved leading singular values and total norms at layers 11, 17 and 23, and ran both toy tests on the worker.

The first trace and stderr remain separate on Jupiter. Their SHA-256 digests were recorded before restarting.

| File | SHA-256 |
| --- | --- |
| First trace | `7c3fe05df0c2e53f6a82cd61e1e68041e9294ab24d33c2c99d4ae69ab5517dfb` |
| First log | `6c724573f13e5e2c4e96859fc1acb3c17c08dc385a0a31c8411403c2a34def96` |
| Original token code list | `c9344b1e351401903e5f5e4829b7a152a8865dd8b0775295a940f32952729197` |
| Original site code list | `30d9cdb9fe9b14899e06a721e135ac08d77434b15a38fc37c35bfbcf4b6ca2f9` |

We restarted the whole measurement. Only the comparison and its regression test changed in the worker, with their dependent checksums. Both study plans, generation scores, fitted weights and thresholds are unchanged. The [first trace](first-attempt.jsonl) matches the replay on position counts, hits and loss in every unedited batch. The [public verifier](verify.sh) recounts the additional batch time separately. The failed pass supplies no independent replicate.
