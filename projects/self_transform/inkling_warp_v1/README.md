# Can short weight programs recover two fitted Inkling adapters?

Inkling 2 Mini on Jupiter, one local 282-shard conversion. Greedy open
generation. Both tasks ask for inclusive HTTP byte ranges. They share a
contract, so they cannot establish two independent skills. No changes to
the published checkpoint, live service, or Self-Transform manuscript.

## Fresh confirmation failed

The selected trajectory programs achieved 18/24 and 17/24 on archived
questions. When an independent author changed the wording and records,
**none of the three methods returned a fully correct JSON string on any
of the 48 primary questions**. The trained positive control also failed.
Stop at this result. No new family, tuning on these questions, or
self-adapting proposer comparison. No Rung 3 or Rung 4 claim.

| Frozen method | Exact JSON out of 24, metadata / prose | Ordered endpoints out of 24, metadata / prose | Retention out of 8, metadata / prose |
|---|---:|---:|---:|
| Unedited | 0 / 0 | 18 / 7 | 8 / 8 |
| Trained LoRA | 0 / 0 | 15 / 8 | 8 / 8 |
| Trajectory | 0 / 0 | 18 / 8 | 7 / 7 |

For metadata item 01 all three emitted `bytes=278144-343679` instead of
`"bytes=278144-343679"`. The range is correct. The consumer rejects it.
The ordered-endpoint diagnostic only asks whether both digit runs occur
in order. It does not replace the frozen score. On the prose questions
16 of the trajectory outputs also lacked the correct ordered endpoints.
On the shared arithmetic prompt asking for 432 divided by 12, both
trajectory packets returned 36 followed by a newline and a quotation
mark. Both controls returned the required answer.

The base received a slimmed-down instruction explicitly naming the JSON
string and the endpoint equation, as did both competitors. The metadata
and prose records were synthetic and the same eight unrelated questions
were shared between task evaluations. Changes in wording and data are
confounded. The experiment shows failure to transfer under this joint
change. It cannot isolate the effect of any single prompt feature. With
zero discordant exact wins the adjusted sign-test p was 1 for both tasks.
This is a floor, not evidence of equivalence.

