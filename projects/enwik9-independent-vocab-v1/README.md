# Independent vocabularies on the exposed enwik9 slice

**L3 was the only pair to beat both individual vocabularies and the adaptive
byte baseline by at least 1% in both conditions.** Its projected cost was
1,878,608 bytes cold and 1,723,488 warm. The cold pass had only 117 bytes
to spare against the strongest matched control. This is the [plan](PLAN.doc.jsonl)
outcome `Y-ind` on a tuning slice. It warrants a separate confirmation on
fresh data before any general claim. A second stage would need its own
review and compute authorization.

The screen applied 19 two-space tests to token coders and three to
byte-context variants. The plan specified no adjustment for multiple
comparisons. That matters when interpreting a single narrow pass.

The builders learned from the first 2,000,000 public bytes. All 41
configurations used the next 1,000,000 bytes for scoring. The remaining
7,000,000 bytes were never read. All 123 streams decoded exactly on Suby
x86-64, with matching probability traces and predictor state hashes.
This run used the single-host fallback. It gives no ARM result.

## What the two vocabularies contributed

L3 learned a 320-entry vocabulary by counting repeated pairs and a separate
1,024-entry vocabulary by estimating the unigram coding gain of each merge.
The two builders saw the same training bytes. Each broad token is spelled
greedily in small tokens, with an explicit end choice wherever a spelling is
also a prefix. The decoder derives the tree from the two charged dictionaries.

The builders first disagree at ID 256, immediately after the single bytes.
Thirteen small literals do not occur in the broad vocabulary. All 1,024
spellings are distinct and reconstruct their original bytes. Of those, 307
use one small token and 717 use two or more. These counts come from the
checked F1 and F8 dictionaries. The [v2 pilot](../enwik9-dict-neural-pilot-v2/README.md)
instead took the first 320 entries of one 1,024-entry vocabulary.

| Arm | Cold payload | Cold projection | Warm payload | Warm projection |
| --- | ---: | ---: | ---: | ---: |
| A2_22, frozen byte baseline | 270,426 | 1,901,125 | 250,308 | 1,760,299 |
| F1, small alone | 268,871 | 1,897,703 | 247,267 | 1,746,475 |
| F8, broad alone | 270,883 | 1,914,603 | 246,890 | 1,746,652 |
| L3, independent mapping | 265,704 | 1,878,608 | 243,544 | 1,723,488 |
| L5, independent segmentation mapping | 260,856 | 1,857,286 | 243,291 | 1,734,331 |
| N2, nested byte spelling | 265,856 | 1,883,512 | 243,765 | 1,728,875 |

All values are bytes. L3 reduced complete projected cost against its broad
control F8 by 1.88% cold and 1.33% warm, both in the plan's weak band.
F1 was the stronger comparator in both conditions. Its 99% ceilings were
1,878,725 and 1,729,010. L3 cleared them by 117 and 5,522 projected bytes.
The reduction against F1 was 1.0062% cold and 1.3162% warm. An extra
17 cold payload bytes would have reversed the result.

L5 used fewer payload bytes in both conditions. Its larger dictionary
raised its warm projection above the required F1 ceiling by 5,321 bytes.
N2 improved on its flat broad control by 4.43% cold and 3.34% warm,
yet missed the cold baseline ceiling by 1,399 bytes. None of the flat
vocabularies, nested trees, frequency trees or clustered trees cleared
both baseline thresholds. Removing the repeat cache increased both cold
and warm costs for the flat F4 and clustered C2 configurations.

## Cost and scope

Each projection is seven times the measured payload plus the 128-byte
header, the active raw regions and the full C source for that coder.
Cold payload subtracts the header and regions from the stream length.
Warm payload subtracts the encoded training stream from the encoded
combined stream, so fixed charges cancel in that difference. Warm assumes
one continuing stream. Nothing here measures a 7 MB or 1 GB archive.

L3 pays 15,220 bytes for [tc.c](tc.c), 3,074 for the broad dictionary,
258 for the small dictionary and 128 for the header. Both adaptive coders
start from constants, with zero transmitted weights. No xz discount is
applied. The nested N1 comparison derives its tree from an already charged
prefix, whereas v2 transmitted 7,728 map bytes and 258 small-vocabulary
bytes, or 7,986 bytes in total. The two studies also used different predictors.

