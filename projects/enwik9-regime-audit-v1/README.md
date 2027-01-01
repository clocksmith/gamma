# Where the compression budget should go

**Choose the adaptive byte predictor with a 4 MiB repeat window (b2).**
On the exposed 1 MB of enwik9 it used 270,426 payload bytes from a cold
start. When it continued the 2 MB training stream, the same 1 MB added
250,308 bytes. After charging source and framing, its projections beat
the strongest measured rival by 8.39% cold and 9.89% warm.

This selects a baseline for a separately reviewed experiment. It establishes
neither a 7 MB evaluation result nor a full archive score. Only public bytes
[0, 3,000,000) were read. The [v1](../enwik9-dict-neural-pilot-v1/README.md)
and [v2](../enwik9-dict-neural-pilot-v2/README.md) stops stand.

## Adaptation and repeat memory

[Plan](PLAN.doc.jsonl) revision 3 was reviewed before implementation. Both stages
received independent code review before their respective runs. All 13
comparisons in the [stream ledger](e3.json) use measured lengths. Each
warm payload is the size of the encoded 3 MB prefix minus the size of the
encoded 2 MB prefix. Warm cost assumes one continuing stream. It is not a
standalone encoding of the last million bytes.

| Method | Cold payload | Cold projection | Warm payload | Warm projection |
| --- | ---: | ---: | ---: | ---: |
| xz -9e | 303,888 | 2,127,344 | 279,068 | 1,953,604 |
| zstd -19 | 312,936 | 2,190,680 | 285,950 | 2,001,778 |
| bzip2 -9 | 296,437 | 2,075,187 | 291,491 | 2,040,565 |
| A0 frozen counts and mixer | 304,622 | 69,512,753 | - | - |
| A1 adaptive counts and mixer | 287,130 | 2,018,053 | 272,927 | 1,918,632 |
| A2 with 64 KiB window | 272,148 | 1,913,179 | 254,338 | 1,788,509 |
| A2 with 4 MiB window | 270,426 | 1,901,125 | 250,308 | 1,760,299 |

All sizes are bytes. The projection counts seven payloads, one 128-byte
header and one copy each of custom decoder source and fixed assets.
The custom streams contain the header. We subtract it for cold payloads
and it cancels in warm differences. Stock tools retain their own framing
and get the same 128-byte allowance. The complete [C11 file](context.c)
costs 8,015 bytes for each custom arm, including the 913-byte marked cache
block, encoder and diagnostics. A1 pays for that block too. A0 loads
67,372,256 bytes of frozen counts and weights. Adaptive arms start from
constants in source, with zero dictionary or initialization assets.

The strongest cold rival was bzip2, so the 99% ceiling fell from 2,106,070
to 2,054,435. Xz set the warm ceiling at 1,934,067. For A1 and A2 these
allow 292,327 cold and 275,132 warm payload bytes. A0's snapshot alone
exceeds either ceiling. The best cold A2 window had to clear both ceilings
without reselection. Its margins were 153,310 and 173,768 bytes.

A1 used 10.40% fewer warm payload bytes than frozen A0 and 5.74% fewer
cold. Warm A1 retains the last six bytes of context and has different
flush accounting. The first six bytes cost 28.8 ideal bits for warm A1
versus 38.4 for A0. The ideal-minus-actual gaps were -6.8 and -62.2 bits.
The cache then reduced A1's charged projection by 5.79% cold and 8.25%
warm, above the required 1% in each case.

### Where the savings came from

A2 looks up the most recent matching six bytes, verifies them in a ring
buffer and predicts the following byte. It updates a confidence estimate
and uses distinct mixer weights by match length. This tests the cache
and mixer together. Any effect of the memory alone remains unresolved.

| A1 minus selected A2, ideal bits saved | Cold | Warm |
| --- | ---: | ---: |
| Markup covered by a repeated 32-byte window | 30,757 | 41,263 |
| Other markup | 45,402 | 61,082 |
| Prose covered by a repeated 32-byte window | 8,113 | 12,630 |
| Other prose | 49,359 | 65,969 |

The [frozen labels](classes.json) classify 391,815 bytes as markup and
the remainder as prose by exclusion. These are heuristics. Labels are
used only after prediction. Rows round independently and use the actual
integer probabilities before flushing. Prose contributed 43.0% and 43.4%
of the savings. Long repeats accounted for 29.1% and 29.8%. A different
split shows 80.3% and 82.7% of savings on bytes where a match was active,
including shorter matches. These two breakdowns overlap.

The cost is decoding speed. The 4 MiB variant used 1.55 CPU seconds to
restore 1 MB cold versus about 0.02 for xz at coarse timer resolution.
Its combined 3 MB decode took 5.05 seconds of wall time and reached
76,021,760 bytes of sampled RSS. The window is only part of that memory.
The model also uses 64 MiB of hashed counters and a 4 MiB position table.
Timing includes tracing and final state checks for custom arms. Each
decode reproduced the original bytes. Encoder and decoder probability
traces and final state checksums agreed. Trace files are excluded from
the payload because the decoder generates its own and never reads them.

## Why the neural estimates were higher

The [neural ledger](diagnostics.json) contains seven single-thread runs.
Each received four passes and 15,628 updates. Payload here is floating-point
loss rounded up to bytes. Assets were serialized. The ordinary and history
limits use the v2 ceilings of 2,106,070 and 1,966,964 less assets and 128
framing bytes, divided by seven and rounded down. They optimistically
allow zero decoder source. No integer neural stream was built.

