# Exact search over independent enwik9 blocks

On a held-out 5,000,000-byte slice, reusing identical encodes reproduced
all 35 reference archives byte for byte and reduced wall time from 492.02
to 369.54 seconds. This result covers raw, token and field-demultiplexing
transforms in the [revised protocol](E1b.doc.jsonl).

## Evidence

[The cmix-max-flex 1.2 build](parent-build/README.md) reproduced the published
compressor and decoder stub hashes. Its corpus score remains unreplicated.
[Component tests](semantic-cache/README.md) cover index storage and paging.

The [first protocol](PLAN.doc.jsonl) failed during the reference decode. In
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
  H2 and H3 remain sealed. See [the goals](#project-goals) for promotion rules.

## E2 stopped on development data

The [internal pilot](PLAN-E2.doc.jsonl) at `5886b5a1f` retained all 32 exact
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

## Project goals

<details>
<summary>Goals: enwik9 block search</summary>

<!-- project-goals:start -->

This project began on 29 December 2026, at its owner's request. It looks for a new mechanism of
lossless compression that makes [enwik9](http://mattmahoney.net/dc/textdata.html) smaller than the threshold of the
[Hutter Prize](http://prize.hutter1.net/). On that day it had no result for the whole corpus.

The earlier project in [`projects/enwiki9`](../enwiki9/AGENTS.md) stays archived and read-only,
with its results, its failures and its withdrawn claims. The pilots beside it that were stopped stay stopped.

A goal counts as met only with a receipt that someone else has reproduced. Until then its figures are targets, not results.
The measures below were set by the team that does the work.

E3, E4 and E5 lead to the aim. E1 and E2 make the search for strategies faster; they help, and nothing waits for them.

## Goals, in order

<!-- goals: generated from the private Mesh registry -->
1. **E3, a new mechanism that makes the archive smaller.** Find a lossless mechanism that the known entries do not have, and show that the gain comes from it. New means: a search of the published entries and papers, dated and kept with the result, finds no earlier use of it for this purpose. The base is the qualifying program with the smallest verified complete size on enwik9 that keeps to the prize limits and can be rebuilt from public source, taken from a dated list that is frozen with the protocol. Done when, on a sealed range that was not used before, its complete size is at least one byte smaller with the mechanism than without it, with the same source, options, range and way of counting and only the mechanism changed; a separate decoder restores the input exactly; and a second party confirms the result, the comparison without the mechanism and the search for earlier use. A trial on a smaller codec of our own is a screen that may choose what to build, and does not meet this goal. Complete size is counted for E3, E4 and E5 as the [official rules](http://prize.hutter1.net/hrules.htm) say: compressor, plus self-extracting archive, plus needed options; or, with a separate decoder, compressor, plus twice the decoder, plus archive, plus needed options, where the decoder counts once if it is the same program. Tables, dictionaries and models are part of these. A program may be counted as a zip file of its source and makefile.
2. **E4, larger ranges, one step at a time.** Run what passed on the first 10M and then on the first 100M bytes. Both contain ranges that earlier steps have used, so they show size, time and memory at scale and are no fresh test; a claim that a gain carries over to new data needs a sealed range of its own. Done when both sizes meet thresholds that were committed before the run: exact decode, the same archive on a second run, complete size, and a forecast of size, time and memory for the whole corpus that stays within E5. Stop at a failed threshold.
3. **E5, the prize threshold on the whole corpus.** Compress and restore the canonical 1,000,000,000 bytes of enwik9 (SHA-256 `159b85351e5f76e60cbe32e04c677847a9ecba3adc79addab6f4c6c7aa3744bc`) with the mechanism of E3, with a complete size, counted as in E3, strictly below 99% of the smallest total on a frozen, dated list after that percentage is rounded down to whole bytes. The list holds the official record and every entry sent in before ours that is still being judged. This is our own cutoff, and it is stricter than the prize: the prize compares with the record accepted when an entry is judged, and an earlier entry becomes that record only once it is accepted. On 29 December 2026 the [official record](http://prize.hutter1.net/) was 100,424,672 bytes, so less than 99,420,425 are needed. The smallest [entry being judged](https://mattmahoney.net/dc/text.html), cmix-max-flex 1.2, had 91,431,988 bytes, so our cutoff is below 90,517,668 bytes while it is pending or if it becomes the record. If an earlier entry falls out, the list is made again. The planning target is 90,000,000 bytes, and 96,000,000 is only a milestone on the way. Both lists and the rules are read again before the run and before an entry is sent in. x86 Linux or Windows, no other data and no extra installation, one CPU core, no GPU, no network, less than 10 GB of memory, less than 100 GB of temporary disk and under 70,000/T hours for each program, where T is the single-core Geekbench 5 score of the machine. Done when a second party builds it from clean source, gets the same archive again and decodes it byte for byte, with commands, hashes, itemized sizes and resource traces. Starts only after E4 and with hardware reserved. Meeting this goal is a technical result and not an award. Sending in an entry, and the public source it needs, is a separate decision of the owner.
4. **E1, exact search without repeated work.** Find the best strategy for each independent block while encoding each distinct block and codec configuration just once. The key holds the block, the whole configuration, the backend and the source version. Streams that carry state are a separate case and never share these results. Done when every archive byte, index, tie and decode equals the unchanged exhaustive search first on the exposed range and then on a sealed one, in less wall time and less CPU time than that search from a cold start, and within 2 GiB of peak memory. The protocol names every range and the timing method, and is committed before a sealed range is opened. The report counts the runs for each distinct key.
5. **E2, a cost model that may skip work.** Predict which strategies cannot win, with a stated uncertainty, and skip only those. Features, model, thresholds, strategies and search budget are frozen before the blind range is opened. Done when, against E1's exact search, wall time and CPU time each fall at least threefold with everything counted, the true winner is kept in at least 98% of the blocks, the archive grows by at most 0.05% and every archive decodes byte for byte. A second party draws at least 10% of the skipped pairs of block and strategy by a fixed seed and computes their exact cost as in E1. A skipped pair that would have won under E1's tie rule is a miss: it counts against the 98% and is reported, and is not an error of the check. Coverage and peak memory are reported too.
<!-- end goals -->

<!-- project-goals:end -->

</details>
