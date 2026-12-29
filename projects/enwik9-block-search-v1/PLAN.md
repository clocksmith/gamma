North star — [v4](../enwiki9/contracts/research/v4/objective-contract.json) requires exact reconstruction of 1,000,000,000 bytes in at most 96,000,000 fully counted bytes, with 95,000,000 as the stretch target.
Headroom — the fixed 35 recipes repeat 194 of 447 calibration calls and 288 of 722 holdout calls by geometry. Faster search alone saves zero archive bytes.

# E1 protocol

The preflight counts come from the archived sampler and block offsets, before
examining payloads. The proposed 70% hit fraction would require many more
identical blocks. Keep 70% and 3x wall speed as explicit stretch measures.
An independent reviewer confirmed these counts before any run. Freeze the
following acceptance tests on both slices.

* Start each search cold. Use the three baselines plus the first 32 distinct
  random recipes in the original order. Compare every recipe to the unchanged
  [MCS1 implementation](../enwiki9/tools/monte_carlo_strategy_search.py)
  at SHA-256 `2d6e47627972a06955209186b2b65713d531368711ed9fde4c5378f11057d64b`.
* Match every wire byte, per-block selection, choice counts and payload totals.
  Decode every archive back to exactly the original input. Charge magic,
  original length, sorted compact JSON header with its length, index, length
  and payload. Each integer uses unsigned base-128 varints. Select the smallest
  payload then earliest index, even across an index-width boundary. Break
  recipe ties by trial order. Keep the archived field tail unchanged.
* Execute each distinct independent block and candidate exactly once. Bind
  block digest and size, complete candidate configuration, codec source,
  interpreter, architecture and actual backend versions. Reject state-carrying
  streams. Check cache corruption, versions, ties, repeated candidates,
  empty input and partial blocks on fixtures.
* Require strictly lower wall and CPU seconds and at most 2 GiB peak RSS.
  Run sequentially on one CPU worker, reference then memoized. Include
  scheduling, hashing, serialization, archive writes and decoding. Input
  staging and cross-checking the two finished runs are shared diagnostics.
  Charge both the Node driver and Python workers. Bound each leg to 20
  minutes. Stop on any failure. No holdout retries or post-hoc tuning.
* Report archive size and the full size of the archived Python source
  containing the decoder separately. Dependencies and standalone packaging
  remain unpriced. These runs cannot qualify a full score or a competition win.

## Fixed byte ranges

Read only the named half-open interval. C0 uses the 10,000,000-byte file.
Everything else uses the 100,000,000-byte file. Keep [3000000,10000000)
reserved for the earlier independent-vocabulary project.

| Purpose | Start | End | Seed | Calls / distinct by geometry |
| --- | ---: | ---: | ---: | ---: |
| C0 exposed calibration | 0 | 3000000 | 923 | 447 / 253 |
| H1 independent confirmation | 16777216 | 21777216 | 20261229 | 722 / 434 |
| E2 fit A | 10485760 | 16777216 | | |
| E2 fit B | 22020096 | 28311552 | | |
| E2 calibration | 28311552 | 33554432 | | |
| H2 blind pruning | 33554432 | 41943040 | | |
| H3 codec confirmation | 67108864 | 83886080 | | |

Only the independent reviewer opens H1, once, after C0 passes and the
implementation is frozen. Reserve the other ranges for separate protocols.
E2 needs frozen arms, feature costs, a calibrated uncertainty rule, thresholds,
audit seed and budget. Compare to exact memoized search. Require at least 3x
lower wall and CPU time including overhead, at least 98% winner retention,
at most 0.05% archive growth, and an independent sample of at least 10% of
discarded arms. Record empirical coverage, missed winners and memory.
