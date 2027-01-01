# Forward-only adaptation lost to fixed Walsh

**Closed at development. Neither Rung 3 nor Rung 4.** The evolving basis beat both full-space random probes and coordinate probes on all 24 streams. Fixed Walsh beat it on 17 streams and had the lowest mean log loss. The basis frozen at the fork split the streams 12–12 with evolution. There was no retune, new holdout or Inkling run.

[Pre-run contract](PROTOCOL.doc.jsonl) · [Frozen source](FREEZE.sha256) · [Results](first/result.json) · [All support budgets and query scores](first/streams.json) · [Clock and checkpoint](first/run.json)

## What changed after the fork

The common prefix had 16 upright locomotion episodes. B3 and C inherited identical signed 8-bit factors. During the next 24 episodes, each arm could inspect 16 scalar support losses from 18 examples. Only one 24-example forward pass scored the chosen edit, with no query feedback. Each reported loss averages the 24 episode losses per stream and then the 24 streams. The primary gate required at least 3% lower loss than every comparator with one-sided paired stream sign tests and Holm family alpha 0.025.

| Arm | Query loss ↓ | Correct / 13,824 | Accuracy | C wins on loss | Adjusted p for C | CPU s |
|---|---:|---:|---:|---:|---:|---:|
| B1 single coordinates | 2.6545 | 4,740 | 34.29% | 24/24 | 0.000000238 | 0.122 |
| B4a full-space two-point Adam | 2.7183 | 4,842 | 35.03% | 24/24 | 0.000000238 | 0.207 |
| B2 fixed Walsh | **1.9430** | 5,179 | 37.46% | 7/24 | 1 | 0.301 |
| B3 frozen learned basis | 2.0868 | **5,209** | 37.68% | 12/24 | 1 | 0.296 |
| C evolving basis | 2.1346 | 4,904 | 35.47% | — | — | 0.277 |

C's loss was 19.59% lower than B1 and 21.48% lower than B4a, but 9.86% higher than B2 and 2.29% higher than B3. The sampled diagonal energy statistic correlated −0.024 with C's episode loss advantage over B3. This is an exploratory proxy from nine directions. The full curvature-weighted capture ratio cannot be identified from these scalar calls.

## Accounting and limits

- The [previous study](../lattice_subspace_v1/README.md) supplied the same 18,232-byte checkpoint, with identical SHA-256. A separate preparation step reproduced it before the test. The runner uses the old data loading and episode construction functions only. The [native forward path](forward.cc) reads one mutable Q16 model with fixed row scales, has no backpropagation or weight copy, and stores no dense perturbation or gradient array. Each support probe is reversed before the next. Every arm ends with a SHA-256 check against the original model. All 3,264 episode-arm checks passed, including the 384 common-prefix episodes.
- The six paired rank-one slots span both matrices. The persistent dictionary occupies 3,594 bytes (19.71% of the network) per subspace arm. The three temporary outer probes occupy another 1,797 bytes. Row scratch, normalization, step computation, activations and other arms' dictionaries are separate. The 20% gate covers persistent proposer state only. Six slots do not shrink total process memory to that limit.
- Each post-shift arm received 9,216 support evaluations and 576 query evaluations. Including the common prefix, the study consumed 52,224 support and 3,264 query calls. B1 and B4a use eight opposing probe pairs. B4a performs a single reset Adam update from the eight directional estimates. B2 and B3 use one baseline, six one-sided probes and nine search radii. C uses three radii and reserves six calls for orthogonal row-block probes. It updates its factors after rollback using quantized, deflated covariance updates. All 24 live dictionary digests changed. This compares the budgeted strategies jointly. It does not isolate the effect of changing the basis while holding line search fixed.
- A scalar finite difference is a slope estimate. The implementation uses a normalized descent direction and measured line search. It has no exact Jacobian or Gauss–Newton step. The earlier matched-backprop ranking cannot establish that projections must always lose to Adam. Adam rescales the gradient, and the objective measured here is on different examples from the support loss.
- Development only. The same six people contribute shifted examples across streams. These are synthetic rotated pairs of static postures with the destination as the label. Seed-level p-values describe this replay conditional on the reused data. No population inference or inference-runtime deployment follows. No claim that all forward-only methods fail.

## Verification

[Freeze](FREEZE.sha256) at `9aac20d0a2c6025891dfbdec6089924d523d2123`. Apple Silicon CPU, Apple clang C++17, Python 3.13.2, NumPy 2.2.3, SciPy 1.15.2. Elapsed time was 3.62 seconds including compilation and process startup, 2.67 seconds in the runner and 1.83 seconds in the episodic screen. No model download, accelerator or paid service. Run the first four commands for offline checks. For full replay set HAR to the local [Anguita et al. UCI HAR archive](https://archive.ics.uci.edu/dataset/240/human+activity+recognition+using+smartphones). The script verifies its digest. Timing and floating-point results may differ by platform.

```sh
shasum -a 256 -c FREEZE.sha256
shasum -a 256 -c RECEIPT.sha256
./run.sh check
python3 -B audit.py
out=$(mktemp -d)
./run.sh "$HAR" "$out/replay"
cmp first/result.json "$out/replay/result.json"
cmp first/streams.json "$out/replay/streams.json"
```
