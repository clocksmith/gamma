# Reversing a real projection did not teach Inkling the deadline rule

**Development result. No promotion.** On a live Inkling 2 Mini checkpoint,
the nonlinear program changed more than 146,000 actual weights and
moved the YES minus NO margin by as much as 3.56. It corrected no
answers. The linear and nonlinear programs returned identical labels
on all sixteen development questions. There is no evidence here that
learning to choose between them would have improved these decisions.

[Results](TABLES.doc.jsonl) · [Exact operator](OPERATOR.doc.jsonl) · [Replay](REPLAY.doc.jsonl) ·
[Unified working paper](../manuscript/working.pdf)

## What we tested

The earlier readout experiment had no remaining base errors after the
fork. This time we checked room to improve first. Each task had
four fitting pairs, eight development pairs and four unrelated retention
questions. The authors of the method created all cases. This is an
exploratory sequence of screens and all three are reported.

| Task | Correct decisions | Pairs with errors | Next action |
| --- | ---: | ---: | --- |
| Return eligibility | 14/16 | 2 | Retired before fitting |
| Conflicting refund reports | 11/16 | 5 | Retired before fitting |
| Business-day deadline | 8/16 | 8 | Tested four weight transforms |

The final task asks whether a response came more than two weekdays
after filing. Every answer from the base model was NO. This provided
decision headroom but left open a possible constant shift toward YES.
We therefore count a contrast pair only if both decisions are correct.
The day of the reply is the only fact that changes.

## Exact restoration on the deployed representation

A [304-byte program](curve.mjs) selects 32 adjacent pairs in the output
projection of attention at layer 23. Two successive integer lifts act on
ranks of representable FP16 numbers. In the nonlinear condition the
second update uses the first coordinate after its change. The inverse
runs in reverse order. The operator rejects a nonfinite intermediate.
The [GPU kernel](lift.wgsl) reads no saved weights when reversing.
Only the addressed matrix is checked. Calibration and verification read
back the matrix. These checks do require temporary storage.

The earlier IQ03 path reversed a quantized working state. Here the
starting point is the deployed FP16 projection. Its SHA-256 is
`51e490207c57a547e6e3c4e10857bf19cfc0ac8a200900f00ce7c5de9e92bdd8`.
Across eight nonempty installations, each installed state matched a
CPU prediction and each inverse returned that starting digest. A fresh
unrelated probe reproduced both reference logits every time.
Median verified installation and reversal took 17.95 and 18.08 ms with
full readback. No comparison to an unverified adapter pointer change
or an unimplemented fused matmul follows.

## Equal movement, different effects

Both signs of each program used the same eight examples for selection.
The measured relative displacement of the selected weights ranged
from 0.4996 to 0.5003. The best fitting nonlinear sign still had
higher support loss than leaving the model alone. Its larger logit
movement did not buy a different decision. Translation scored 9/16,
fixing two late replies and losing one reply that was on time. Both
corrections were for Friday filings. It got only two pairs right.
A scalar threshold fitted to the original margins scored 11/16.
A direct calendar routine computed every answer exactly.

A separate exploratory readout estimated from four pairs and compressed
to 304 bytes got 14/16 correct and six whole pairs. The same classifier
with full-precision coefficients scored 14/16. Both lost two of four
unrelated decisions when left active. This is a competing external
classifier. Its input is the final hidden vector. It provides no
evidence that the model autonomously learned a rule.

## Freeze and scope

* [Development filter](DEVELOP.doc.jsonl), [training and movement gate](FIT.doc.jsonl),
  [supplemental controls](ALTERNATIVES.doc.jsonl), [compact comparison](COMPACT.doc.jsonl).
* The initial screen was pinned at 06ba92bc8, the second at 7d3e01b1e
  and the third at c416b4d55. The matched fitting gate was fixed at
  c689bd9bf before the deadline screen. The final native primary
  comparison was pinned at 882fde082 before the eight trials.
* The [secondary diagnostic](DIAGNOSTIC.doc.jsonl) and additional comparisons
  were designed while primary development measurements were running.
  No result from them changes the primary verdict. There was no
  independent holdout in this study.

## Location and representation

