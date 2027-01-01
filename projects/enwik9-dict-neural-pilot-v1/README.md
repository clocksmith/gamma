# Dictionary and neural coding on the public 10 MB enwik9 prefix

**Budget stop.** The best dictionary model projected to 2,642,822 bytes,
536,879 above the frozen 2,105,943-byte ceiling. This is a tuning result
on a previously exposed prefix. No 7 MB evaluation, C11 decoder, ARM/x86
parity test, full 10 MB roundtrip or complete archive score followed.

## Decision

[All 46 configurations and worker receipts](screen.json) use the
implementation at `c3c9500ab`. The neural sources were already frozen
at `a593f2bcb`. The report SHA-256 is
`45f8f7d7b1e449e490a7a3e5233e4c404e2cf25623e553207e9cd4b076fc1635`.
Run `python3 audit.py` for a standard-library check of the grid, source
hashes, matched vocabulary and rank tables, asset sizes and decision.

Independent review of `c25e19386` passed on 2026-12-26. Reviewer 5C
rebuilt the helper on x86-64 and reproduced all 39 conventional tuning
streams, roundtrips and asset hashes, including all four vocabularies.
The review checked the arithmetic of all 46 rows and confirmed the stop
before evaluation. It used the recorded neural losses without retraining.
All three byte models beat all four dictionary models on this projection.

Each arm minimizes seven times its 1 MB tuning payload plus one copy of
its assets. Neural payloads use ideal float cross-entropy rounded up to
bytes. The other 39 streams were encoded and restored byte for byte.
The screen assigns zero custom decoder and framing bytes to every arm.

| Selected configuration | Tune payload (B) | Assets (B) | Projection (B) |
| --- | ---: | ---: | ---: |
| C1 zstd | 312,936 | 0 | 2,190,552 |
| C2 trained zstd, 64,000-byte samples | 317,656 | 65,536 | 2,289,128 |
| C3 xz | 303,888 | 0 | 2,127,216 |
| C4a BPE 512, K1 224, zstd | 310,968 | 2,023 | 2,178,799 |
| C4b BPE 512, K1 224, xz | 307,692 | 2,023 | 2,155,867 |
| C5 static BPE 1,024 | 482,191 | 5,763 | 3,381,100 |
| C6 bytes, L 8, H 256 | 340,377 | 85,125 | 2,467,764 |
| Candidate gain per byte, V 512, L 8, H 256 | 363,939 | 95,249 | 2,642,822 |

The strongest control was xz. The ceiling is `floor(99 * 2127216 / 100)`.
The candidate reduced one million byte targets to 531,548 tokens, but its
ideal payload still cost 23,562 more bytes than C6 on tune. Its assets
comprised 908 vocabulary bytes, 90,112 bytes of weights, 3,200 bias bytes,
five exponent bytes and 1,024 LUT bytes. Even with all assets free its
projected payload alone would exceed the ceiling. The plan ends here.

## Contract

Independent Gate 0 review passed on 2026-12-26. Commit `953dd9093` freezes the
[reviewed plan](PLAN.doc.jsonl) and [experiment](experiment.json) byte for byte.
Their draft labels describe the submitted copies. The frozen SHA-256 values are

- PLAN.md `7e430f235e5f1b03e9dfa9f831e204ba268b52f1f645ba72d3ed399ff87579cc`
- experiment.json `59b3630bf12778ae17af1d33678900fe63295a2aef6370e74bd5b3d1eee534df`

Use only the public corpus identified there. The archive stays retired.
The first decision uses training and tuning data alone. A projected miss
ends the pilot before the standalone decoder, cross-platform validation
or evaluation.

## Tuning screen

Use Linux x86-64 with two CPU cores, Python 3.12, NumPy, CPU PyTorch,
zstd 1.5.5 and xz 5.4.5.
The recorded build used GCC 13.3.0, Python 3.12.3, NumPy 1.26.4 and
PyTorch 2.13.0+cpu. Run from this directory with a fresh scratch output.
The default input is the adjacent archived public corpus. Use
`--corpus PATH` for an identical copy. Verification hashes every slice, then
exposes only train and tune.

```sh
g++ -std=c++17 -O3 -Wall -Wextra -Werror -pedantic learn.cpp -o learn
python screen.py verify
python -m unittest -v test_screen test_classical test_audit
out=$(mktemp -d)
python screen.py neural "$out"
python screen.py classical "$out"
python screen.py report "$out" > "$out/screen.json"
```

The CPU runner executes configurations serially. Linux monitors live RSS
and checks the sum of worker and largest child peak RSS after exit. Each
worker has one 600 s window including setup and scoring. A failed worker
leaves the grid incomplete. The model uses PyTorch default embedding and
linear initialization, zero output bias, float32 training, a cosine schedule
including both endpoints and float64 tuning loss reduction. Each row charges
the actual length of the serialized train-calibrated weights, biases, five
exponents, LUT and applicable vocabulary. Neural payload bytes are rounded
up from ideal float loss. Source and framing cost zero at this stage only.

C1 to C5 compress regular files of known size. C2 supplies every training
chunk in order, including any short last chunk, and charges the dictionary
actually produced. C4 charges the literal vocabulary and 16-bit inverse
rank table. C5 charges that vocabulary and one 16-bit cumulative start per
symbol with an implicit 65,536 endpoint. It uses the minimum-one rule
with training counts as weights and gives the remainder to the most
frequent token, breaking ties by ID. All conventional streams must restore
the tuning bytes. C5 includes the eight-byte flush. The reference inverse
uses the known token count under the screen's zero-framing convention.

The report checks the runtime and source digests in the worker receipts.
Use the in-directory `learn` binary for every step. The report command
checks that binary even if the workers used a different `--builder` path.
Run it before changing the environment or rebuilding the helper.
