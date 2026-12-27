# First-round Qwen support and draft comparison

## Development result

With 64 candidates per slot, position-specific supports lift the prefill-only
ceiling to at least ten committed tokens on 7 of the 16 prose and code rows in
leave-one-out `train.json`. The single learned shared list gives the same
ceiling on every row at that width. Both learned drafts, including the
rank-16 transition variant, commit at most five tokens on every row. These are
shared-checkout development results on saved greedy continuations.

The ceiling grants the correct order of every in-support token up to the
first miss. Count the target correction or the bonus once and exclude the
already emitted anchor. A ceiling of ten therefore requires nine supported
draft IDs in sequence. Exact draft counts use the same rule and require
token equality. The width-32 and width-64 results below refer to the
candidate count, with draft lengths K = 32 and K = 64 tested at both widths.
Each group has the same threshold count at both draft lengths.

| Leave-one-out method | Candidates per slot | Prose reaching ten of 8 | Code reaching ten of 8 | Pattern reaching ten of 4 |
| --- | ---: | ---: | ---: | ---: |
| Prefill ceiling | 32 or 64 | 0 | 0 | 0 |
| Prefill plus every prompt ID ceiling | 32 or 64 prefill IDs, plus prompt IDs | 2 | 0 | 2 |
| Position ceiling | 32 | 2 | 4 | 3 |
| Shared learned ceiling | 32 | 3 | 3 | 4 |
| Position ceiling, direct prompt copy disabled | 32 | 0 | 2 | 1 |
| Position ceiling | 64 | 3 | 4 | 4 |
| Shared learned ceiling | 64 | 3 | 4 | 4 |
| Position ceiling, direct prompt copy disabled | 64 | 1 | 3 | 2 |
| Uncapped available IDs ceiling | Uncapped | 4 | 5 | 4 |
| Exact prompt lookup draft | One path | 1 | 0 | 2 |
| Exact unary and rank-16 drafts | One path each | 0 | 0 | 0 |

`train.json` contains 20 traces. One prose continuation ends after seven
post-anchor tokens. Its observed ceiling is six at width 64, where the
first missing ID is observed. The report retains the row, labels its short
reference and caps credit at the observed length. Nine of the 16 prose and
code rows have an uncapped ceiling of ten or more. Seven of the 16 encounter
an absent ID before nine draft tokens even when given the full union of
training output, visible prompt and prefill IDs, and the anchor.

On the earlier eight `traces.json` rows, the position and shared learned
ceilings match exactly at both widths and draft lengths. All six prose and
code rows are bounded by missing IDs in that full union. At width 64 the two
pattern ceilings reach K + 1 with copying and fall to four and one with
direct copying disabled. Prompt lookup commits K + 1 on the repeat and
one on counting. The coupled draft raises the repeat from four to six
committed tokens, below the prompt-only comparator. In the 20-row replay,
coupling changes the committed count on one case, from one to two on a
prose continuation. It ties the unary control elsewhere. The synthetic
control also checks that coupling can resolve an inconsistent unary pair.

The data support broader learned candidate coverage. At width 64 the shared
list attains that coverage with one table. At width 32 the position-specific
list gains one code case at the ten-token threshold and loses one prose and
one pattern case. Candidate reordering cannot extend the prefixes
blocked by absent IDs. The single-path results show the separate cost of
choosing the correct order from the covered candidates.

## Independent scorer on disjoint development prompts

6C scored the frozen predictor on ten additional prompts using all 20
training examples. At K = 64 and support cap 64, its
[`report.json`](report.json) has the following totals. These counts exclude
the one correction or bonus per case. The scorer and data were pinned in
manifest `c0e2fd532b67416b9964a26c6ec6cb0a859b0ec39439f31e93f14c5fb6116686`
with shared-checkout development status.

| Method | Oracle draft prefix total | Accepted draft prefix total |
| --- | ---: | ---: |
| Shared prefill | 8 | 0 |
| Position-specific unary | 303 | 18 |
| Position with direct prompt copy disabled | 185 | 20 |
| Position with rank-16 transitions | 303 | 21 |
| Position ranks filtered by the shared learned set | 362 | 18 |
| Shared learned set with lookup | 362 | 66 |
| Prompt lookup only | 65 | 65 |

Position ranks gain 14 accepted code tokens over prompt lookup. The same
position scores retain those 14 inside one shared learned set. On the
two pattern traces, prompt lookup accepts 65 tokens and the low-rank
variant accepts zero. Coupling adds three accepted tokens on one prose
trace. Direct prompt copying adds 118 tokens of oracle coverage while
reducing accepted draft tokens by two. At support cap 32, the position
tables gain three oracle tokens over the shared set at each draft length.
That gain leaves the accepted total unchanged. The results support stopping
tuning of the tested position-specific palette and coupling. The shared set
retains the position ranking's accepted code tokens at both caps and has
higher coverage at cap 64.