| Model | Hidden | Output rank | Parameters | Forward GMAC/pass | Assets (B) | Payload (B) | Ordinary limit | History limit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Byte | 214 | 16 | 39,494 | 69.82 | 41,982 | 373,276 | 294,851 | 274,979 |
| Byte | 214 | Direct | 86,742 | 164.35 | 89,180 | 361,220 | 288,108 | 268,236 |
| Flat | 470 | 16 | 101,958 | 69.96 | 111,233 | 365,509 | 284,958 | 265,086 |
| Flat | 470 | 64 | 173,718 | 129.64 | 183,137 | 335,114 | 274,686 | 254,814 |
| Flat | 163 | 16 | 57,443 | 33.17 | 65,797 | 370,411 | 291,449 | 271,577 |
| Mapped | 163 | 16 | 57,204 | 69.97 | 71,435 | 389,314 | 290,643 | 270,771 |
| Mapped | 470 | 16 | 121,367 | 184.42 | 136,519 | 380,947 | 281,346 | 261,473 |

**E1 passed the 5% output constraint test for flat tokens.** Widening
the projection from 16 to 64 reduced estimated bits by 8.32%. Direct
byte output saved 3.23%, in the inconclusive band for that comparison.
Both changes cost more parameters and compute. The best neural payload
still exceeded its ordinary limit by 60,428 bytes. Flat rank 64 and
mapped width 470 both exceeded the v2 asset caps.

**E2 failed the equal-width test.** At rank 16 the mapped model used
5.10% more bits at width 163 and 4.22% more at width 470. The test
required a 2% advantage at 470. Widening reduced flat loss by 1.32%
and mapped loss by 2.15%. Mapped width 470 took 2.63 times the original
70 billion forward multiply-accumulates per pass. It made 1,792,265
predictions per pass versus 832,198 for flat. Forced steps already cost
zero predictions. Every ambiguous END was retained.

The single-thread gap between mapped 163 and flat 470 was 23,805 bytes.
Mapped 470 recovered 8,367 bytes, leaving 15,438. The ledger's
`recoveredBytes` instead references the historical two-thread v2 gap
of 23,662 bytes, giving 8,224. The difference comes from the 143-byte
change in the flat reference. Equal width closed only part of the gap
in this configuration. A single seed does not establish a general
ranking of hierarchical models.

## Decision boundary

The selected cold cache payload was 26.04% below the best v2 neural
payload and 19.30% below the best new neural estimate (flat rank 64).
None of the seven new neural estimates came within 5% of its ordinary
limit. The adaptive comparison therefore determines the
decision. The full audit charged 651.14 of 1,800 CPU seconds. All workers
stayed below 2 GiB. Measurements used one CPU core on one machine.

A follow-up should compare the selected predictor against independent
PPM and context-mixing compressors under the same complete cost rules.
Those rivals were absent here. Any such run needs its own reviewed
plan. These results give no reason to reopen the two pilots, tune on
the reserved bytes or infer a full-corpus advantage.

## Reproduce the checks

Run `python3 -B audit.py` from this directory to recompute the decisions,
shapes, byte charges, hashes and resource checks using only the standard
library. It checks recorded evidence without fitting models or reading
the corpus. The [pre-run provenance](spec.sha256) names the original
review inputs. The two planning scripts named there were external
references. Their machine-specific paths are not dependencies. The
portable [classifier](labels.py) must reproduce all three digests in
[classes.json](classes.json) before measurement. Its repeat flags can
include overlapping occurrences. The labels never enter the coder.

For synthetic tests use Linux x86-64, Python 3.12 and NumPy 1.26.4.

```sh
work=$(mktemp -d)
gcc -O3 -std=c11 -Wall -Wextra -Werror -pedantic context.c -o "$work/context"
CONTEXT="$work/context" python3 -B -m unittest -v test_adapt
```

The measured entrypoints below require separate compute admission. They
show the original run parameters and fresh output directories. Use the
reviewed adjacent v2 checkout, the public 10 MB prefix as `CORPUS`, a
leased CPU as `CPU`, GCC/G++ 13.3, CPU PyTorch 2.13.0, xz 5.4.5,
zstd 1.5.5 and bzip2 1.0.8. The second command checks the committed E3
receipt by digest. A new E3 run has different resource counters, so its
receipt must be checked separately before attempting a new comparison.

```sh
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1
taskset -c "$CPU" nice -n 15 python3 -Bu adapt.py "$CORPUS" "$work/e3"
# Check the E3 decision and obtain independent review before the next stage.
taskset -c "$CPU" nice -n 15 python3 -Bu diagnose.py "$CORPUS" "$work/neural"
```

Each invocation uses one CPU. The monitor samples process trees and
records a cumulative child peak in addition to sampled per-stage RSS.
Very short jobs can complete between samples. CPU times have tick
resolution and wall times include polling. The neural driver includes
the published first-stage CPU charge and a ten-second reserve. The
first stage already includes a fifteen-second reserve for checks.
Both reviewers independently checked the saved stream and neural ledgers
without retraining. Only small ledgers belong in Git. Local streams, snapshots and traces
are temporary.
