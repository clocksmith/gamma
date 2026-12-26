# Dictionary and neural coding on the public 10 MB enwik9 prefix

Independent Gate 0 review passed on 2026-12-26. Commit `953dd9093` freezes the
[reviewed plan](PLAN.md) and [experiment](experiment.json) byte for byte.
Their draft labels describe the submitted copies. The frozen SHA-256 values are

- PLAN.md `7e430f235e5f1b03e9dfa9f831e204ba268b52f1f645ba72d3ed399ff87579cc`
- experiment.json `59b3630bf12778ae17af1d33678900fe63295a2aef6370e74bd5b3d1eee534df`

Use only the public corpus identified there. The archive stays retired.
The first decision uses training and tuning data alone. A projected miss
ends the pilot before the standalone decoder, cross-platform validation
or evaluation. No result has been measured at freeze.

## Tuning screen

Use Linux x86-64 with two CPU cores, Python 3.12, NumPy, CPU PyTorch,
zstd 1.5.5 and xz 5.4.5.
Run from this directory with a fresh scratch output. The default input is
the adjacent archived public corpus. Use `--corpus PATH` for an identical
copy. Verification hashes every slice, then exposes only train and tune.

```sh
g++ -std=c++17 -O3 -Wall -Wextra -Werror -pedantic learn.cpp -o learn
python screen.py verify
python -m unittest -v test_screen test_classical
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
Run it before changing the environment or rebuilding the helper.
