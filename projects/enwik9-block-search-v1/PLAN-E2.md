North star — [E5](GOALS.md) requires a complete independently decoded 1 GB archive and all charged components within 96,000,000 bytes.
Headroom — [H1](H1.json) took 369.54 seconds after exact reuse. A further threefold gain requires avoiding expensive unique encodes while preserving the winning indices.

# E2 proposal for independent review

Keep H2 unopened until a separate
training receipt, frozen model and measured cost budget exist. Retain all
E1b results. The smaller blocks and fixed portfolio below define a new
comparison. Run its own exact memoized control.

## Scope and sample size

Read the intervals in [PLAN.md](PLAN.md) from the 100 MB file. Reset each
independent block at 65,536 bytes. Training A and B give 96 blocks each.
Calibration gives 80. H2 gives 128. Reject overlapping intervals or shared
digests across splits. Exclude C0, H1 and the reserved vocabulary slice.

Use one ordered MCS1 recipe with these eight candidates. Use the pinned
candidate defaults for all other fields.

| Index | Transform | Backend | Level |
| ---: | --- | --- | ---: |
| 0 | raw | zlib | 6 |
| 1 | raw | zlib | 9 |
| 2 | raw | bz2 | 9 |
| 3 | raw | lzma | 6 |
| 4 | raw | lzma | 99 |
| 5 | tokens, 64 | lzma | 6 |
| 6 | tokens, 64 | lzma | 99 |
| 7 | field_demux | lzma | 99 |

For the formal model, measure at most 1,536 training pairs and 640 calibration pairs. Fit one
ridge model per candidate with penalty 1, training-only standardization,
all C11 features and a level-1 raw DEFLATE probe. Predict payload bits
per byte and log wall time per byte. Calibrate a one-sided bound on the
disjoint 80 examples per candidate at nominal error 0.02. The rank is
80 of 80. Fewer than 49 examples give no usable bound at this level.
Report actual coverage on H2 since nearby blocks can be dependent.

## Policy and blind gate

Use the two batches in [live.mjs](model/live.mjs). Measure one predicted
leader per block. Evaluate every other candidate whose lower bound is
at most that leader's exact payload. Use zero extra margin. Never skip
an uncalibrated candidate. Select by payload bytes then original index.
Freeze the output before computing the smallest hash ranks for a 10%
audit rounded up, with seed `enwik9-m2-audit-v1`. A separate reviewer
must reproduce the sample and its exact costs. An audited improvement
is a miss. It cannot change the submitted result.

Before H2, freeze source, compiler, interpreter, codec and feature identities,
recipe, trained model, budget and sample rule. Require a successful replay
on generated data, an exact decoder round trip, and sufficient projected
headroom for both time targets including the audit. Stop on insufficiency.
Never use H2 to choose a model or a threshold.

The paired blind comparison uses one CPU worker, an empty memo, a 2 GiB
peak RSS cap and a 20-minute limit per leg. Bound training and calibration
together to 20 minutes and the same memory. Run screened search first
and freeze the resulting archive digest and selections. Run independent
exact memoized search on the same inputs and up to 1,024 unique pairs.
Count driver, workers, native startup, feature extraction, probing,
inference, serialization, hashing, audit and decode. Keep separate
training and installation costs and report end-to-end totals as well.
Capture process-tree CPU, elapsed time and memory including shutdown.
Trace estimates alone cannot qualify a run.

Pass only with exact decode, at least 126 of 128 exact winning indices,
at most 0.05% complete wire growth, and at least 3x improvement in both
CPU and elapsed time over the matched exact search. Report misses, bytes
lost, empirical coverage, discarded sample and peak memory. No retries.
A miss blocks promotion and leaves H3 sealed. A pass concerns search
cost only. E3 still requires a separately verified complete size gain.

## Development stop before formal calibration

The eight-arm control includes both C0 and H1 winner families. Retain
this comparison even if a wider portfolio would show a larger speedup.
The pilot uses only the 12 MiB set aside for training. It has its own
internal split, frozen before the first read.

| Internal role | Start | End | Blocks | Maximum candidate encodes |
| --- | ---: | ---: | ---: | ---: |
| Fit | 10485760 | 16777216 | 96 | 768 |
| Calibrate | 22020096 | 26214400 | 64 | 512 |
| Screen | 26214400 | 28311552 | 32 | 256 including audit |
| Exact control | 26214400 | 28311552 | 32 | 256 |

Use the recipe and policy above, with internal calibration rank 64 of 64.
Run the live policy first, then the exact control. Include features, codec
calls, audit, serialization and decode in the paired timing. Report the
separate training and total costs. Require 32 of 32 exact indices, growth
at most 0.05%, at least 10% sampled skips, at least 3x lower CPU and elapsed
time, no more than 2 GiB and 20 minutes for the whole pilot. A miss stops
the experiment before formal calibration. A pass allows planning the
formal run only. No result on this pilot counts as blind H2 evidence.

Run the pilot with `/usr/bin/time -lp node pilot.mjs M2_TRAIN` on macOS.
Preserve the outer timer's wall, user, system and peak memory counters
alongside the JSON receipt. Exit 2 records an infeasible pilot. The
formal freeze must bind this plan, the runner, bridge, search, all model
sources, compiled binary, feature identity, portfolio binding and trained
model. Winner retention counts every block position.