## Predictor and comparators

- [`predict`](predictions.py) uses squared neighbor affinity from observed
  prompt and top-32 ID overlap and an exact anchor match. Each slot adds the
  exact-offset and adjacent-offset counts to a weighted output unigram and
  small prefill and prompt priors. It excludes reference rows with the same
  input IDs as the query. Rankings break ties by ascending token ID and
  narrower support lists are prefixes of wider ones.
- `predict_shared` uses the same neighbor affinity, unigram and prompt
  evidence with one shared support. It uses prompt lookup frequencies as a
  document-wide prior. The same per-slot cap applies in both arms.
- `predict_without_copy` removes explicit prompt and prompt-lookup votes. It
  retains prompt IDs as conditioning features, so a prompt ID may still be
  proposed from prefill or training outputs.
- `lookup` repeatedly matches the longest suffix of observed context, up
  to 16 IDs, to occurrences with a successor in the original prompt. The
  most frequent successor wins and ties go to the earliest occurrence.
  The anchor seeds the query and emitted tokens may extend its suffix.
  Lookup abstains once no suffix can be extended. It needs no training data.
- `draft_conditional` uses the exact `predict` support lattice and its unary
  weights. It learns a sparse next-token distribution per hashed predecessor
  bucket from adjacent training output IDs, including the transition out of
  each training anchor. Pair scores are smoothed log lift over the corpus
  unigram. The predecessor one-hot vector gives at most 16 factors, with
  278–315 nonzero counts across the 20 folds. A CPU max-sum decoder picks one
  path. At coupling zero, it uses the exact unary top-1 path on the same
  lattice. The implementation allocates no dense vocabulary-pair array.

## Cost ledger for this replay

The raw query includes two 32-bit lengths and 18 bits each for the prompt
IDs, anchor and ranked prefill IDs, including the repeated anchor at rank
one. This is 1,450–2,008 bits per training query and 1,468–1,864 per pilot
query. The widths derive from the pilot runtime's 248,320 logit slots. There
is no raw text or prefill probability payload. Prompt lookup requires only
the input length, input IDs and anchor in this representation.

| K | Support cap | Position table bits | Shared table bits |
| ---: | ---: | ---: | ---: |
| 32 | 32 | 18,624 | 582 |
| 32 | 64 | 37,088 | 1,159 |
| 64 | 32 | 37,248 | 582 |
| 64 | 64 | 74,176 | 1,159 |

Table bits assume one 18-bit ID per table entry plus a 6- or 7-bit count
per list and a preset K and cap. The tables fill the cap on both datasets.
If silicon constructs and loads the position tables, charge the table
payload and construction on each query. The shared table can be loaded
once for all positions. If the substrate constructs its own tables from
the raw query, charge the raw payload, resident data and per-query ranking
work there. These are two alternative input placements. The table payload
covers IDs only. Unary or transition weights on a physical interface would
require additional precision and transport accounting. For a single full
draft, return up to 18K bits of raw IDs and charge K + 1 target positions
for full-width verification. This replay measures first-round output only.

The supplied training corpus is resident during scoring, and the predictor
forms query-dependent statistics in scratch space. The packed projection
is 12,032 bytes for all 20 training rows and 11,328–11,676 bytes per
leave-one-out fold. It uses
one 32-bit row count and, per row, three 32-bit lengths, a 32-bit anchor and
32 bits per input, prefill or output ID. The actual `train.json` file is
16,328 bytes and its parsed row objects deep-size to 100,059 bytes in the
Orin Python process. These counts exclude Python code and query scratch.
At K = 64 and cap 64, median process CPU time over five calls per fold was
0.193 ms for prompt lookup, 0.679 ms for shared support, 6.475 ms for
position support and 55.203 ms for the rank-16 decode, including its unary
construction. The timings exclude data loading, Qwen prefill and target
verification. Whole-system latency, power, physical retention and useful
answers per dollar remain unmeasured.

## Reproduce

From `projects/chemical_inference` on Orin, using the provisioned Python 3.12
and a single CPU thread:

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
PYTHON_BIN=~/.local/share/uv/python/cpython-3.12-linux-aarch64-gnu/bin/python3.12
"$PYTHON_BIN" -B -m unittest discover -s autonomous -p test_predictions.py
"$PYTHON_BIN" -B autonomous/test_predictions.py --report traces.json
"$PYTHON_BIN" -B autonomous/test_predictions.py --report train.json
```

The report emits all groups and rows at both candidate caps and draft lengths.
Input SHA-256 digests are `a3263fa0de018a91e5965c9db807a36024d5c648c51050008b9856e88a7ccec9`
for `traces.json` and `6622e1f8b6f133a690668519010c3b0d6e1908822666ae9ece3b83dfd61aa205`
for `train.json`. The frozen predictor SHA-256 is
`6f51a9a626a58b71bbb20d3a2365b26aaf5f78811d85069850fabef30028e88d`.
