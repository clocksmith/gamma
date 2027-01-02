# WWX compressor collection

Five C11 implementations share the WWB1 magic bytes. Their predictors and
header conventions differ. Always decode a file with the build that encoded
it. Keep each implementation's archives in its own directory.

| Implementation | Part 2 | Complete C source | Mode selection |
| --- | --- | ---: | --- |
| Gemini | [Original mixer](gemini/wwx_beat_part2.c) | 58,434 B | Heuristic based on vocabulary and transformed length |
| Codex | [Independent mixer](codex/wwx_beat_part2.c) | 42,468 B | Tries both modes and retains the smaller archive |
| XML depth | [Supplied XML-aware mixer](xml-depth/wwx_beat_part2.c) | 49,847 B | Uses word replacement for at least 64 bytes with a nonempty lexicon |
| Two-layer | [Two-layer mixer](two-layer/wwx_beat_part2.c) | 50,414 B | Tries both modes and retains the smaller archive |
| Hybrid | [Revision 41](hybrid/README.md) | 52,706 B | Tries both modes and retains the smaller archive |

[Part 1](wwx_beat_part1.c) is shared. The [Codex changes](codex/part1.patch)
address word boundaries, vocabulary growth, empty sorting and decoder underrun.
Two-layer and hybrid use the same patched Part 1.
The [58,198-byte Gemini variant](variants/gemini-paste.patch) differs only in
comments and whitespace. It counts as the same algorithm.

## Assemble and check

Run from this folder with Python 3.9+, patch and a C11 compiler. The assembler
checks the original byte counts and SHA-256 digests in [sources.json](sources.json).
The build directory is disposable. Edit the tracked inputs, never the generated files.

```sh
python3 assemble.py
for name in gemini codex xml-depth gemini-paste two-layer hybrid; do
  cc -O3 -std=c11 -Wall -Wextra -Wpedantic -Werror "build/$name/wwx_beat.c" -lm -o "build/$name/wwx_beat" || exit 1
done
```

All five support automatic compression, forced raw compression with
`c --raw`, and decoding with `d`. Raw mode still uses context compression.
Gemini, Codex, two-layer and hybrid also accept `c --wrt` to force word replacement. Only
Gemini provides the in-memory `v` command. Choose fresh output paths.

```sh
name=xml-depth
out=$(mktemp -d)
"build/$name/wwx_beat" c README.md "$out/sample.wwb"
"build/$name/wwx_beat" d "$out/sample.wwb" "$out/decoded"
cmp README.md "$out/decoded"
```

## Hybrid development results

An [extra vote from a normalized suffix](folded-match/README.md) saved 119 bytes
including program cost on the 10 MB raw test. It lost the other three comparisons.

[Revision 41](hybrid/README.md) reduced the first 10 MB archive from 1,932,506
to 1,914,333 bytes. Raw and automatic mode produced identical archives.
The [measurements](hybrid/results.json) include the two forced modes,
package costs and a second 1 MB slice. To include the hybrid in the shared
benchmark, pass `--impls gemini,codex,xml-depth,two-layer,hybrid`.

## Matched enwik9 comparison

The [matched comparison](evidence/matched-20270101.json) ran the original four builds on
the first 1,000,000, 10,000,000 and 100,000,000 bytes of enwik9. Their SHA-256
digests are in the file. Each archive was decoded by its own build and matched
its input. The table gives archive bytes.

| Input | Mode | Gemini | Codex | XML depth | Two-layer |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 MB | auto | 235,191 | 228,707 | 248,867 | 211,818 |
| 1 MB | raw | 232,190 | 228,707 | 240,728 | 211,818 |
| 10 MB | auto | 2,154,519 | 2,204,707 | 2,372,407 | 1,932,506 |
| 10 MB | raw | 2,186,668 | 2,261,807 | 2,401,739 | 1,932,506 |
| 100 MB | auto, raw for two-layer | 20,804,450 | 21,554,731 | 23,644,286 | 17,875,045 |

Adding gzip -9 of each one-file source (14,364, 11,899, 12,408 and 13,810 B)
keeps the order. Two-layer is the slowest build: on 100 MB it took 702 s to
encode and 464 s to decode, against 166 to 243 s for the others. Five coders
shared the host, so times compare only within that file. Two-layer's peak
memory is 5 to 45 times the others' (1.8 GB against at most 335 MB on 100 MB),
so these runs do not separate its model from table capacity. Its settings were
tuned on the first 1 MB and on bytes 5,000,000 to 8,999,999, so its 10 MB result
is not held out.