The three complete L3 streams measured 269,164 bytes for tune, 502,861
for train and 746,405 for train followed by tune. L3 coded 477,651 tune
tokens using 5,112,478 binary decisions and 663,674 implicit bits.
The arithmetic stream exceeded ideal code length by 57.28 bits cold
and 1.50 bits warm. Across the 6 MB processed in those three streams,
L3 used 1.52 CPU seconds per MB to encode and 1.51 to decode.

The [frozen rivals](../enwik9-regime-audit-v1/e3.json) include xz, zstd,
bzip2, A1 and A2_22. Stronger PPM and context-mixing packages were unavailable.
There were no neural fits. Whether a small output head buys enough extra
compute for a stronger neural predictor remains open.

## Byte contexts and resources

X1 had the lowest cold projection among the three full byte-context
variants. It cost 1,883,626 bytes cold and 1,740,679 warm, missing the
cold baseline ceiling by 1,513. The five X1 controls each removed one
or more context inputs and paid only for their active assets. None
cleared both baseline ceilings. Each paid 11,332 bytes for [x.c](x.c).
The X1 repeat cache was active for 676,921 tune bytes cold and 793,830
warm. Its encoder and decoder used 2.41 and 2.45 CPU seconds per MB.

The receipt records the depth histograms under `build.depth` and all six
clusterings under `build.passes`. For example, the 64-way H2 tree put
36 tokens at depth one, 1,789 at depth two, 191 at depth three and 32 at
depth four. The 64-class C2 builder still moved 76 tokens on its sixth
and final pass. The pass limit does not establish convergence.

The serial run charged 1,181.16 of 5,400 CPU seconds, including a
conservative 180-second reserve for checks. Peak worker RSS was
466,468,864 bytes. The longest worker, the D2 builder, took 111.67 seconds.
The run used Python 3.12.3, NumPy 1.26.4, GCC and G++ 13.3.0, and xz 5.4.5.

## Review and reproduce

The [plan](PLAN.doc.jsonl) and [source manifest](sources.sha256) were reviewed before
measurement. From this directory, these checks need only Python 3.10 or newer
and the adjacent frozen E3 files. They read no corpus data.

```sh
sha256sum -c sources.sha256
python3 -B audit.py
```

[receipt.json](receipt.json) contains stream sizes, replay hashes, raw and
informational xz region sizes, builder checks, wall and CPU seconds, and peak
RSS in bytes. Each stream has separate encoder and decoder records.
[scores.json](scores.json) derives the cold and warm projections, ideal bit
differences, class splits, ratios, thresholds and tests. The audit recomputes
the decisions from recorded evidence. Reproducing the streams requires the
separate CPU run below.

The synthetic tests exercise both compiled codecs including malformed trees,
truncation and trailing bytes. The run uses Suby, Linux x86-64, the adjacent
v2 and E3 code, and the public 10 MB prefix as `CORPUS`. Use a newly admitted
CPU and a fresh scratch directory. Set `PY` to the provisioned Python with
NumPy, `CPU` to the leased core and `PRIOR` to the CPU seconds already used or
reserved for checks. The 5,400 CPU-second limit includes that amount.

```sh
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1
taskset -c "$CPU" nice -n 15 "$PY" -m unittest -v test_stage
work=$(mktemp -d)
taskset -c "$CPU" nice -n 15 "$PY" run.py "$CORPUS" "$work/run" --prior "$PRIOR"
python3 -B audit.py "$work/run/receipt.json" --write "$work/scores.json"
```

The C programs accept `e` or `d`, a trace output path and, for TC, a token
output path. An encoder reads a header, the active regions and the raw bytes
from standard input. A decoder reads the stream alone. Diagnostics never
supply decoding inputs. TC arm IDs start at 0 in plan order. X modes use bits
0, 1 and 2 for XB, XC and XS, with bit 3 for a literal B dictionary. Both
families store region lengths at offset 20. The predictor state digest uses
little-endian scalar fields and array elements. The range coder checks its
final code and exact EOF separately.