The weights are the separate linear projection after the layer-23
sigmoid gate. Native Doppler source at e90cdf85a1e54bff4d1d245557596ceac2ff5b65
shows the [linear and gate
matrices](https://github.com/clocksmith/doppler/blob/e90cdf85a1e54bff4d1d245557596ceac2ff5b65/src/loader/inkling2-loop-loader.js#L205-L206)
and the [order of
operations](https://github.com/clocksmith/doppler/blob/e90cdf85a1e54bff4d1d245557596ceac2ff5b65/src/inference/pipelines/text/loop/loop-layer-executor.js#L448-L454).
The [attention kernel](https://github.com/clocksmith/doppler/blob/e90cdf85a1e54bff4d1d245557596ceac2ff5b65/src/gpu/kernels/inkling_attention.wgsl#L55-L67)
uses the head index before the 128-dimensional lane. The deployed instrumented
module digests appear in run.sha256. We checked the entire loaded tensor
against its archived shape, layout, dtype, single active materialization
and starting hash. We did not validate alternate transposed deployments
or packed expert kernels.

Each selected program is active for a whole request, including retention
probes. Resetting request state after inversion is important. The evidence
does not establish safe mid-conversation switching or concurrency with
other requests. The checkpoint on disk was unchanged. Jupiter used a
private process, shared host activity checks and an idle-service guard.

## Interpretation

The larger score change of the nonlinear family relative to the proportional
one does not isolate the effect of curvature. In particular one minus cosine
is even, unlike the signed proportional map. The realized directions differ.
Selecting a row sign by the output embedding difference ignores the intervening
network. None of the tested curves isolates the best possible direction.
One cannot infer from this development screen that nonlinear editing generally
fails, that all linear methods behave alike, or that a model can already choose
effective programs for itself.

## What the alternatives changed

The resident rank-one adapter fixed four answers and broke one. Its
11/16 matches a scalar threshold on the existing margin, although the
adapter got four pairs right versus three for the threshold. Both kept
4/4 unrelated answers. Both activation interventions and the scrambled
weight edit preserved the original decisions. Four retrieved examples
fixed three answers and lost three. The [case-level record](contrasts.json)
specifies the corrections and regressions. All of these scores use a
binary forced choice. The [timing table](TABLES.doc.jsonl) separates fitting,
inference and reversal where measured. These methods have different
storage and setup costs. This was no matched-cost superiority test.

A [separate scorer](v7judge.py) checked all 24 deadline labels including
the eight fitting examples, recomputed polarity selection from raw
scores, and checked recorded installation, inverse and reset evidence
for eight primary interventions. Its [verdict](independent.json) agrees
with the main scorer. This was independent analysis of the same
developer-created data and logs, without a separate device rerun.
See [the supplemental logging caveat](REPLAY.doc.jsonl#supplemental-runner-logging-limitation).

## Stop decision

Retire the tested projection rule. The nonlinear arm had to beat the
other weight edits by two decisions and disagree with the proportional
arm on six pairs. It disagreed on zero. Neither a new selection policy
over the identical decisions nor another search on these examples
can establish the claim. Leave evaluation data and recursion closed.

A distinct next hypothesis is that the useful signal is already
present later in the computation. On new development cases involving
conflicting evidence, estimate a discriminative direction on the
paired differences after each recurrent pass. Compare the same
external readout at each location before training any edit. Require
separation of the opposite cases without changing unrelated answers.
Only then test whether the direction can be implemented by a reversible
coupling inside the model. That proposed test has no results yet.

### Is the nonlinear result just a bad threshold?

For each of the eight pairs, compare the YES minus NO margin on the
late record with the margin on its on-time counterpart. A single
threshold can classify both correctly only if the late margin is
strictly larger. Adding a common offset leaves this ordering unchanged.
The [recorded scores](decision-check.json) give the right order on
5/8 pairs before editing, 6/8 with proportional coupling and only
3/8 with nonlinear coupling. Thus no common threshold can recover
more than three complete pairs from the selected nonlinear edit.
This is a necessary condition, not a fitted threshold or a claim that
all three intervals overlap. It also shows why similar accuracy can
hide a real difference in what two edits do.

## Prefix reuse

A separate [cached generation check](CACHE.doc.jsonl) matched all sixteen
retrieval decisions exactly. Eight requests reused 158 of 185 tokens.
Generation took 40.44 seconds in total with reuse and 69.08 seconds
without. The cache reported up to 104.50 MB allocated. These are
single-token generation times on one fixed stream. The forced-choice
timings in TABLES.md measure a different API.
