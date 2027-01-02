# WWX compressor collection

Three C11 implementations share the WWB1 magic bytes. Their predictors and
header conventions differ. Always decode a file with the build that encoded
it. Keep each implementation's archives in its own directory.

| Implementation | Part 2 | Complete C source | Mode selection |
| --- | --- | ---: | --- |
| Gemini | [Original mixer](gemini/wwx_beat_part2.c) | 58,434 B | Heuristic based on vocabulary and transformed length |
| Codex | [Independent mixer](codex/wwx_beat_part2.c) | 42,468 B | Tries both modes and retains the smaller archive |
| XML depth | [Supplied XML-aware mixer](xml-depth/wwx_beat_part2.c) | 49,847 B | Uses word replacement for at least 64 bytes with a nonempty lexicon |

[Part 1](wwx_beat_part1.c) is shared. The [Codex changes](codex/part1.patch)
address word boundaries, vocabulary growth, empty sorting and decoder underrun.
The [58,198-byte Gemini variant](variants/gemini-paste.patch) differs only in
comments and whitespace. It counts as the same algorithm.

## Assemble and check

Run from this folder with Python 3.9+, patch and a C11 compiler. The assembler
checks the original byte counts and SHA-256 digests in [sources.json](sources.json).
The build directory is disposable. Edit the tracked inputs, never the generated files.

```sh
python3 assemble.py
for name in gemini codex xml-depth gemini-paste; do
  cc -O3 -std=c11 -Wall -Wextra -Wpedantic -Werror "build/$name/wwx_beat.c" -lm -o "build/$name/wwx_beat" || exit 1
done
```

All three support automatic compression, forced raw compression with
`c --raw`, and decoding with `d`. Raw mode still uses context compression.
Gemini and Codex also accept `c --wrt` to force word replacement. Only
Gemini provides the in-memory `v` command. Choose fresh output paths.

```sh
name=xml-depth
out=$(mktemp -d)
"build/$name/wwx_beat" c README.md "$out/sample.wwb"
"build/$name/wwx_beat" d "$out/sample.wwb" "$out/decoded"
cmp README.md "$out/decoded"
```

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
