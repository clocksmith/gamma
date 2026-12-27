# Two mapped vocabularies for enwik9

Independent reviewers 5A and 5C passed the exact [plan](PLAN.md) and
[contract](experiment.json) in [the freeze](freeze.json). Only the first
3 MB are in scope. The earlier [single-vocabulary pilot](../enwik9-dict-neural-pilot-v1/README.md)
remains unchanged. The first screen can stop this pilot but cannot
establish an actual neural archive size.

## Reproduce S0

Use Linux x86-64, GCC 13.3, Python 3.12 with CPU PyTorch and NumPy,
zstd 1.5.5 and xz 5.4.5. Work in this folder. Choose two available
logical CPUs, here 2 and 3. Set `PY` to the Python interpreter.
The default input is the adjacent public archive file. For a sparse
checkout pass `--corpus PATH` to verify and run. Both commands use
unbuffered reads ending at offset 3,000,000.

```sh
g++ -O3 -std=c++17 -Wall -Wextra -Werror -pedantic learn.cpp -o learn
"$PY" screen.py verify
taskset -c 2,3 "$PY" -m unittest -v test_pilot
out=$(mktemp -d)/s0
taskset -c 2,3 nice -n 15 "$PY" screen.py run "$out"
"$PY" screen.py audit "$out/screen.json"
"$PY" screen.py report "$out" > "$out/rebuilt.json"
cmp "$out/screen.json" "$out/rebuilt.json"
```

The runner binds the source digests before measurement. Each of four
serial workers has one 600-second window, including preparation and
scoring. Live RSS is sampled on Linux. The recorded upper estimate
adds worker and largest child peak RSS. The three neural workers
serialize their train-calibrated assets. At S0 no integer neural stream
exists, so encode and decode MACs are null. C4a is zstd (4), C4b is xz
(5). The C2 history estimate uses the same halves that fit its dictionary.