[Pre-run rule](confirm_gate.doc.jsonl) · [Artifact freeze](https://github.com/clocksmith/gamma/commit/c96ad900348e79b23f43fe3fa40290be7392ba26)
· [192 responses](fresh/responses.jsonl) · [Independent score](fresh/score.json)
· [Case generator](fresh/generate.py) · [Scorer](fresh/score.py)

## Replay of previously scored cases

The two-layer trajectory edit recovered the adapter's exact-answer gain
on both sets. The three geometric projections did not. All 128 original
base and LoRA texts reproduced exactly on this runtime. The decoder checks
the entire answer as a JSON string equal to the required header.
Each triplet gives exact answers, valid bare JSON range strings and correct
endpoint digit pairs regardless of wrapper, out of 24. The last two are
descriptive diagnostics. The endpoint check here requires exactly two digit
runs in order. It does not check arithmetic reasoning.

| Intervention | Strict range | Tensor range | Unrelated /8 per task |
|---|---:|---:|---:|
| Original weights | 2 / 3 / 17 | 4 / 5 / 16 | 7 |
| Trained rank-one LoRA | 18 / 23 / 18 | 15 / 20 / 16 | 7 |
| Cubic spectral curve | 3 / 4 / 17 | 4 / 5 / 16 | 7 |
| Adjacent rotation | 3 / 4 / 17 | 4 / 6 / 16 | 7 |
| LoRA-aligned plane rotation | 1 / 1 / 18 | 3 / 3 / 18 | 7 |
| Two-layer trajectory | 18 / 23 / 18 | 17 / 22 / 17 | 7 |

Both the spectral and adjacent rotations fixed the same strict item 7.
Both plane rotations broke item 10. These one-item moves establish no
reliable advantage or harm. The tensor plane corrected two endpoint
pairs while failing the output contract. On item 11, for example,
the wrong end 51999999 became 52000415 but remained inside an object.
The trajectory changed 16 strict and 13 tensor decisions from wrong to
correct, with no breaks. Its strict fixes matched LoRA exactly. Almost all
the net improvement came from emitting the requested string.

[Raw projection answers](first/answers.jsonl) · [Trajectory rows](first/walks.jsonl)
· [Targets and historical outputs](first/targets.json) · [Paired decisions](first/walk-score.json)

### Which families fit the training signal?

All projections use the two pre-existing attention LoRAs and zero new
training examples. Over 120 attention matrices per task the spectral
and adjacent families removed less than 0.0001% of squared distance to
the fitted change before rounding. The oriented planes removed 15.64%
and 16.03%. The orientation depends on the adapter directions and
therefore gets extra information unavailable to arbitrary adjacent pairs.
An expert-only scale change is orthogonal to every nonzero adapter entry.
Its least-squares solution is the identity. The [expert protocol](EXPERT.doc.jsonl)
was deferred without running. None of these fits is an accuracy ceiling.
See the [derivation and packet accounting](GEOMETRY.doc.jsonl) and
[measured projections](first/projection.json).

A new process rebuilt all 720 projected BF16 matrices from the original
checkpoint and six 512-byte records, including corrected WG02 plane
headers. The output hashes matched the tensors used to generate.
The [fresh reconstruction receipt](first/rebuilt.jsonl) is separate
from the FP16 readback and final restoration checks in the generation log.

The strongest storage comparison was the seeded LoRA itself. A 32-byte
packet reproduced each 2,218,848-byte safetensors file exactly. The two
decoders used the pinned Reploid factory and an independent
[standard-library implementation](seed_replay.py). The 32 bytes are
specific to this training parameterization and shared decoder. They
exclude the expanded runtime weights. The trajectory packets are
larger, at 474 and 448 bytes. They include recoverable support text.

### Which positions and directions?

[Protocol](TRAJECTORY.doc.jsonl) · [Implementation](walk.inc.js) · [Freeze](https://github.com/clocksmith/gamma/commit/8b865b92c5dc847fa2cbacbf30fbb69d7d0c4a8d)

Four native teacher-forced support sequences yield twelve contrasts per
layer at entry, worst internal position and closing token. Here the key
is the input of the attention output projection. The output-side proxy
uses readout rows, final RMS gain and the immediate convolution coefficient.
The seven-point grid actually reruns all layers. Both tasks selected +0.25.
The packet recreates the projections at layers 22 and 23 using the
untouched checkpoint, without storing hidden vectors. Rebuilding cost four
support passes per specialist in addition to the 28 original scoring passes.
There is no backpropagation. The reference LoRAs used a different training
budget. The result does not identify which of site, key, position or grid
caused the gain.

FP16 snapshots for restoration cost **28,311,552 bytes**. Key capture buffers
add 12,582,912 GPU bytes, with further host scratch during reconstruction.
The exact final fingerprints and probe output verify restoration by copying.
This does not demonstrate an algebraic inverse or exact Q16 commit.
No self-updating proposer was involved.

## Testing a layer-23 directional derivative

[CPU plan](TAIL.doc.jsonl) · [Raw measurements](first/tail.jsonl) · [Recomputed summary](first/tail-summary.json)

On the same four strict training prompts, the six-thread CPU prefix took
138.24 seconds once. Over 44 target positions a cached evaluation took
0.453 seconds median in three repeats. The readout alone took 0.260 seconds
median and the remaining network 0.192 seconds. Component medians need not
add to the total. These are CPU timings for a separate implementation.

| Layer 23 only | Directional derivative | Centered difference at 0.001 | Lowest support NLL | Step |
|---|---:|---:|---:|---:|
| Twelve anchored terms | −2.073245 | −2.073288 | 0.21028 | 0.25 |
| Twelve seeded terms | −0.001833 | −0.001833 | 0.32698 | 4 |

Base NLL was 0.33253. Both directions received one dual-number evaluation,
the two finite checks and five equal radii. Neither local check changed
a top-eight set. At +0.25 the anchored edit changed 24/56 route sets,
including convolution warmup positions. At +1 it changed 52/56 and NLL
rose to 1.877 despite the favorable initial derivative. The local slope
was accurate, but the finite intervention still needed scoring.
This was one support set, one seed and one site. It neither selects the
two-layer GPU program nor proves a general advantage over seeded search.

[Reproduction and restart history](REPLAY.doc.jsonl)
