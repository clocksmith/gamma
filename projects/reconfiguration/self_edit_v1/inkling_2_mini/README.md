# Inkling 2 Mini recurrent Self-Edit

Can Inkling choose a persistent, reversible edit to the gates that carry
information between core passes, and beat both untouched Inkling and an
equal-budget fixed search on unseen multi-step problems? Does the gain depend
on the information carried between passes? The plan below is an offline draft.

## Pinned base and prior results

- Source `thinkingmachines/Inkling-2-Mini@c9d028302cd0f035fdf8e7e91f089a4ce94d2195`,
  served model `inkling-2-mini-text-bf16-af32`, manifest SHA-256
  `ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17`.
  The text conversion uses BF16 dense weights and mixed NVFP4/MXFP8 experts.
  Its 24 physical layers execute 48 applications, with layers 6–17 repeated
  three times.
- On Jupiter the existing directory is
  `inkling-2-mini-text-bf16-af32`.
  Offline inventory matched the manifest hash and all 282 shard names and byte
  lengths (18,884,907,168 total bytes). The prior host qualification recorded
  BLAKE3 verification of all shard contents. This preflight rehashed the
  manifest and tokenizer and checked shard lengths.
- Reploid's Grounded Writer paired evaluation reached fact F1 1.00 in both
  arms and missed its improvement gate. Use this to avoid a ceiling-prone
  task. Its separate adapter-swap runs reproduced the restored base answer.
  [Grounded Writer receipts](https://github.com/clocksmith/reploid/blob/268b753d6e0459a1063be52892d9849b28d8e15e/docs/evidence/grounded-writer/README.md).
- The externally fitted rank-one Strict Byte-Range String adapter put
  18/24 outputs through the exact downstream consumer against 2/24 from base.
  A separate live probe still failed format in both arms. The earlier Tensor
  Byte Range adapter scored 15/24 versus 4/24. The other two fitted studies
  tied at 24/24. These were attention-projection edits. They provide an
  adapter-restoration precedent and a separate task-specific reference. The
  strict adapter's exact-byte SHA-256 is
  `11ea4b7da3fc20e348dea00be65d3e0d2f8bfa3ff135d36d80d6d23619349509`.
  [Fitted adapter receipts](https://github.com/clocksmith/reploid/blob/af5a915dde66838b48adc8736e05db56be481782/docs/evidence/inkling-adapter-studies/README.md).
- Offline replay reproduced the Grounded Writer receipt and all four fitted
  study comparisons byte for byte from archived responses. The fitted replay
  used Reploid `af5a915dde66838b48adc8736e05db56be481782` with its verified
  DopplerX 0.2.10 package. The current checkout expects a newer package and
  correctly rejects the historical fit binding. Where the weight files were
  absent, the replay reconstructed them from the selected coefficient records.

## Three independent interventions

| Intervention | Lifetime | Experiment |
| --- | --- | --- |
| Recurrent state | Prior-pass activations live within a forward traversal. KV and four short-convolution histories persist in per-sequence slots across tokens. | Keep the compiled schedule and weights fixed. For a request-scoped diagnostic, feed zero prior-pass messages into the Q/K/V/MLP gates on passes 2 and 3. Compute the normal readout and use the same shaped gate inputs and dispatches as the identity control. Clear affected KV and convolution state before the next request. |
| Loop count | Determines how many times the 12-layer core executes. | Hold the configuration at three core passes and 48 layer applications in every scored arm, including the message diagnostic. Freeze the compiled schedule digest and record pass and slot traces. |
| Persistent parameters | Restored by explicitly loading a content-addressed weight overlay in a fresh process. | Scale only the pretrained `message_gate_proj.weight` matrices. The installed overlay survives a sequence reset. Removing it and resetting the sequence restores the base computation. |

The schedule saves the activation after layer 5 and restores it at steps 18
and 30 before re-entering layer 6. The gates receive a readout of activations
from the prior pass. They combine the current activation with that message
using separate tanh gains for the hidden and message terms. A zero-message
diagnostic also affects inputs to the forget gate. An effect in that arm
identifies dependence on the prior-pass channel as a whole. The tensor edit
targets the message-gain projection specifically. The pinned manifest's
compiled weight and slot orders matched the stored CPU reference trace. All
24 prior-pass reads were in passes 2 and 3.
[Schedule executor](https://github.com/clocksmith/doppler/blob/5c897c1e8fc3718aa05c3414c82108c8ed612ff8/src/inference/pipelines/text/execution/schedule-executor.js),
[gate blend](https://github.com/clocksmith/doppler/blob/5c897c1e8fc3718aa05c3414c82108c8ed612ff8/src/gpu/kernels/inkling_message_gate_mix.wgsl).

The manifest contains 48 BF16 message-gain matrices of shape `[2304, 64]`.
There are four per core layer and none in the edit set outside layers 6–17.
Use eight signed coefficients, one per Q/K/V/MLP path in each six-layer core
block. Each coefficient is in `{-1/8, -1/16, 0, +1/16, +1/8}`. Materialize
`W × (1 + coefficient)` in FP32 and round back to BF16. Leave the forget and
down projections, attention projections and experts at the pinned base.
The [offline audit](audit_message_gates.py) checked the 48 nonoverlapping
tensor ranges and probed 256 real values per matrix. The zero edit preserved
all 12,288 sampled values. Each nonzero magnitude changed all 12,288.

The isolated implementation captures the already allocated matrix buffers from the
[Inkling layer loader](https://github.com/clocksmith/doppler/blob/5c897c1e8fc3718aa05c3414c82108c8ed612ff8/src/loader/inkling2-loop-loader.js).
It reads original BF16 tensor bytes, materializes the edited BF16 tensor, then
converts to the loaded buffer's dtype. The receipt binds the coefficients, base
and replacement tensor digests, and the resident dtype. Base manifest and
shard files stay read-only. The old attention adapter loader provides prior
rollback evidence for its own path.

## Matched experiment

1. **Untouched Inkling.** Open the exact base with normal prior-pass messages.
2. **Fixed search.** Start at zero. Evaluate symmetric single-coordinate
   perturbations on shared development items, then spend the remaining
   allowance on seeded symmetric multi-coordinate proposals around the best
   validated candidate. Freeze the candidate order and seed policy.
3. **Inkling selection.** Let the pinned model propose coefficient vectors
   from the same grid after seeing the same development inputs and score
   summaries. Accept strict coefficient JSON only. Rank candidates exactly as
   in fixed search. Include zero in both arms.

Give both searches the same maximum total number of model-processed token
positions, counting prefill, forced targets, decode and model proposals.
Each position traverses the same 48 applications. Give fixed search the
entire allowance for candidate evaluation. Count failed proposals and reruns
against the same allowance if they execute model work. Log positions, calls,
served adapter or overlay identity, wall time and peak memory. Freeze the
allowance from a development-only throughput probe before starting search.
Rank by exact development validation accuracy, then lower mean answer-token
negative log likelihood, then smaller coefficient norm and a fixed tie rule.
Freeze one selected artifact per search before exposing the holdout.

Use a primary 128-new-token cap and an independently scored 256-token cap
diagnostic, counting raw generated tokens including thinking in both. Match
prefill policy, template, greedy decode settings, stop IDs and an input
limit of 1,024 tokens for all comparisons. The cap diagnostic uses the same
artifacts and includes a check that the primary trajectory agrees with the
secondary trajectory through the shorter cap. Keep the historic trained
adapter result as a separate reference on its own task.

## Proposed holdout and scores

Use matched one-transition and four-transition state-machine problems.
Give both prompts the same shuffled rule table and plausible distractor
rules. Change only the query to ask for one or four transitions. After
applying each rule, the resulting state and next operation determine the
following rule. One public development example starts in A with operations
`p, q, p, q`. Its transitions are `A→B→D→C→E`. The answers for one and four
transitions are B and E. The production generator balances output labels,
matches lengths, and varies graph topology across families. A separate
evaluator verifies the gold traces and withholds every holdout graph and
answer from both search processes. Use eight possible labels with uniform
frequency across the held-out questions.

- **Primary score.** Exact final-state label on four-transition problems,
  with a single answer label required after the thinking channel. Use 60
  held-out graph families with four matched prompt pairs each, for 240 hard
  and 240 short items. Report paired differences against untouched Inkling
  and fixed search, bootstrapping graph families with 10,000 resamples.
  Proposed promotion gate is at least +5 percentage points against each
  baseline and a positive one-sided 97.5% lower bound on each difference.
  Calibrate the fixed sample size with development discordance before freeze.
- **Recurrent attribution.** On a prespecified subset of 20 graph families,
  run the base and both selected overlays with intact and zeroed messages.
  For each comparator, subtract the selection advantage with zeroed messages
  from the selection advantage with intact messages. Report the paired
  intervals, one-versus-four transition effect, hidden activation diagnostics
  after steps 17, 29 and 41, and full logits on identical forced prefixes.
  A high hard-task score alone establishes a behavioral result. Require a
  positive interaction interval against fixed search to claim that the
  selection advantage depends on prior-pass messages. If both comparators
  fall to within five percentage points of the 12.5% chance rate under
  ablation, mark the mechanism test inconclusive.
- **Regression checks.** Pair the 240 short items and two separate 60-item
  retention panels for short exact arithmetic and grounded fact extraction.
  Draft limits are no more than 2 percentage points aggregate loss on each
  panel and a one-sided 95% lower bound above −5 points. Report invalid,
  unfinished and capped answers, label likelihood before sampling, and
  runtime overhead independently. Report results at both caps with no
  candidate reselection.

## Mechanical gate before scoring

In isolated sessions, verify that base, zero overlay, and removed overlay
agree on forced-token logits and greedy IDs within a repeat-base tolerance.
Require a reproducible nonzero perturbation for positive and negative probes.
Verify that loading the same edited artifact in a fresh process reproduces the
edited logits. Exercise full reset after same-length and long divergent
prompts, including a separate mechanical run past the 1,024-token sliding
ring boundary in a 2,048-token context. Compare
the KV and convolution-state snapshots, sequence lengths, and forced logits.
Reject any mismatch in schedule or tensor identity and any state leakage.
For the zero-message diagnostic, verify that the identity path and the zero
path run the same pass and slot order and that the input is zero only at
the specified Q/K/V/MLP message boundary.

The offline receipts are at
`inkling-self-edit-preflight-20261210/`.

## Isolated local pilot

[The private installer](install_private_hooks.py) checks the archived
DopplerX 0.2.10 package digest before adding the experiment loader and
schedule hooks. The [mechanical runner](mechanical_pilot.mjs) uses the archived
Reploid native host helper and the existing Jupiter Vulkan WebGPU package. The
runner opens a private local model directory with an external fetch guard.

The [bounded pilot](matched_pilot.mjs) has its own freeze and scope. Each
strategy can process at most 2,200 prompt positions in discovery. Both choose
from the same zero or one-coordinate edits. Fixed search consumes its
allowance in candidate order. Inkling chooses candidates by the highest logit
among letters describing unused edits. Each candidate is tested on the same
two development examples. Sealed choices are evaluated on 12 four-transition,
12 one-transition and six arithmetic/extraction questions, first with intact
messages and then with zeroed messages. The answer is a forced choice among
eight next tokens. This smaller pilot uses fresh generated rule tables with a
shared topology and a narrower candidate menu than the proposed powered
study. It measures feasibility and paired task behavior under those settings.

### Jupiter receipt, 2026-12-10

The 48-matrix overlay passed the mechanical sensitivity and restoration
checks. The base repeat, zero overlay, restored base, post-reset probe
after a 1,079-token divergent prefill, and restored message control agreed
exactly on eight selected logits. Positive and negative gate edits shifted
those logits by up to 0.40434 and 0.82570. Zeroing the prior-pass messages
shifted them by up to 10.58055. Fresh-process reload reproduced the positive
probe exactly. These results cover selected logits after reset. A full
KV/convolution snapshot comparison and full-vocabulary decode parity remain
part of the powered study's mechanical gate.

| Prior-pass messages | Arm | Four transitions | One transition | Retention |
| --- | --- | ---: | ---: | ---: |
| Intact | Untouched | 0/12 | 1/12 | 4/6 |
| Intact | Fixed search | 0/12 | 0/12 | 4/6 |
| Intact | Inkling selection | 0/12 | 0/12 | 4/6 |
| Zeroed | Untouched | 0/12 | 2/12 | 3/6 |
| Zeroed | Fixed search | 0/12 | 2/12 | 3/6 |
| Zeroed | Inkling selection | 0/12 | 2/12 | 3/6 |

Fixed search selected +12.5% on the first core block's MLP message projection
after using 2,024 of 2,200 positions and testing 11 candidates. Inkling selected
+12.5% on the first block's K message projection after using 1,723 positions
and testing four candidates, including zero. All four-transition arms hit
the score floor. The pilot establishes the reversible intervention and
shows that these forced-choice prompts could not resolve an edit advantage.

On a separate eight-question development panel, Inkling's documented chat
framing improved the untouched model's one-transition score from 0/4 to 2/4.
The four-transition score stayed at 0/4 in both formats. The same process
reloaded the exact Inkling-selected K overlay and reproduced all eight
selected logits for a replayed pilot item with zero drift. The original
pilot scores remained frozen. A discriminating four-transition baseline
under ordinary greedy generation is still an open prerequisite for the
powered comparison.

[Independent offline verifier](verify_pilot.py) recomputed the graph answers,
selection costs, six panel scores and paired outcomes. The raw receipts are
stored under `inkling-self-edit-execution-20261210/`
and under `inkling-loop-self-edit.TKmzFIbd/` on Jupiter.
The matched freeze SHA-256 is
`1656c69634845e31d534721576a84136c1e951595aa2e757e8054b3d3b5620cf`.
The verified summary SHA-256 is
`22259c26d6053a05b6774fec6e52b193537129c6e14e843986723ec5f0b1bff3`.
The independent framing summary in `framing/verified-framing.json` has
SHA-256 `b3103083e9ba79b0cb211b1ef72f124bfd6f086908356ed163fd50f6ab1d325b`.
The archived run sources in `scored-source/` retain the exact versions used
for the frozen pilot before the separate framing runner was added.
