# Two mapped vocabularies for enwik9

**S0 stopped (MISS).** The mapped predictor projected to 2,796,761 bytes,
648,570 above the buffered stop threshold. It also exceeded direct
prediction of the same broad tokens by 125,836 bytes and byte prediction
by 141,719 bytes under matched compute. This is a tuning result on an
exposed prefix. The reserved 7 MB remained sealed. No integer neural
archive, cross-platform codec result or full-corpus score was produced.

## What the mapping cost

The [22-row receipt](screen.json) records seven times the 1 MB tune
payload plus one copy of the assets and a 128-byte header allowance.
All 19 conventional streams decoded to the original bytes. Neural
payloads are estimates from floating-point loss, rounded up to whole
bytes. S0 excludes decoder source from every arm and only determines
whether to proceed to integer coding.

| Best ordinary configuration per family | Tune payload (B) | Assets (B) | Projection (B) |
| --- | ---: | ---: | ---: |
| C1 zstd | 312,936 | 0 | 2,190,680 |
| C2 trained zstd, 64,000-byte chunks | 317,656 | 65,536 | 2,289,256 |
| C3 xz | 303,888 | 0 | 2,127,344 |
| C4a B ranks, K 224, zstd | 316,483 | 5,763 | 2,221,272 |
| C4b B ranks, K 224, xz | 313,004 | 5,763 | 2,196,919 |
| C5 static B | 482,191 | 5,763 | 3,381,228 |
| C5T static trie | 482,108 | 14,325 | 3,389,209 |
| C6 byte predictor | 373,276 | 41,982 | 2,655,042 |
| C7 flat B predictor | 365,652 | 111,233 | 2,670,925 |
| Mapped predictor | 389,314 | 71,435 | 2,796,761 |

Training required 1,792,265 mapped decisions per pass for 832,198 broad
tokens. With 2.15 times as many predictions to make under the same MAC
budget, the mapped model used 163 hidden units versus 470 for flat B.
The comparison therefore includes the effect of reduced hidden width.

Both token predictors saw 433,196 broad tokens in the tuning data. The mapped
predictor used 921,473 non-forced decisions, including 246,234 choices
to end a token. END choices contributed 197,252 bits, about 6.33% of
its loss. They resolve real ambiguity. Dropping them would leave the
decoder unable to tell when a longer token continues.

The mapping saved 39,798 fixed bytes relative to C7, but each copy of
the estimated payload cost 23,662 more bytes. Seven copies outweighed
the saving. Mapped assets include 258 bytes of S merge pairs and count,
3,715 bytes of B literals and count, 7,728 bytes of routes, 56,704 bytes
of weights, 2,000 bytes of biases, six scale bytes and 1,024 LUT bytes.
Even removing the entire route table would leave the decision unchanged.

## Stop decision and regime audit

Xz set the ordinary 99% ceiling at 2,106,070 bytes. The stop-only
allowance raised it to 2,148,191. This cushion is a heuristic for possible
changes after quantization. The train-only history adjustment lowered
the xz projection to 1,986,833 and its ceiling to 1,966,964. That second
ceiling had no effect on S0. A pass would have required further work
to measure actual integer streams and per-arm decoder source.

This second miss requires a regime audit before any v3. The audit below
records the limits of the result.

- **Scale.** Both pilots used 2 MB of training data, four
  passes and small feed-forward models. The three v2 arms each took
  15,628 updates and 69.82 to 69.97 billion dense forward MACs per pass.
  Their training targets and hidden widths differed as preregistered.
- **Headroom.** At its measured asset cost, the candidate needed at most
  296,661 estimated payload bytes even for the buffered screen. It used
  389,314. Its 3.115 bits per byte also trailed the larger-budget v1
  byte predictor at 2.723. A change in mapping alone did not close the
  gap in this setting.
- **Rivals.** Xz beat every neural projection. The conditional comparison
  isolates the tested systems at the same compute budget, with different
  numbers of decisions and parameters. It cannot rule out other hierarchical
  predictors. Adaptive context counts, PPM or context mixing, longer
  contexts and larger models were outside this grid. No v3 sweep followed.

## Evidence

The freeze is `dac29d5e5`. The first controls attempt at `41971b030`
aborted on a rank restoration loop before any neural fit. It is incomplete
and contributes no rows. The corrected entrypoint at `32c84c485` passed
the added end-to-end test and ran all arms from scratch. The receipt
rebuilt byte for byte with SHA-256
`212b3b2044a764ebecc821de12ca2d5bb091d3ccd18b5966ff86cbd8d7b3fa98`.

Reviewers 5A and 5C independently checked all 22 projections and
confirmed the stop decision. They used the recorded neural losses
without retraining. 5C also verified all 1,024 routes and reproduced
all 19 conventional streams and 17 history factors bit for bit.

Check the saved result without the corpus or PyTorch using
`python3 screen.py audit screen.json` and `python3 -m unittest -v test_receipt`.

Independent reviewers 5A and 5C passed the exact [plan](PLAN.doc.jsonl) and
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
