# Exact search over independent enwik9 blocks

On a held-out 5,000,000-byte slice, reusing identical encodes reproduced
all 35 reference archives byte for byte and reduced wall time from 492.02
to 369.54 seconds. This result covers raw, token and field-demultiplexing
transforms in the [revised protocol](E1b.md).

## Evidence

The [first protocol](PLAN.md) failed during the reference decode. In
[trial 6](C0-legacy-failure.json) all three blocks chose the archived
word-map transform. This format lets an escaped high byte double as a
dictionary reference. A one-byte input reproduces the failure. The second
protocol removed that transform before deduplicating recipes and left the
archived source unchanged.

| Slice | Recipes | Block choices | Encodes, exhaustive to memoized | Wall seconds | CPU seconds | Peak upper bound |
| --- | ---: | ---: | --- | --- | --- | ---: |
| [C0](C0.json) | 35 | 77 | 288 to 123 | 246.50 to 146.53 | 245.45 to 146.15 | 265.67 MiB |
| [H1](H1.json) | 35 | 122 | 406 to 178 | 492.02 to 369.54 | 491.09 to 369.11 | 390.08 MiB |

The independent H1 operator verified the C0 receipt and source freeze at
`994e0fefe` before the single H1 run. C0 used Python 3.13.2 and H1 used
3.12.8. The reference and memoized legs of each pair shared the same
runtime. Both passed the exactness, compute and peak memory gates.
C0 achieved 57.29% reuse and 1.68x wall speed. H1 achieved 56.16% reuse
and 1.33x wall speed. Both missed the 70% reuse and 3x speed stretch
targets. Distinct encodes have unequal costs, so the avoided call count
alone cannot predict elapsed time. Memoization also raised the measured
memory upper bound on H1 from 309.91 to 390.08 MiB.

The smallest C0 archive was 847,621 bytes in trial 31, including 357
framing bytes. H1 trial 26 used 1,365,820 bytes including 356 framing
bytes. Both selected 64-token substitution followed by LZMA, with
different presets. Search reuse changes compute cost only.

Each receipt covers a single cold pair. Decoder-bearing Python source is
23,465 bytes, reported separately. An independently packaged decoder,
compressor and required dependencies are still unpriced. No full-corpus
compression score, incumbent comparison or competition result follows.

## Reproduction

Use Node 22, Python 3 with zlib, bzip2 and liblzma, and a C11 compiler on a
Unix host. Run these commands from this directory. No downloads are needed.

```sh
node --test --test-concurrency=1 search.test.mjs integration.test.mjs model/test_model.mjs
node audit.mjs C0 H1
```

Tests use generated inputs. The audit checks the frozen sources, schedule,
receipts and aggregate counts without reading a corpus. To repeat the
exposed calibration, run `node run.mjs C0` and keep its JSON separately.
It reads exactly the first 3,000,000 bytes of the archived 10 MB prefix.
H1 is spent. Use its recorded receipt for checks and reserve new data
for independent confirmation of future changes.

## Implementation

* `search.mjs` constructs unique jobs from content, full candidate
  configuration, codec source and runtime versions. It computes the
  integer wire cost, retains the original index tie rule and serializes the
  entire archive. The cache is private to one run. Stateful codecs need
  their own stream-level evaluation.
* `bridge.py` verifies the source hash before loading the archived sampler,
  codecs, exhaustive packer and decoder. `run.mjs` compares every byte,
  checks summary counts and round-trips both outputs independently.
* The [cost model](model/README.md) has synthetic integration coverage.
  Live predictive pruning still needs separate calibration, a frozen budget,
  an independent audit and a blind comparison to exact memoized search.
  H2 and H3 remain sealed. See [the goals](GOALS.md) for promotion rules.

## E2 stopped on development data

The [internal pilot](PLAN-E2.md) at `5886b5a1f` retained all 32 exact
winners and produced the same 734,616-byte archive but missed the 3x
compute threshold. The [receipt](development.json) records 11.17 to
7.08 wall seconds and 11.14 to 7.05 CPU seconds. Of 256 choices it
skipped 146, then audited 15 for 125 actual encodes. The two token
transforms still took 5.68 seconds together. Fitting, calibration and
setup took 56.16 seconds. The [outer timer](development-time.txt) reports
74.49 seconds for the whole process. The internal conservative memory
bound was 236,109,824 bytes. The pilot returned exit code 2 as planned.

Only training A and B were read for this development step. Formal E2
calibration and H2 remain sealed. The result gives no blind evidence
of predictive acceleration. No thresholds changed.
