# Qwen trajectory anchors on two late projections

**Development stopped.** The range program fixed five answers and broke one.
It recovered 4 of the 9 net improvements from trained LoRA. The second task
started at ceiling. Neither task satisfied all the [precommitted checks](PROTOCOL.doc.jsonl).
The separately sealed set stays unopened. No proposer fork or novelty promotion.

## Complete responses

Qwen3.5-0.8B, greedy, closed-thinking chat, four demonstrations per skill.
Apply each specialist to all 40 queries, including unrelated questions. Here
each skill column uses its own specialist. The last two columns measure the
same 16 unrelated questions with each specialist active.

| Condition | Range /12 | JSON /12 | Range retention /16 | JSON retention /16 |
|---|---:|---:|---:|---:|
| Untouched | 3 | 12 | 8 | 8 |
| Examples in prompt | 2 | 11 | 7 | 7 |
| Seeded directions | 3 | 12 | 8 | 8 |
| 48 coordinates | 5 | 12 | 7 | 8 |
| AL03 | **7** | 12 | 7 | 7 |
| Trained rank-four LoRA | **12** | 12 | 9 | 8 |

On range item 01 the model changed `1989` to `[19..89]`. On item 11 a
correct `[78..96]` became the literal template `[start..end]`. On retention
item 04 it changed `3` to `Three` when asked for one digit. That is a
format failure. It gives no evidence of losing the underlying fact.
The range LoRA also broke two JSON queries. All examples and comparisons
can be checked in [dev.json](dev.json), [predictions](dev/predictions.json)
and the independent [score](dev/score.json).

## What changed from AL02

The [earlier replay](../anchor_lifting_v2/MECHANISM.doc.jsonl) established exact
restoration after clearing dependent edits upstream first and rebuilding
the survivors downstream first. The 0.71 seconds measured removal of A
from AB. Naive subtraction used a changed key. The order independence
belongs to the reconstruction procedure, not arbitrary weight functions.

Here the two down projections see entry, an internal structural position
and termination for each demonstration. The key regenerates from the
unchanged or restored prefix. The direction still approximates credit
assignment with immutable readout contrasts. It uses the highest-loss
non-digit token internally when available, which can include content.
Search uses both signs and five magnitudes. Range selected +0.025 and
binding +0.05. Support mean token losses fell from 0.2326 to 0.1429
and 0.0518 to 0.0257 respectively. The 299 and 303 byte packets include
the tokenized supports, so anyone with the decoder can recover examples.
Both applied and restored exactly on the row-scaled integer representation.
See [grid and intermediate hashes](dev/selection.json).

LoRA here trains both factors against all target tokens including termination.
Its 73,728 FP32 factor bytes and ten backward steps give it a different
resource budget. Neither the AL02 comparison nor the v3 development
differences isolate a single causal change. Tasks, template, sites,
termination and optimization all changed. The three-position anchor gain
is descriptive. There is no inference of statistical superiority.

## Reproduction

The [freeze](https://github.com/clocksmith/gamma/commit/09ee0c6d50f73784f6a4778db1faa4e51f1a4bb2)
precedes development scoring. Independent case and scoring authors worked
separately from the builder. Only the released development inputs are
included. [INPUTS.sha256](INPUTS.sha256) also pins the private generator
and sealed split. The [run](dev/receipt.json) produced 440 greedy answers
in 704.6 seconds on CPU with zero cloud spend. Prefixes shared within a
query make the trace times unsuitable for comparing arm throughput.

```sh
shasum -a 256 -c FREEZE.sha256
shasum -a 256 -c RECEIPT.sha256
python3 -B -m unittest -q test_score
python3 -B audit.py
```

For fresh generation use the [pinned CPU environment](../anchor_lifting_v2/REPLAY.doc.jsonl)
and an existing verified checkpoint. The scorer exits 1 for a valid failed
gate and 2 for malformed data.

```sh
python3 -B trajectory.py dev dev.json replay
python3 -B score.py dev dev.json replay/predictions.json > replay/score.json
cmp dev/predictions.json replay/predictions.json
```