A [capacity control](evidence/capacity-control-20270102.json) changed only
two-layer's table cap. With 2^16 and 2^17 slots per context it peaked at 84 and
110 MiB on 10 MB, for 2,090,242 and 2,033,105 B, and at 274 and 298 MiB on
100 MB, for 20,564,533 and 19,905,710 B. So near Gemini's memory two-layer is
3% to 6% smaller than Gemini on 10 MB and 1% to 4% smaller on 100 MB, against
10% and 14% with full tables. Most of the 100 MB lead comes from memory.

Ranges read: the 10 MB prefix contains bytes 3,000,000 to 9,999,999, which the
[block-search plan](../enwik9-block-search-v1/PLAN.doc.jsonl) reserves for the
independent-vocabulary study, and two-layer's tuning slice lies inside them. The
100 MB prefix also contains the ranges that plan seals: E2 [28,311,552,
33,554,432), H2 [33,554,432, 41,943,040) and H3 [67,108,864, 83,886,080). None
of these results is sealed-range evidence.

The same file records two faults in the Gemini build. Its mixer shifts a
negative value left, which the undefined-behaviour sanitizer stops on. Its
decoder keeps running on an archive that states a 2^33-byte stream.

## Two-layer

[Two-layer](two-layer/wwx_beat_part2.c) keeps Part 1's lexicon, word
replacement and coder state and replaces the predictor. Each of 22 hashed
contexts gives three inputs: a bit-history estimate, its confidence and the
byte that last followed the context. The contexts cover byte orders 1 to 8,
the current word with up to three earlier words, byte classes, the byte above in the previous line, what
followed the last one and two bytes, markup state and the match prediction.
Eight weight sets chosen by different contexts feed two second-layer mixers,
and three calibration tables finish. Probabilities reach the coder with 16
bits. Tables grow with the input up to 2^22 slots per context. The header
holds the revision, the mode, both lengths as variable-length integers and a
CRC-32 of the input.

```sh
python3 assemble.py
python3 two-layer/check.py
python3 two-layer/bench.py --out result.json INPUT [INPUT ...]
```

`check.py` round-trips generated inputs in every mode with an optimized build
and an undefined-behaviour-sanitizer build. It also checks that encoding is
deterministic and that damaged archives are refused or decode exactly. It finishes in under a minute.
`bench.py` defaults to the original four builds.

## Existing evidence

The [January 1 comparison](evidence/comparison-20270101.json) labels Gemini
as `other`. It records compiler settings, file hashes, complete archive sizes
and timings. All 108 round trips passed. The following sizes use automatic mode.

| Input | Input bytes | Gemini archive | Codex archive |
| --- | ---: | ---: | ---: |
| 256.one feed.xml | 208,337 | 43,367 | 39,891 |
| Gemini source | 58,434 | 11,244 | 10,407 |
| Codex source | 42,468 | 9,574 | 8,914 |

The XML-depth version has no measurements in that comparison. These figures
exclude executable costs. The matched binaries were 53,304 B for Gemini and
69,448 B for Codex. The [Codex checks](evidence/codex-checks.json) cover Linux,
macOS and sanitizer builds. Run `python3 build/codex/verify.py` for synthetic
checks. No full enwik9 result or sealed-range evidence is claimed here.

The [residual trace and transform kit](../enwik9-block-search-v1/tx/README.md)
has its own interface and tests.

## Fable B_0

[Fable B_0](fable/README.md) is a separate compressor with its own archive
format, Makefile and tests. Its archives start with `GMB0ARC1`. `assemble.py`
does not build it and it cannot read WWB1 files. It is the integer-only
context-mixing coder that the transform kit plugs into.

On the same three enwik9 prefixes, with transform 204, its archives are
237,576, 2,246,779 and 21,331,695 bytes using 1.7 GB of tables, and 240,003,
2,342,736 and 23,094,363 bytes at its default 0.2 GB. With the larger tables
it is smaller than XML depth at every size and smaller than Codex on 100 MB.
Gemini and two-layer are smaller throughout. [Its record](evidence/fable-b0-20270102.json)
has the hashes, settings and checks. Its runs used another host, so the times
do not compare with the table above.
