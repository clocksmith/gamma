# WWX hybrid

On the first 10,000,000 bytes of enwik9, revision 41 saved 18,173 archive
bytes over the two-layer parent. Adding the zipped C program and Makefile
leaves a saving of 17,514 bytes. Both programs compress and decompress.
These are development measurements on Apple Silicon. The [receipt](results.json)
includes the input, source and archive hashes.

| Input | Two-layer | Hybrid | Archive saving |
| --- | ---: | ---: | ---: |
| First 1 MB | 211,818 | 210,070 | 1,748 |
| First 10 MB | 1,932,506 | 1,914,333 | 18,173 |
| Bytes 99,000,000 through 99,999,999 | 218,534 | 216,776 | 1,758 |

The last row starts both predictors cold in forced raw mode. This range
comes from the already exposed 100 MB prefix. It checks a different stretch
of text, with no model state carried in. A full 100 MB hybrid run and a blind
comparison remain open. No other compressor's unpublished score is a control.

## What changed

The two-layer predictor keeps its match model, final calibration and CRC.
Codex supplies the patched word transform and the idea of combining longer
byte histories with sparse character classes. Gemini tracks the XML field
and XML Depth tracks nesting. The hybrid uses both as hints derived from
earlier bytes. It also tracks punctuation, distance from punctuation and
recent word lengths. The model can learn to ignore an unreliable hint.
The eight extra contexts bring the count to 30. Revision 41 has a distinct
header so its decoder refuses archives from the parent.

On the first 1 MB, the initial context changes saved 544 bytes but added
572 bytes of gzipped source. Giving a confidence vote only to histories that
saw one bit value, reducing the initial weight and learning rate, and using
punctuation and byte pairs to choose mixer weights improved the result.
Removing all eight extra contexts from the final configuration produced
210,766 bytes. The 696 byte difference measures their joint effect on that
prefix. The individual ideas were not independently qualified.

The receipt lists the exploratory raw encodes in order. The first row
named `hybrid` is the initial experiment. `compact` lowers the learning rate
and initial weight, `features` changes the confidence vote, and `banks`
changes weight selection. Starting from `features`, `pure` uses fixed votes,
`slower` lowers the rate and weight, and `word` replaces the longer orders
with word histories. `combined` is revision 41. `fewer` removes the eight
contexts. Only the selected build went through the full fixture checks.

## What the decoder costs

| First 10 MB, bytes | Two-layer | Hybrid |
| --- | ---: | ---: |
| Archive alone, forced raw | 1,932,506 | 1,914,333 |
| Archive plus zipped source and Makefile | 1,946,558 | 1,929,044 |
| Archive plus XZ compressed Mac executable | 1,952,022 | 1,934,561 |

Each row uses one accounting convention. The executable row uses the same
compiler command in each extracted source package and XZ preset 9. It assumes
an available unpacker and system libraries. Executable sizes can vary by
toolchain and build path. The hybrid package rebuilt in a fresh directory
and produced exactly the same archive. On the 10 MB prefix forced word
replacement used 1,946,191 bytes. Both modes restored every byte.

The hybrid used about 2.15 GiB peak resident memory during raw encoding,
versus about 1.65 GiB for the parent. The runs overlapped other work.
Timings describe individual runs. No throughput or prize claim is made.

## Reproduce

From the collection directory, use Python 3.9 or later, patch and a C11
compiler. The runner checks the assembled source hash and writes the
program and source package under `build/hybrid/`.

```sh
python3 assemble.py
python3 hybrid/run.py --check
python3 hybrid/run.py --sanitize --check
python3 hybrid/run.py /path/to/enwik9_1000000.bin /path/to/enwik9_10000000.bin
python3 hybrid/run.py --mode raw /path/to/enwik9_99000000_to_100000000.bin
```

The runner compares decoded bytes and repeats each encode. The default runs
raw, word replacement and automatic selection. The sanitizer switch selects
UndefinedBehaviorSanitizer. AddressSanitizer stalled at startup even on a
trivial control program on the measurement host.

For a single file after assembly, choose unused output paths.

```sh
build/hybrid/wwx_beat c input.xml output.wwb
build/hybrid/wwx_beat d output.wwb restored.xml
cmp input.xml restored.xml
```
